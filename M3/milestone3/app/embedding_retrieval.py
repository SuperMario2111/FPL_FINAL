# milestone3/app/embedding_retrieval.py

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Dict, Any, Optional

import numpy as np
from sentence_transformers import SentenceTransformer

from .neo4j_client import Neo4jClient


# ─────────────────────────────────────────────────────────
#  Load embedding models
# ─────────────────────────────────────────────────────────

# Available embedding models
EMBEDDING_MODELS = {
    "MiniLM-L6": "sentence-transformers/all-MiniLM-L6-v2",
    "MiniLM-L12": "sentence-transformers/all-MiniLM-L12-v2"
}

# Cache for loaded models
_MODELS_CACHE = {}

def get_embedding_model(model_key: str = "MiniLM-L6") -> SentenceTransformer:
    """
    Get or load an embedding model by key.
    Models are cached after first load.
    """
    if model_key not in _MODELS_CACHE:
        model_name = EMBEDDING_MODELS.get(model_key, EMBEDDING_MODELS["MiniLM-L6"])
        print(f"[embedding_retrieval] Loading embedding model: {model_name}")
        _MODELS_CACHE[model_key] = SentenceTransformer(model_name)
    return _MODELS_CACHE[model_key]


def embed_text(text: str, model_key: str = "MiniLM-L6") -> np.ndarray:
    """
    Embed one text into a L2-normalised vector using specified model.
    """
    model = get_embedding_model(model_key)
    vec = model.encode([text], normalize_embeddings=True)[0]
    return np.asarray(vec, dtype=np.float32)


def cosine_sim_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """
    Cosine similarity between each row of a and each row of b.
    Assumes rows are already L2-normalised.
    """
    return a @ b.T


# ─────────────────────────────────────────────────────────
#  Player embedding structure
# ─────────────────────────────────────────────────────────

@dataclass
class PlayerEmbedding:
    pid: int
    name: str
    position: str       # FPL-style codes: GKP, DEF, MID, FWD
    team: str
    goals: int
    assists: int
    total_points: int
    saves: int = 0
    clean_sheets: int = 0
    minutes: int = 0
    vector: List[float] = None  # embedding vector (L2-normalised)
    score: float = 0.0   # filled during semantic search scoring


# ─────────────────────────────────────────────────────────
#  Fetch player stats from KG
# ─────────────────────────────────────────────────────────

_client = Neo4jClient()


def _fetch_players_from_kg(season_name: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Fetch players with basic aggregated stats so embeddings can encode
    something about "scores", "assists", etc.

    We infer each player's main team as the club they appear for most often
    in fixtures (unless you have an explicit PLAYS_FOR relationship).
    
    Args:
        season_name: Optional season filter (e.g., "2022-23") to only include stats from that season
    """
    # Add season filter if provided
    season_filter = ""
    params = {}
    if season_name:
        season_filter = """
        MATCH (f)-[:IS_IN_GW]->(gw:Gameweek)-[:IN_SEASON]->(s:Season)
        WHERE s.season_name = $season_name
        """
        params["season_name"] = season_name
    
    query = f"""
    MATCH (p:Player)-[:PLAYS_AS]->(pos:Position)
    OPTIONAL MATCH (p)-[r:PLAYED_IN]->(f:Fixture)
           -[:HAS_HOME_TEAM|:HAS_AWAY_TEAM]->(t:Team)
    {season_filter}
    WITH p, pos,
         collect(t.name) AS team_list,
         sum(coalesce(r.goals_scored, 0))    AS goals,
         sum(coalesce(r.assists, 0))         AS assists,
         sum(coalesce(r.total_points, 0))    AS total_points,
         sum(coalesce(r.saves, 0))           AS saves,
         sum(coalesce(r.clean_sheets, 0))    AS clean_sheets,
         sum(coalesce(r.minutes, 0))         AS minutes
    UNWIND team_list AS team_name
    WITH p, pos, goals, assists, total_points, saves, clean_sheets, minutes, team_name, count(*) AS appearances
    ORDER BY appearances DESC
    WITH p, pos, goals, assists, total_points, saves, clean_sheets, minutes, collect(team_name)[0] AS main_team
    RETURN id(p) AS pid,
           p.player_name          AS name,
           pos.name               AS position,
           coalesce(main_team, 'Unknown') AS team,
           goals,
           assists,
           total_points,
           saves,
           clean_sheets,
           minutes
    """
    rows = _client.run_query(query, params)
    return rows


# ─────────────────────────────────────────────────────────
#  Build embedding index
# ─────────────────────────────────────────────────────────

def _build_player_index(model_key: str = "MiniLM-L6", season_name: Optional[str] = None) -> List[PlayerEmbedding]:
    rows = _fetch_players_from_kg(season_name=season_name)
    index: List[PlayerEmbedding] = []

    season_note = f" (season: {season_name})" if season_name else ""
    print(f"[embedding_retrieval] Building embeddings for {len(rows)} players with model: {model_key}{season_note}...")

    if not rows:
        print("[embedding_retrieval] WARNING: No players found in KG.")
        return []

    descriptions: List[str] = []
    meta: List[tuple] = []  # (pid, name, pos, team, goals, assists, total_points)

    for row in rows:
        name = row["name"]
        pos = row["position"]
        team = row["team"]
        goals = int(row.get("goals") or 0)
        assists = int(row.get("assists") or 0)
        total_points = int(row.get("total_points") or 0)
        saves = int(row.get("saves") or 0)
        clean_sheets = int(row.get("clean_sheets") or 0)
        minutes = int(row.get("minutes") or 0)

        # Position-specific descriptions for better embedding matching
        if pos == "GK":
            desc = (
                f"{name} is a goalkeeper for {team}. They made {saves} saves, "
                f"kept {clean_sheets} clean sheets, and earned {total_points} total FPL points."
            )
        elif pos == "DEF":
            desc = (
                f"{name} is a defender for {team}. They scored {goals} goals, "
                f"provided {assists} assists, kept {clean_sheets} clean sheets, "
                f"and earned {total_points} total FPL points."
            )
        else:  # MID or FWD
            desc = (
                f"{name} is a {pos} for {team}. They scored {goals} goals, "
                f"provided {assists} assists, and earned {total_points} total FPL points."
            )

        descriptions.append(desc)
        meta.append((row["pid"], name, pos, team, goals, assists, total_points, saves, clean_sheets, minutes))

    # Encode all descriptions in one batch (L2-normalised) using specified model
    model = get_embedding_model(model_key)
    vectors = model.encode(
        descriptions,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    for (pid, name, pos, team, goals, assists, total_points, saves, clean_sheets, minutes), vec in zip(meta, vectors):
        index.append(
            PlayerEmbedding(
                pid=pid,
                name=name,
                position=pos,
                team=team,
                goals=goals,
                assists=assists,
                total_points=total_points,
                saves=saves,
                clean_sheets=clean_sheets,
                minutes=minutes,
                vector=vec.tolist(),
            )
        )

    print("[embedding_retrieval] Player embedding index built.")
    return index


# Global indexes for both models and seasons (built on demand)
# Cache key format: "{model_key}_{season_name}" or "{model_key}_all" for all seasons
_PLAYER_INDEXES: Dict[str, List[PlayerEmbedding]] = {}
_PLAYER_MATRICES: Dict[str, np.ndarray] = {}

def get_player_index(model_key: str = "MiniLM-L6", season_name: Optional[str] = None) -> List[PlayerEmbedding]:
    """Get or build player index for specified model and season."""
    cache_key = f"{model_key}_{season_name if season_name else 'all'}"
    
    if cache_key not in _PLAYER_INDEXES:
        _PLAYER_INDEXES[cache_key] = _build_player_index(model_key, season_name=season_name)
        if _PLAYER_INDEXES[cache_key]:
            _PLAYER_MATRICES[cache_key] = np.stack(
                [p.vector for p in _PLAYER_INDEXES[cache_key]], axis=0
            )
    return _PLAYER_INDEXES[cache_key]

# Build default index on startup (all seasons)
_PLAYER_INDEX: List[PlayerEmbedding] = get_player_index("MiniLM-L6")
_PLAYER_MATRIX = _PLAYER_MATRICES.get("MiniLM-L6_all", np.empty((0, 384), dtype=np.float32))


# ─────────────────────────────────────────────────────────
#  Semantic Player Search (Experiment 2 Retrieval)
# ─────────────────────────────────────────────────────────

def semantic_player_search(
    user_query: str,
    team_name: Optional[str] = None,
    position: Optional[str] = None,
    top_k: int = 5,
    model_key: str = "MiniLM-L6",
    season_name: Optional[str] = None,
    precomputed_query_embedding: Optional[np.ndarray] = None,
) -> List[PlayerEmbedding]:
    """
    Semantic player search using sentence-transformers + stat-aware scoring.

    Args:
        user_query: Natural language query
        team_name: Optional team filter
        position: Optional position filter
        top_k: Number of results to return
        model_key: Which embedding model to use (MiniLM-L6 or MiniLM-L12)
        season_name: Optional season filter (e.g., "2022-23")
        precomputed_query_embedding: Pre-computed query embedding from preprocessing step (optional)

    Improvements:
      - Stronger team + position filtering
      - Query-dependent weighting for goals / assists / points
      - Early exit for fixture-like questions (let Cypher handle fixtures)
      - Support for multiple embedding models
      - Season filtering support
      - Support for pre-computed query embeddings (from input preprocessing)
    """

    # Get index for selected model and season
    player_index = get_player_index(model_key, season_name=season_name)
    
    if not player_index:
        print(f"[DEBUG] semantic_player_search: player index for {model_key} is empty, returning [].")
        return []

    q_raw = user_query.strip()
    q_lower = q_raw.lower()

    # 0) If it looks like a fixture/schedule question, skip player search entirely
    fixture_words = [
        "fixture", "fixtures", "schedule", "gameweek", "gw",
        "next match", "next game", "play against", "plays against",
        "kickoff", "kick-off",
    ]
    if any(w in q_lower for w in fixture_words):
        print("[DEBUG] semantic_player_search: looks like fixture query, returning [].")
        return []

    # Base query vector - use pre-computed if available, otherwise compute now
    if precomputed_query_embedding is not None:
        print(f"[DEBUG] semantic_player_search: Using pre-computed query embedding (shape={precomputed_query_embedding.shape})")
        q_vec = precomputed_query_embedding
    else:
        print(f"[DEBUG] semantic_player_search: Computing query embedding on-the-fly with {model_key}")
        q_vec = embed_text(q_raw, model_key=model_key)  # already L2-normalised

    # ───────────────────────────────────────────────────
    # 1) TEAM DETECTION
    # ───────────────────────────────────────────────────
    TEAM_SYNONYMS: Dict[str, List[str]] = {
        "Arsenal": ["arsenal"],
        "Man City": ["man city", "manchester city", "city"],
        "Man Utd": ["man utd", "manchester united", "manchester utd"],
        "Spurs": ["spurs", "tottenham"],
        "Liverpool": ["liverpool"],
        "Chelsea": ["chelsea"],
        "Newcastle": ["newcastle", "newcastle united"],
        "Aston Villa": ["aston villa", "villa"],
        "West Ham": ["west ham", "west ham united"],
        "Brighton": ["brighton", "brighton & hove albion"],
        "Brentford": ["brentford"],
        "Fulham": ["fulham"],
        "Crystal Palace": ["crystal palace", "palace"],
        "Leicester": ["leicester", "leicester city"],
        "Everton": ["everton"],
        "Leeds": ["leeds", "leeds united"],
        "Bournemouth": ["bournemouth", "afc bournemouth"],
        "Wolves": ["wolves", "wolverhampton"],
    }

    detected_team: Optional[str] = None

    if team_name:
        detected_team = team_name
    else:
        for canonical, variants in TEAM_SYNONYMS.items():
            if any(v in q_lower for v in variants):
                detected_team = canonical
                break

    # ───────────────────────────────────────────────────
    # 2) POSITION DETECTION (map to FPL codes)
    # ───────────────────────────────────────────────────
    POS_KEYWORDS: Dict[str, str] = {
        # Goalkeepers
        "goalkeeper": "GKP",
        "keeper": "GKP",
        "gk": "GKP",
        "goalie": "GKP",

        # Defenders
        "defender": "DEF",
        "centre back": "DEF",
        "center back": "DEF",
        "fullback": "DEF",
        "full-back": "DEF",
        "attacking fullback": "DEF",
        "wingback": "DEF",
        "wing-back": "DEF",

        # Midfielders
        "midfielder": "MID",
        "midfield": "MID",
        "winger": "MID",
        "playmaker": "MID",

        # Forwards
        "striker": "FWD",
        "forward": "FWD",
        "attacker": "FWD",
        "number 9": "FWD",
        "no 9": "FWD",
    }

    detected_pos: Optional[str] = None

    if position:
        # Assume caller passed an FPL-style code already or close to it
        pos_upper = position.upper()
        if pos_upper in {"GKP", "DEF", "MID", "FWD"}:
            detected_pos = pos_upper
        elif pos_upper == "GK":
            detected_pos = "GKP"
        else:
            detected_pos = pos_upper
    else:
        for phrase, code in POS_KEYWORDS.items():
            if phrase in q_lower:
                detected_pos = code
                break

    # ───────────────────────────────────────────────────
    # 3) Filter candidates by TEAM / POSITION
    # ───────────────────────────────────────────────────
    candidates: List[PlayerEmbedding] = list(player_index)

    # Team filter (hard if it leaves >0)
    if detected_team:
        before = len(candidates)
        filtered = [p for p in candidates if p.team.lower() == detected_team.lower()]
        print(f"[DEBUG] Team filter '{detected_team.lower()}': {before} → {len(filtered)} candidates")
        if filtered:
            candidates = filtered
        else:
            print("[DEBUG] Team filter yielded 0 players, keeping global pool.")

    # Position filter (hard if it leaves >0)
    if detected_pos:
        before = len(candidates)
        filtered = [p for p in candidates if p.position.upper() == detected_pos]
        print(f"[DEBUG] Pos filter '{detected_pos}': {before} → {len(filtered)} candidates")
        if filtered:
            candidates = filtered
        else:
            print("[DEBUG] Position filter yielded 0 players, keeping global pool.")

    if not candidates:
        print("[DEBUG] No candidates after filters, falling back to full index.")
        candidates = list(player_index)

    # ───────────────────────────────────────────────────
    # 4) Decide which stat to emphasise
    # ───────────────────────────────────────────────────
    wants_goals = any(
        w in q_lower
        for w in ["goal", "goals", "score", "scorer", "striker", "forward", "attacker"]
    )
    wants_assists = any(
        w in q_lower
        for w in ["assist", "assists", "creator", "creative", "chance", "chances"]
    )
    wants_points = any(
        w in q_lower
        for w in ["points", "total points", "overall points", "highest scoring"]
    )

    # Example: "scores and assists" → both
    if "scores and assists" in q_lower or ("scores" in q_lower and "assists" in q_lower):
        wants_goals = True
        wants_assists = True

    # If nothing explicit, default to total FPL points
    if not (wants_goals or wants_assists or wants_points):
        wants_points = True

    # Normalisation denominators (avoid division by zero)
    max_goals = max((p.goals for p in candidates), default=0) or 1
    max_assists = max((p.assists for p in candidates), default=0) or 1
    max_points = max((p.total_points for p in candidates), default=0) or 1

    print(f"[DEBUG] Max stats - Goals: {max_goals}, Assists: {max_assists}, Points: {max_points}")
    print(
        f"[DEBUG] Query intent - wants_goals: {wants_goals}, "
        f"wants_assists: {wants_assists}, wants_points: {wants_points}"
    )

    # Choose weights for semantic vs stats
    if wants_goals and not wants_assists and not wants_points:
        # pure goal machine
        w_sem, w_g, w_a, w_pts = 0.35, 0.5, 0.1, 0.05
    elif wants_assists and not wants_goals and not wants_points:
        # creative playmaker
        w_sem, w_g, w_a, w_pts = 0.35, 0.05, 0.5, 0.1
    elif wants_goals and wants_assists and not wants_points:
        # "scores and assists" type
        w_sem, w_g, w_a, w_pts = 0.3, 0.35, 0.35, 0.0
    else:
        # general "best" → favour points, keep others
        w_sem, w_g, w_a, w_pts = 0.4, 0.2, 0.15, 0.25

    # ───────────────────────────────────────────────────
    # 5) Score players = semantic + stat-based
    # ───────────────────────────────────────────────────
    results: List[PlayerEmbedding] = []

    for p in candidates:
        vec = np.asarray(p.vector, dtype=np.float32)  # already normalised
        sim = float(np.dot(q_vec, vec))

        g_norm = p.goals / max_goals if max_goals else 0.0
        a_norm = p.assists / max_assists if max_assists else 0.0
        pts_norm = p.total_points / max_points if max_points else 0.0

        score = (
            w_sem * sim +
            w_g * g_norm +
            w_a * a_norm +
            w_pts * pts_norm
        )

        # Extra safety: if we *detected* pos/team but didn't filter, penalise mismatches
        if detected_pos and p.position.upper() != detected_pos:
            score *= 0.35  # heavy penalty for wrong position

        if detected_team and p.team.lower() != detected_team.lower():
            score *= 0.2   # heavy penalty for wrong team

        p.score = score
        results.append(p)

    # Sort and return top_k
    results.sort(key=lambda x: x.score, reverse=True)
    top = results[:top_k]

    if detected_team:
        print(f"[DEBUG] Top results team distribution for '{detected_team}':")
        for r in top:
            print(f"  - {r.name} ({r.position}, {r.team}) similarity={r.score:.3f}")

    return top

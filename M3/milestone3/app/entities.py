# milestone3/app/entities.py

from typing import Dict, Any
import re

# List of FPL teams (canonical names as in the KG)
FPL_TEAMS = [
    "arsenal",
    "aston villa",
    "bournemouth",
    "brentford",
    "brighton",
    "burnley",
    "chelsea",
    "crystal palace",
    "everton",
    "fulham",
    "liverpool",
    "luton",
    "manchester city",
    "man city",
    "manchester united",
    "man united",
    "newcastle",
    "nottingham forest",
    "sheffield united",
    "tottenham hotspur",
    "spurs",
    "west ham",
    "wolves",
]

# Normalisation for short forms
TEAM_SYNONYMS: Dict[str, str] = {
    "tottenham": "tottenham hotspur",
    "spurs": "tottenham hotspur",
    "man city": "manchester city",
    "man utd": "manchester united",
    "united": "manchester united",  # optional
}

POSITIONS = {
    "gk": "GK",
    "goalkeeper": "GK",
    "def": "DEF",
    "defender": "DEF",
    "mid": "MID",
    "midfielder": "MID",
    "fwd": "FWD",
    "forward": "FWD",
    "striker": "FWD",
}

STAT_KEYWORDS = {
    "points": "total_points",
    "total points": "total_points",
    "goals": "goals_scored",
    "assists": "assists",
    "clean sheets": "clean_sheets",
    "clean sheet": "clean_sheets",
    "minutes": "minutes",
    "bps": "bps",
    "saves": "saves",
}

# Common player name mappings (search term -> database name pattern)
PLAYER_KEYWORDS = {
    "haaland": "Haaland",
    "salah": "Salah",
    "kane": "Kane",
    "son": "Son",
    "de bruyne": "De Bruyne",
    "kdb": "De Bruyne",
    "saka": "Saka",
    "rashford": "Rashford",
    "martinez": "Martinez",
    "trippier": "Trippier",
    "ronaldo": "Cristiano Ronaldo dos Santos Aveiro",
    "cristiano": "Cristiano Ronaldo dos Santos Aveiro",
    "cristiano ronaldo": "Cristiano Ronaldo dos Santos Aveiro",
    "watkins": "Watkins",
    "bowen": "Bowen",
    "foden": "Foden",
    "toney": "Toney",
    "maddison": "Maddison",
    "odegaard": "Ødegaard",
    "ødegaard": "Ødegaard",
    "trossard": "Trossard",
    "alisson": "Alisson",
    "ederson": "Ederson",
    "pope": "Pope",
    "ramsdale": "Ramsdale",
    "pickford": "Pickford",
    "trent": "Alexander-Arnold",
    "alexander-arnold": "Alexander-Arnold",
    "robertson": "Robertson",
    "dias": "Dias",
    "van dijk": "Van Dijk",
    "saliba": "Saliba",
    "gabriel": "Gabriel",
    "grealish": "Grealish",
    "sterling": "Sterling",
    "fernandes": "Fernandes",
    "bruno": "Fernandes",
    "mount": "Mount",
    "mahrez": "Mahrez",
    "gundogan": "Gündogan",
    "gündogan": "Gündogan",
    "jesus": "Jesus",
    "wilson": "Wilson",
    "isak": "Isak",
    "darwin": "Núñez",
    "nunez": "Núñez",
    "núñez": "Núñez",
    "jota": "Jota",
    "diaz": "Díaz",
    "díaz": "Díaz",
    "luis diaz": "Díaz",
    "palmer": "Palmer",
    "barnes": "Barnes",
    "ward-prowse": "Ward-Prowse",
    "jwp": "Ward-Prowse",
    "zaha": "Zaha",
    "antonio": "Antonio",
    "mbeumo": "Mbeumo",
}


def extract_entities(text: str) -> Dict[str, Any]:
    """
    Very simple rule-based entity extraction for FPL.
    Returns a dict with keys that later fill Cypher query parameters.
    """
    t = text.lower()

    # ✅ MUST be a dict, not a set
    entities: Dict[str, Any] = {
        "player_name": None,
        "player_names": [],  # For comparison queries (list of player names)
        "team_name": None,
        "position": None,
        "season": None,
        "gameweek": None,
        "gameweek_start": None,
        "gameweek_end": None,
        "stat": None,
        "budget": None,
    }

    # --- normalise team synonyms first ---
    for syn, real in TEAM_SYNONYMS.items():
        if syn in t:
            t = t.replace(syn, real)

    # --- Team name detection (longest first) ---
    for team in sorted(FPL_TEAMS, key=len, reverse=True):
        if team in t:
            entities["team_name"] = team.title()
            break

    # --- Position ---
    for key, pos_code in POSITIONS.items():
        if key in t:
            entities["position"] = pos_code
            break

    # --- Stat type ---
    for key, stat_name in STAT_KEYWORDS.items():
        if key in t:
            entities["stat"] = stat_name
            break

    # --- Season (2021, 2022, 2022-23, 22-23, 23/24, etc.) ---
    # Try full year with dash first: 2022-23, 2021-22
    full_dash = re.search(r"(20\d{2})[/-](\d{2})", t)
    if full_dash:
        entities["season"] = int(full_dash.group(1))
        print(f"[DEBUG - Entities] Extracted season: {entities['season']} from pattern '{full_dash.group()}'")
    else:
        # Try just a year: 2022, 2023
        year_match = re.search(r"(20\d{2})", t)
        if year_match:
            entities["season"] = int(year_match.group(1))
            print(f"[DEBUG - Entities] Extracted season: {entities['season']} from year '{year_match.group()}'")
        else:
            # Try short format: 22-23, 23/24
            short_season = re.search(r"\b(\d{2})[/-](\d{2})\b", t)
            if short_season:
                entities["season"] = 2000 + int(short_season.group(1))
                print(f"[DEBUG - Entities] Extracted season: {entities['season']} from short format '{short_season.group()}'")

    # --- Gameweek (single or range) ---
    # "last 5 gameweeks" pattern
    last_gw_match = re.search(r"last\s+(\d+)\s+gameweeks?", t)
    if last_gw_match:
        num_weeks = int(last_gw_match.group(1))
        # Assume max gameweek is 38
        entities["gameweek_end"] = 38
        entities["gameweek_start"] = 38 - num_weeks + 1
    else:
        # Single gameweek: "gameweek 10" or "gw 10"
        gw_match = re.search(r"(?:gw|gameweek)\s*(\d+)", t)
        if gw_match:
            entities["gameweek"] = int(gw_match.group(1))

    # --- Budget extraction ---
    # "100m budget" or "with 100m" or "budget of 100"
    budget_match = re.search(r"(\d+)m|budget.*?(\d+)", t)
    if budget_match:
        entities["budget"] = int(budget_match.group(1) or budget_match.group(2) or 100)

    # --- Player name detection (single or multiple for comparison) ---
    # Check if this is a comparison query (vs, versus, compare)
    is_comparison = any(keyword in t for keyword in ["vs", "versus", "compare"])
    
    if is_comparison:
        # For comparison queries, extract multiple player names
        detected_names = []
        
        for search_term, db_name in PLAYER_KEYWORDS.items():
            if search_term in t:
                # Avoid adding duplicates
                if db_name not in detected_names:
                    detected_names.append(db_name)
        
        if len(detected_names) >= 2:
            entities["player_names"] = detected_names
            print(f"[DEBUG] Comparison detected: {detected_names}")
        elif len(detected_names) == 1:
            # If only one found, still use it
            entities["player_name"] = detected_names[0]
    else:
        # Single player query
        for search_term, db_name in PLAYER_KEYWORDS.items():
            if search_term in t:
                entities["player_name"] = db_name
                break

    return entities
# milestone3/app/retrieval_pipeline.py

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from .input_preprocessing import preprocess_query
from .cypher_templates import build_baseline_query
from .embedding_retrieval import semantic_player_search
from .neo4j_client import Neo4jClient
from .budget_optimizer import optimize_squad_budget, format_squad_for_render


Mode = Literal["baseline", "embedding", "hybrid"]


def run_retrieval(
    question: str,
    mode: str,
    client: Neo4jClient,
    embedding_model: str = "MiniLM-L6",
    season_override: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Main retrieval orchestrator with budget optimization for squad builder.
    Now uses unified input preprocessing that includes query embedding.
    
    Args:
        question: User query
        mode: Retrieval mode (baseline/embedding/hybrid)
        client: Neo4j client
        embedding_model: Which embedding model to use (MiniLM-L6 or MiniLM-L12)
        season_override: Force a specific season filter (2021 or 2022), overrides entity extraction
    
    Returns:
        Dict containing retrieval results based on mode, now includes preprocessed query info
    """
    
    # ============================================
    # INPUT PREPROCESSING (with embedding)
    # ============================================
    # Determine if we need embedding based on mode
    generate_embedding = (mode == "embedding" or mode == "hybrid")
    
    preprocessed = preprocess_query(
        question,
        embedding_model=embedding_model,
        generate_embedding=generate_embedding
    )
    
    intent = preprocessed.intent
    entities = preprocessed.entities
    query_embedding = preprocessed.query_embedding
    
    # Override season if specified in UI dropdown
    if season_override is not None:
        entities["season"] = season_override
        preprocessed.entities["season"] = season_override
        print(f"[DEBUG - Retrieval Pipeline] Season overridden to: {season_override}")

    # ============================================
    # BASELINE: Cypher-based retrieval
    # ============================================
    if mode == "baseline" or mode == "hybrid":
        cypher_query, params = build_baseline_query(intent, entities)
        raw_results = client.run_query(cypher_query, params)
        results_list = [dict(record) for record in raw_results]

        # BUDGET OPTIMIZATION FOR SQUAD BUILDER
        if intent.value == "squad_builder":
            # raw_results contains flat list of all players
            # Apply budget optimization
            budget = params.get("budget", 100)
            optimized_squad = optimize_squad_budget(results_list, budget)
            
            # Format for UI rendering
            formatted_results = format_squad_for_render(optimized_squad)
            
            baseline_ctx = {
                "mode": "baseline",
                "intent": intent,
                "entities": entities,
                "cypher": cypher_query,
                "params": params,
                "results": formatted_results,  # Optimized squad structure
                "raw_players": results_list,   # Keep original for debugging
            }
        else:
            baseline_ctx = {
                "mode": "baseline",
                "intent": intent,
                "entities": entities,
                "cypher": cypher_query,
                "params": params,
                "results": results_list,
            }
    else:
        baseline_ctx = None

    # ============================================
    # EMBEDDING: Semantic player search
    # ============================================
    if mode == "embedding" or mode == "hybrid":
        # Convert season to season_name format for embedding search
        season_name_for_embedding = None
        if entities.get("season"):
            season = entities["season"]
            season_name_for_embedding = f"{season}-{(season + 1) % 100:02d}"
        
        # Use pre-computed query embedding from preprocessing step
        players = semantic_player_search(
            question, 
            top_k=10, 
            model_key=embedding_model,
            season_name=season_name_for_embedding,
            precomputed_query_embedding=query_embedding  # Pass the pre-embedded query
        )

        players_json: List[Dict[str, Any]] = []
        for p in players:
            players_json.append({
                "pid": p.pid,
                "name": p.name,
                "team": p.team,
                "position": p.position,
                "goals": p.goals,
                "assists": p.assists,
                "total_points": p.total_points,
                "score": getattr(p, "score", None),
            })

        embed_ctx = {
            "mode": "embedding",
            "query": question,
            "players": players_json,
            "query_embedding_shape": query_embedding.shape if query_embedding is not None else None,
        }
    else:
        embed_ctx = None

    # ============================================
    # RETURN based on mode
    # ============================================
    if mode == "baseline":
        return baseline_ctx
    elif mode == "embedding":
        return embed_ctx
    else:  # hybrid
        return {
            "mode": "hybrid",
            "baseline": baseline_ctx,
            "embedding": embed_ctx,
        }
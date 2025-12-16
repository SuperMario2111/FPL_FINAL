# milestone3/app/input_preprocessing.py

"""
Input Preprocessing Module
Handles all preprocessing steps for user queries including:
1. Intent Classification
2. Entity Extraction  
3. Query Embedding (for semantic similarity search)
"""

from __future__ import annotations

from typing import Dict, Any, Optional
import numpy as np

from .intents import classify_intent, Intent
from .entities import extract_entities
from .embedding_retrieval import embed_text


class PreprocessedQuery:
    """
    Container for preprocessed query components.
    """
    def __init__(
        self,
        raw_query: str,
        intent: Intent,
        entities: Dict[str, Any],
        query_embedding: Optional[np.ndarray] = None,
        embedding_model: str = "MiniLM-L6"
    ):
        self.raw_query = raw_query
        self.intent = intent
        self.entities = entities
        self.query_embedding = query_embedding
        self.embedding_model = embedding_model
    
    def __repr__(self) -> str:
        return (
            f"PreprocessedQuery(\n"
            f"  query='{self.raw_query}',\n"
            f"  intent={self.intent},\n"
            f"  entities={self.entities},\n"
            f"  embedding_shape={self.query_embedding.shape if self.query_embedding is not None else None},\n"
            f"  embedding_model='{self.embedding_model}'\n"
            f")"
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "raw_query": self.raw_query,
            "intent": self.intent.value if hasattr(self.intent, 'value') else str(self.intent),
            "entities": self.entities,
            "has_embedding": self.query_embedding is not None,
            "embedding_dim": self.query_embedding.shape[0] if self.query_embedding is not None else None,
            "embedding_model": self.embedding_model
        }


def preprocess_query(
    query: str,
    embedding_model: str = "MiniLM-L6",
    generate_embedding: bool = True
) -> PreprocessedQuery:
    """
    Complete input preprocessing pipeline for user queries.
    
    Steps:
    1. Intent Classification - Identify query type (rule-based)
    2. Entity Extraction - Extract players, teams, positions, seasons, etc.
    3. Query Embedding - Convert text to vector representation for semantic search
    
    Args:
        query: Raw user query text
        embedding_model: Model to use for query embedding (MiniLM-L6 or MiniLM-L12)
        generate_embedding: Whether to generate query embedding (set False for baseline-only mode)
    
    Returns:
        PreprocessedQuery object containing all preprocessing outputs
    
    Example:
        >>> preprocessed = preprocess_query("Who are the top forwards in 2022?")
        >>> print(preprocessed.intent)
        Intent.PLAYER_RECOMMENDATION
        >>> print(preprocessed.entities)
        {'position': 'FWD', 'season': 2022, ...}
        >>> print(preprocessed.query_embedding.shape)
        (384,)  # MiniLM-L6 dimension
    """
    
    print(f"\n[Input Preprocessing] Processing query: '{query}'")
    
    # Step 1: Intent Classification
    intent = classify_intent(query)
    print(f"[Input Preprocessing] Intent: {intent}")
    
    # Step 2: Entity Extraction
    entities = extract_entities(query)
    print(f"[Input Preprocessing] Entities: {entities}")
    
    # Step 3: Query Embedding (conditional)
    query_embedding = None
    if generate_embedding:
        print(f"[Input Preprocessing] Generating query embedding using {embedding_model}...")
        query_embedding = embed_text(query, model_key=embedding_model)
        print(f"[Input Preprocessing] Query embedding shape: {query_embedding.shape}")
    else:
        print("[Input Preprocessing] Skipping query embedding (baseline-only mode)")
    
    # Create preprocessed query object
    preprocessed = PreprocessedQuery(
        raw_query=query,
        intent=intent,
        entities=entities,
        query_embedding=query_embedding,
        embedding_model=embedding_model
    )
    
    print(f"[Input Preprocessing] Complete!\n")
    return preprocessed


def preprocess_batch(
    queries: list[str],
    embedding_model: str = "MiniLM-L6",
    generate_embedding: bool = True
) -> list[PreprocessedQuery]:
    """
    Preprocess multiple queries in batch.
    
    Args:
        queries: List of query strings
        embedding_model: Model to use for embeddings
        generate_embedding: Whether to generate embeddings
    
    Returns:
        List of PreprocessedQuery objects
    """
    return [
        preprocess_query(q, embedding_model, generate_embedding)
        for q in queries
    ]

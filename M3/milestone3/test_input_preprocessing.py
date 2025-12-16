"""
Test script to demonstrate input preprocessing with query embedding.
Shows that query embedding now happens in the preprocessing step.
"""

from app.input_preprocessing import preprocess_query, preprocess_batch
from app.neo4j_client import Neo4jClient

def main():
    print("=" * 100)
    print("TESTING INPUT PREPROCESSING WITH QUERY EMBEDDING")
    print("=" * 100)
    
    # Test queries
    test_queries = [
        "Who are the top forwards in 2022?",
        "Best Arsenal midfielders",
        "How many goals did Haaland score?",
        "Build me a squad under 100m"
    ]
    
    print("\n" + "=" * 100)
    print("TEST 1: Individual Query Preprocessing (with embedding)")
    print("=" * 100)
    
    for query in test_queries[:2]:
        preprocessed = preprocess_query(query, embedding_model="MiniLM-L6")
        print(f"\n{preprocessed}")
        print(f"Dict format: {preprocessed.to_dict()}")
    
    print("\n" + "=" * 100)
    print("TEST 2: Baseline Mode (without embedding)")
    print("=" * 100)
    
    preprocessed_baseline = preprocess_query(
        "Top defenders in 2021",
        embedding_model="MiniLM-L6",
        generate_embedding=False  # Baseline mode doesn't need embedding
    )
    print(f"\n{preprocessed_baseline}")
    print(f"Has embedding: {preprocessed_baseline.query_embedding is not None}")
    
    print("\n" + "=" * 100)
    print("TEST 3: Different Embedding Models")
    print("=" * 100)
    
    query = "Best Liverpool players"
    
    # MiniLM-L6 (384 dimensions)
    preprocessed_l6 = preprocess_query(query, embedding_model="MiniLM-L6")
    print(f"\nMiniLM-L6: {preprocessed_l6.query_embedding.shape}")
    
    # MiniLM-L12 (384 dimensions - same architecture, different layers)
    preprocessed_l12 = preprocess_query(query, embedding_model="MiniLM-L12")
    print(f"MiniLM-L12: {preprocessed_l12.query_embedding.shape}")
    
    print("\n" + "=" * 100)
    print("TEST 4: Batch Preprocessing")
    print("=" * 100)
    
    batch_results = preprocess_batch(test_queries, embedding_model="MiniLM-L6")
    print(f"\nProcessed {len(batch_results)} queries")
    for i, result in enumerate(batch_results, 1):
        print(f"\n{i}. Query: '{result.raw_query}'")
        print(f"   Intent: {result.intent}")
        print(f"   Entities: {result.entities}")
        print(f"   Embedding: {result.query_embedding.shape if result.query_embedding is not None else 'None'}")
    
    print("\n" + "=" * 100)
    print("TEST 5: Integration with Retrieval Pipeline")
    print("=" * 100)
    
    from app.retrieval_pipeline import run_retrieval
    
    client = Neo4jClient()
    
    query = "Best goalkeepers with most saves in 2022"
    print(f"\nQuery: '{query}'")
    
    # Run retrieval in embedding mode (will use preprocessing with embedding)
    print("\n--- Embedding Mode (uses preprocessed query embedding) ---")
    result = run_retrieval(
        query,
        mode="embedding",
        client=client,
        embedding_model="MiniLM-L6"
    )
    
    if result.get("embedding"):
        print(f"Found {len(result['embedding'].get('players', []))} players")
        print(f"Query embedding shape: {result['embedding'].get('query_embedding_shape')}")
        if result['embedding'].get('players'):
            print(f"\nTop 3 results:")
            for i, player in enumerate(result['embedding']['players'][:3], 1):
                print(f"  {i}. {player['name']} ({player['team']}) - {player['total_points']} pts")
    
    client.close()
    
    print("\n" + "=" * 100)
    print("ALL TESTS COMPLETED!")
    print("=" * 100)
    print("\nKey Points:")
    print("1. Query embedding now happens in the INPUT PREPROCESSING step")
    print("2. Same embedding model used for query and player embeddings")
    print("3. Embedding can be skipped for baseline-only mode (efficiency)")
    print("4. Pre-computed embeddings passed to retrieval layer (no re-computation)")
    print("=" * 100)


if __name__ == "__main__":
    main()

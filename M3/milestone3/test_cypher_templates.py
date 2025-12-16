from app.cypher_templates import build_baseline_query
from app.intents import classify_intent
from app.entities import extract_entities
from app.neo4j_client import Neo4jClient

def main():
    client = Neo4jClient()

    questions = [
        "Top forwards in 2022 by total points",
        "most saves in last 5 gameweeks of 2021-22",
        "How many goals did Haaland score in 2022/23?",
        "Which players played for Arsenal as midfielders?",             
        "Best midfielders in 2021",
        "Liverpool fixtures in 2022-23" 
    ]

    for q in questions:
        print("=" * 100)
        print("QUESTION :", q)

        intent = classify_intent(q)
        entities = extract_entities(q)

        print("Intent   :", intent)
        print("Intent Type:", type(intent))  # DEBUG: Check type
        print("Entities :", entities)
        print("Entities Type:", type(entities))  # DEBUG: Check type

        # Build Cypher + parameters
        query, params = build_baseline_query(intent, entities)

        print("\nCypher Query:")
        print(query)
        print("\nParams:", params)

        # Execute query safely
        print("\nQuery Result (first 5 rows):")
        try:
            rows = client.run_query(query, params)
            for i, row in enumerate(rows[:5], 1):
                print(f"  {i}. {row}")
        except Exception as e:
            print("❌ Query failed:", e)

        print("=" * 100 + "\n")

    client.close()


if __name__ == "__main__":
    main()
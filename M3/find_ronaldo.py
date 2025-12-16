from neo4j import GraphDatabase
import os
from dotenv import load_dotenv

# Load environment
load_dotenv()

uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
user = os.getenv("NEO4J_USER", "neo4j")
password = os.getenv("NEO4J_PASSWORD")

driver = GraphDatabase.driver(uri, auth=(user, password))

with driver.session() as session:
    # Search for Ronaldo
    result = session.run("""
        MATCH (p:Player)
        WHERE toLower(p.player_name) CONTAINS 'ronaldo'
        RETURN p.player_name as name
        ORDER BY name
    """)
    
    print("Players with 'ronaldo' in name:")
    for record in result:
        print(f"  - {record['name']}")

driver.close()

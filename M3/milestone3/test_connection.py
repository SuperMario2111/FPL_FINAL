# milestone3/test_connection.py

from app.neo4j_client import Neo4jClient

client = Neo4jClient()

print("Testing Neo4j connection...")
rows = client.run_query("MATCH (n) RETURN n LIMIT 5")
print(rows)

client.close()

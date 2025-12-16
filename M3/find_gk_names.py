import sys
sys.path.append('c:/Users/LOQ/OneDrive/Desktop/M3_working/M3')

from milestone3.app.neo4j_client import Neo4jClient

client = Neo4jClient()

# Search for De Gea and Lloris
query = """
MATCH (p:Player)
WHERE p.player_name =~ '(?i).*de gea.*' OR p.player_name =~ '(?i).*lloris.*' OR p.player_name =~ '(?i).*de quintana.*'
RETURN p.player_name AS name
ORDER BY name
"""

results = client.run_query(query)
print("Found players:")
for r in results:
    print(f"  - {r['name']}")

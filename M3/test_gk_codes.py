import requests

# Test URLs for historical players
test_players = {
    "De Gea": [17572, 10063, 87937],  # Common De Gea codes
    "Lloris": [37915, 37916, 11966],  # Common Lloris codes  
}

for player, codes in test_players.items():
    print(f"\n--- Testing {player} ---")
    for code in codes:
        url = f"https://resources.premierleague.com/premierleague/photos/players/110x140/p{code}.png"
        try:
            response = requests.head(url, timeout=2)
            status = "✓ WORKS" if response.status_code == 200 else f"✗ {response.status_code}"
            print(f"{code}: {status}")
        except Exception as e:
            print(f"{code}: ✗ Error - {e}")

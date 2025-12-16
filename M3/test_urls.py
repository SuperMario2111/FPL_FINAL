import requests

# Test the Premier League photo URLs
test_players = {
    "Harry Kane": "https://resources.premierleague.com/premierleague/photos/players/110x140/p134076.png",
    "Ivan Toney": "https://resources.premierleague.com/premierleague/photos/players/110x140/p150047.png",
    "Ollie Watkins": "https://resources.premierleague.com/premierleague/photos/players/110x140/p152960.png",
    "Jarrod Bowen": "https://resources.premierleague.com/premierleague/photos/players/110x140/p158086.png",
}

print("Testing Premier League photo URLs:\n")
for player, url in test_players.items():
    try:
        response = requests.head(url, timeout=3)
        status = "✓" if response.status_code == 200 else f"✗ ({response.status_code})"
        print(f"{status} {player}: {url}")
    except Exception as e:
        print(f"✗ {player}: ERROR - {str(e)}")

# Try alternative format
print("\n\nTrying 250x250 format:\n")
for player, url in test_players.items():
    alt_url = url.replace("110x140", "250x250")
    try:
        response = requests.head(alt_url, timeout=3)
        status = "✓" if response.status_code == 200 else f"✗ ({response.status_code})"
        print(f"{status} {player}: {alt_url}")
    except Exception as e:
        print(f"✗ {player}: ERROR - {str(e)}")

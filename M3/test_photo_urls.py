import requests

# Test various photo URL formats
players_to_test = {
    "Harry Kane": [
        "https://resources.premierleague.com/premierleague/photos/players/110x140/p134076.png",
        "https://resources.premierleague.com/premierleague/photos/players/250x250/p134076.png",
        "https://fantasy.premierleague.com/dist/img/shirts/standard/shirt_6-66.png",
    ],
    "Mohamed Salah": [
        "https://resources.premierleague.com/premierleague/photos/players/110x140/p118748.png",
        "https://resources.premierleague.com/premierleague/photos/players/250x250/p118748.png",
    ],
    "Cristiano Ronaldo": [
        "https://resources.premierleague.com/premierleague/photos/players/110x140/p14937.png",
        "https://resources.premierleague.com/premierleague/photos/players/250x250/p14937.png",
    ]
}

print("Testing photo URLs...\n")
for player, urls in players_to_test.items():
    print(f"{player}:")
    for url in urls:
        try:
            response = requests.head(url, timeout=5)
            status = "✓ WORKS" if response.status_code == 200 else f"✗ FAILED ({response.status_code})"
            print(f"  {status}: {url}")
        except Exception as e:
            print(f"  ✗ ERROR: {url} - {str(e)}")
    print()

import requests
import time

# Test all the historical player codes we have
players_to_test = {
    "Harry Kane": 78830,
    "Kevin De Bruyne": 61366,
    "Mohamed Salah": 118748,
    "Son Heung-Min": 85971,
    "Erling Haaland": 223094,
    "Bukayo Saka": 223340,
    "Ivan Toney": 106681,
    "Ollie Watkins": 152960,
    "Jarrod Bowen": 158086,
    "Marcus Rashford": 176297,
    "Phil Foden": 209244,
    "Cristiano Ronaldo": 14937,
    "Bruno Fernandes": 141746,
    "Trent Alexander-Arnold": 193348,
}

print("Testing all historical player photo codes:\n")
working = []
not_working = []

for player, code in players_to_test.items():
    url = f"https://resources.premierleague.com/premierleague/photos/players/110x140/p{code}.png"
    try:
        response = requests.head(url, timeout=3)
        if response.status_code == 200:
            print(f"✓ {player}: p{code} WORKS")
            working.append((player, code))
        else:
            print(f"✗ {player}: p{code} FAILED ({response.status_code})")
            not_working.append((player, code))
    except Exception as e:
        print(f"✗ {player}: p{code} ERROR")
        not_working.append((player, code))
    time.sleep(0.2)  # Small delay to avoid rate limiting

print(f"\n\nSummary:")
print(f"Working: {len(working)}/{len(players_to_test)}")
print(f"Not Working: {len(not_working)}/{len(players_to_test)}")

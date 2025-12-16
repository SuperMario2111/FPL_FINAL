import requests

# Fetch FPL data
data = requests.get('https://fantasy.premierleague.com/api/bootstrap-static/').json()

# Find De Gea, Alisson, and Lloris
players_to_find = ['de gea', 'alisson', 'becker', 'lloris']

for search_term in players_to_find:
    print(f"\n--- Searching for: {search_term} ---")
    players = [p for p in data['elements'] if search_term in p['web_name'].lower() or search_term in p['second_name'].lower() or search_term in p['first_name'].lower()]
    for p in players[:5]:
        print(f"{p['web_name']} {p['first_name']} {p['second_name']}, Code: {p['code']}")

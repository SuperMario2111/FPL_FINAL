import requests

# Fetch FPL data
data = requests.get('https://fantasy.premierleague.com/api/bootstrap-static/').json()

# Find Alisson
players = [p for p in data['elements'] if 'alisson' in p['web_name'].lower() or 'alisson' in p['second_name'].lower() or 'becker' in p['second_name'].lower()]

for p in players[:5]:
    print(f"{p['web_name']} {p['second_name']}, Code: {p['code']}")

import requests

# Fetch current FPL data
response = requests.get('https://fantasy.premierleague.com/api/bootstrap-static/', timeout=10)
data = response.json()

# Search for Kane and De Bruyne
search_names = ['kane', 'de bruyne', 'bruyne', 'kevin']

print("Searching for Kane and De Bruyne in FPL API:\n")
for player in data['elements']:
    first = player.get('first_name', '').lower()
    second = player.get('second_name', '').lower()
    web = player.get('web_name', '').lower()
    full = f"{first} {second}"
    
    # Check if any search term matches
    if any(term in full or term in web or term in second for term in search_names):
        print(f"Name: {player['first_name']} {player['second_name']}")
        print(f"Web Name: {player['web_name']}")
        print(f"Code: {player['code']}")
        print(f"Photo URL: https://resources.premierleague.com/premierleague/photos/players/110x140/p{player['code']}.png")
        print()

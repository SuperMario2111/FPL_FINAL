import requests

response = requests.get('https://fantasy.premierleague.com/api/bootstrap-static/', timeout=10)
data = response.json()

# Search for the missing players
search_names = ['watkins', 'bowen', 'alexander-arnold', 'trent']

print("Finding correct codes for missing players:\n")
for player in data['elements']:
    first = player.get('first_name', '').lower()
    second = player.get('second_name', '').lower()
    web = player.get('web_name', '').lower()
    full = f"{first} {second}"
    
    for search in search_names:
        if search in full or search in web or search in second:
            print(f"Name: {player['first_name']} {player['second_name']}")
            print(f"Web Name: {player['web_name']}")
            print(f"Code: {player['code']}")
            print(f"Photo: https://resources.premierleague.com/premierleague/photos/players/110x140/p{player['code']}.png\n")
            break

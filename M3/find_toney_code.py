import requests

# Search FPL API for Ivan Toney
try:
    response = requests.get('https://fantasy.premierleague.com/api/bootstrap-static/', timeout=10)
    data = response.json()
    
    print("Searching for Ivan Toney in current FPL API:\n")
    found = False
    for player in data['elements']:
        first = player.get('first_name', '')
        second = player.get('second_name', '')
        web = player.get('web_name', '')
        
        if 'toney' in second.lower() or 'toney' in web.lower():
            print(f"Found: {first} {second}")
            print(f"Web Name: {web}")
            print(f"Code: {player['code']}")
            print(f"Team ID: {player['team']}")
            print(f"Photo URL: https://resources.premierleague.com/premierleague/photos/players/110x140/p{player['code']}.png")
            print()
            found = True
    
    if not found:
        print("Ivan Toney not found in current FPL API (may have transferred or not in current season)")
        print("\nLet me check the archive or try alternative photo sources...")
        
        # Try known Brentford/Newcastle codes
        test_codes = [106681, 150047, 171146, 191119, 166201]
        print("\nTesting alternative photo codes:")
        for code in test_codes:
            url = f"https://resources.premierleague.com/premierleague/photos/players/110x140/p{code}.png"
            try:
                r = requests.head(url, timeout=3)
                if r.status_code == 200:
                    print(f"✓ WORKS: p{code}")
            except:
                pass
                
except Exception as e:
    print(f"Error: {e}")

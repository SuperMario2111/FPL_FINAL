import requests

# Test Ivan Toney photo URLs with different codes
toney_codes = [150047, 171146, 191119, 106681]

print("Testing Ivan Toney photo URLs:\n")
for code in toney_codes:
    url = f"https://resources.premierleague.com/premierleague/photos/players/110x140/p{code}.png"
    try:
        response = requests.head(url, timeout=3)
        status = "✓ WORKS" if response.status_code == 200 else f"✗ Failed ({response.status_code})"
        print(f"{status}: p{code} - {url}")
    except Exception as e:
        print(f"✗ Error: p{code} - {str(e)}")

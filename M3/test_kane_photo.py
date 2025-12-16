import requests

# Test Harry Kane photo URLs with different codes
kane_codes = [134076, 78830, 39270, 14937]

print("Testing Harry Kane photo URLs:\n")
for code in kane_codes:
    url = f"https://resources.premierleague.com/premierleague/photos/players/110x140/p{code}.png"
    try:
        response = requests.head(url, timeout=3)
        status = "✓ WORKS" if response.status_code == 200 else f"✗ Failed ({response.status_code})"
        print(f"{status}: p{code} - {url}")
    except Exception as e:
        print(f"✗ Error: p{code} - {str(e)}")

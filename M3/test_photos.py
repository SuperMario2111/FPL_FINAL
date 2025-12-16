import requests
import time

# Test the specific photo URLs
test_urls = {
    "Alisson (116535)": "https://resources.premierleague.com/premierleague/photos/players/110x140/p116535.png",
    "De Gea (17572)": "https://resources.premierleague.com/premierleague/photos/players/110x140/p17572.png",
}

for player, url in test_urls.items():
    try:
        response = requests.head(url, timeout=3, allow_redirects=True)
        print(f"{player}: Status {response.status_code} - {'✓ WORKS' if response.status_code == 200 else '✗ FAILED'}")
        
        # Also try GET request
        response2 = requests.get(url, timeout=3, allow_redirects=True)
        print(f"  GET Status: {response2.status_code}, Content-Length: {len(response2.content)} bytes")
    except Exception as e:
        print(f"{player}: ✗ Error - {e}")
    time.sleep(0.5)

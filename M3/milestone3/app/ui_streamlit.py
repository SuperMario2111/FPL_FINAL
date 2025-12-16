from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List
import hashlib
import requests
import base64

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px

# ────────────────────────────────────────────────────────────
# 1. Ensure Python can import the local `app` package
# ────────────────────────────────────────────────────────────
THIS_FILE = Path(__file__).resolve()
PROJECT_ROOT = THIS_FILE.parents[1]  # .../M3/milestone3

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# NOW import after sys.path is fixed
from app.neo4j_client import Neo4jClient
from app.retrieval_pipeline import run_retrieval
from app.llm_layer import generate_answer
from app.config import HF_TOKEN
from app.model_evaluator import ModelEvaluator  # ← MOVED HERE

# ────────────────────────────────────────────────────────────
# 2. Player Photo Helper (UI Avatars with Team Colors)
# ────────────────────────────────────────────────────────────
TEAM_COLORS = {
    "Arsenal": "EF0107",
    "Aston Villa": "95BFE5",
    "Bournemouth": "DA291C",
    "Brentford": "FBB800",
    "Brighton": "0057B8",
    "Chelsea": "034694",
    "Crystal Palace": "1B458F",
    "Everton": "003399",
    "Fulham": "000000",
    "Leeds": "FFCD00",
    "Leicester": "003090",
    "Liverpool": "C8102E",
    "Man City": "6CABDD",
    "Man Utd": "DA291C",
    "Newcastle": "241F20",
    "Nott'm Forest": "DD0000",
    "Southampton": "D71920",
    "Spurs": "132257",
    "West Ham": "7A263A",
    "Wolves": "FDB913",
}

POSITION_COLORS = {
    "GK": "FFC107",
    "DEF": "2196F3",
    "MID": "4CAF50",
    "FWD": "F44336",
}


@st.cache_data(ttl=3600)
def get_fpl_players_database():
    """
    Fetch and cache all FPL players from the API + historical players
    Returns a dictionary mapping player names to photo codes
    """
    # Historical players from 2021-22 and 2022-23 seasons (hardcoded photo codes)
    historical_players = {
        "harry kane": 78830,
        "kane": 78830,
        "kevin de bruyne": 61366,
        "de bruyne": 61366,
        "kevin": 61366,
        "mohamed salah": 118748,
        "salah": 118748,
        "son heung-min": 85971,
        "heung-min son": 85971,
        "son": 85971,
        "erling haaland": 223094,
        "haaland": 223094,
        "bukayo saka": 223340,
        "saka": 223340,
        "ivan toney": 106681,
        "toney": 106681,
        "ollie watkins": 178301,
        "watkins": 178301,
        "jarrod bowen": 178186,
        "bowen": 178186,
        "marcus rashford": 176297,
        "rashford": 176297,
        "phil foden": 209244,
        "foden": 209244,
        "martin ødegaard": 184341,
        "martin odegaard": 184341,
        "odegaard": 184341,
        "ødegaard": 184341,
        "cristiano ronaldo": 14937,
        "cristiano ronaldo dos santos aveiro": 14937,
        "ronaldo": 14937,
        "bruno fernandes": 141746,
        "fernandes": 141746,
        "bruno": 141746,
        "jack grealish": 96802,
        "grealish": 96802,
        "trent alexander-arnold": 164140,
        "alexander-arnold": 164140,
        "trent": 164140,
        "alisson": 116535,
        "alisson ramses becker": 116535,
        "alisson becker": 116535,
        "hugo lloris": 37915,
        "lloris": 37915,
        "david de gea quintana": 17572,
        "david de gea": 17572,
        "de gea": 17572,
    }
    
    player_map = historical_players.copy()
    
    try:
        response = requests.get(
            'https://fantasy.premierleague.com/api/bootstrap-static/',
            timeout=10
        )
        if response.status_code == 200:
            data = response.json()
            
            for player in data.get('elements', []):
                first_name = player.get('first_name', '').strip()
                second_name = player.get('second_name', '').strip()
                web_name = player.get('web_name', '').strip()
                player_code = player.get('code')
                
                if player_code:
                    # Store multiple name variations
                    full_name = f"{first_name} {second_name}".lower()
                    player_map[full_name] = player_code
                    player_map[web_name.lower()] = player_code
                    player_map[second_name.lower()] = player_code
    except Exception as e:
        print(f"Error fetching FPL data: {e}")
    
    return player_map


def get_fpl_player_photo(player_name: str) -> str:
    """
    Get official FPL player photo using cached database
    Returns the photo URL or None if not found
    """
    player_db = get_fpl_players_database()
    if not player_db:
        return None
    
    # Try exact match first
    search_name = player_name.lower().strip()
    if search_name in player_db:
        photo_url = f"https://resources.premierleague.com/premierleague/photos/players/110x140/p{player_db[search_name]}.png"
        print(f"[PHOTO] Exact match for '{player_name}' -> code {player_db[search_name]}")
        return photo_url
    
    # Try partial match with word boundaries (more precise)
    # Split both search name and database name into words
    search_words = set(search_name.split())
    best_match = None
    best_match_score = 0
    best_match_length = 999  # Prefer shorter matches (more specific)
    
    for name, code in player_db.items():
        db_words = set(name.split())
        # Calculate match score (how many words match)
        match_score = len(search_words & db_words)
        name_length = len(name)
        
        # Require at least 2 matching words OR full name match for common words like "de"
        if match_score >= 2 or (match_score == 1 and len(search_words) == 1):
            # Prefer matches with higher score, or same score but shorter names (more specific)
            if match_score > best_match_score or (match_score == best_match_score and name_length < best_match_length):
                best_match_score = match_score
                best_match = code
                best_match_length = name_length
    
    if best_match:
        photo_url = f"https://resources.premierleague.com/premierleague/photos/players/110x140/p{best_match}.png"
        print(f"[PHOTO] Partial match for '{player_name}' -> code {best_match}")
        return photo_url
    
    print(f"[PHOTO] No match found for '{player_name}'")
    return None


def get_player_photo_url(player_name: str, team: str = None, position: str = None) -> str:
    """
    Get official FPL player photo or fallback to styled avatar
    
    Args:
        player_name: Full player name
        team: Team name (optional)
        position: Position (optional)
    
    Returns:
        Player photo URL
    """
    # Try to get official FPL photo
    fpl_photo = get_fpl_player_photo(player_name)
    if fpl_photo:
        return fpl_photo
    
    # Fallback: Create professional initials avatar
    name_parts = player_name.strip().split()
    if len(name_parts) >= 2:
        initials = f"{name_parts[0][0]}{name_parts[-1][0]}".upper()
    else:
        initials = player_name[:2].upper() if len(player_name) >= 2 else "PL"
    
    # Position-based colors
    if position == "GK":
        bg_color = "FFD700"
    elif position == "DEF":
        bg_color = "2196F3"
    elif position == "MID":
        bg_color = "4CAF50"
    elif position == "FWD":
        bg_color = "F44336"
    else:
        name_hash = int(hashlib.md5(player_name.encode()).hexdigest(), 16)
        colors = ["667eea", "764ba2", "f093fb", "4facfe", "43e97b", "fa709a"]
        bg_color = colors[name_hash % len(colors)]
    
    return f"https://ui-avatars.com/api/?name={initials}&size=120&bold=true&background={bg_color}&color=fff&font-size=0.40&rounded=false&uppercase=true"
    
    # Legacy photo map (kept for reference, external URLs are unreliable in browsers)
    player_photo_map_legacy = {
        "mohamed salah": "https://resources.premierleague.com/premierleague/photos/players/110x140/p118748.png",
        "harry kane": "https://resources.premierleague.com/premierleague/photos/players/110x140/p134076.png",
        "erling haaland": "https://resources.premierleague.com/premierleague/photos/players/110x140/p223094.png",
        "bukayo saka": "https://resources.premierleague.com/premierleague/photos/players/110x140/p223340.png",
        "kevin de bruyne": "https://resources.premierleague.com/premierleague/photos/players/110x140/p61366.png",
        "heung-min son": "https://resources.premierleague.com/premierleague/photos/players/110x140/p85971.png",
        "son heung-min": "https://resources.premierleague.com/premierleague/photos/players/110x140/p85971.png",
        "trent alexander-arnold": "https://resources.premierleague.com/premierleague/photos/players/110x140/p193348.png",
        "jarrod bowen": "https://resources.premierleague.com/premierleague/photos/players/110x140/p158086.png",
        "martin ødegaard": "https://resources.premierleague.com/premierleague/photos/players/110x140/p184341.png",
        "martin odegaard": "https://resources.premierleague.com/premierleague/photos/players/110x140/p184341.png",
        "alisson": "https://resources.premierleague.com/premierleague/photos/players/110x140/p116535.png",
        "alisson ramses becker": "https://resources.premierleague.com/premierleague/photos/players/110x140/p116535.png",
        "alisson becker": "https://resources.premierleague.com/premierleague/photos/players/110x140/p116535.png",
        "ivan toney": "https://resources.premierleague.com/premierleague/photos/players/110x140/p150047.png",
        "james maddison": "https://resources.premierleague.com/premierleague/photos/players/110x140/p124739.png",
        "virgil van dijk": "https://resources.premierleague.com/premierleague/photos/players/110x140/p97032.png",
        "andrew robertson": "https://resources.premierleague.com/premierleague/photos/players/110x140/p114651.png",
        "andy robertson": "https://resources.premierleague.com/premierleague/photos/players/110x140/p114651.png",
        "ollie watkins": "https://resources.premierleague.com/premierleague/photos/players/110x140/p152960.png",
        "james ward-prowse": "https://resources.premierleague.com/premierleague/photos/players/110x140/p110979.png",
        "leandro trossard": "https://resources.premierleague.com/premierleague/photos/players/110x140/p155749.png",
        "josé sá": "https://resources.premierleague.com/premierleague/photos/players/110x140/p226308.png",
        "jose sa": "https://resources.premierleague.com/premierleague/photos/players/110x140/p226308.png",
        "josé malheiro de sá": "https://resources.premierleague.com/premierleague/photos/players/110x140/p226308.png",
        "nick pope": "https://resources.premierleague.com/premierleague/photos/players/110x140/p54694.png",
        "phil foden": "https://resources.premierleague.com/premierleague/photos/players/110x140/p209244.png",
        "aaron ramsdale": "https://resources.premierleague.com/premierleague/photos/players/110x140/p170780.png",
        "ederson": "https://resources.premierleague.com/premierleague/photos/players/110x140/p121160.png",
        "ederson santana de moraes": "https://resources.premierleague.com/premierleague/photos/players/110x140/p121160.png",
        "ederson moraes": "https://resources.premierleague.com/premierleague/photos/players/110x140/p121160.png",
        "harvey barnes": "https://resources.premierleague.com/premierleague/photos/players/110x140/p164750.png",
        "bryan mbeumo": "https://resources.premierleague.com/premierleague/photos/players/110x140/p191798.png",
        "marcus rashford": "https://resources.premierleague.com/premierleague/photos/players/110x140/p176297.png",
        "raheem sterling": "https://resources.premierleague.com/premierleague/photos/players/110x140/p106620.png",
        "lukasz fabianski": "https://resources.premierleague.com/premierleague/photos/players/110x140/p40695.png",
        "lukasz fabiański": "https://resources.premierleague.com/premierleague/photos/players/110x140/p40695.png",
        "riyad mahrez": "https://resources.premierleague.com/premierleague/photos/players/110x140/p111202.png",
        "david raya": "https://resources.premierleague.com/premierleague/photos/players/110x140/p161411.png",
        "david raya martin": "https://resources.premierleague.com/premierleague/photos/players/110x140/p161411.png",
        "ilkay gündogan": "https://resources.premierleague.com/premierleague/photos/players/110x140/p53469.png",
        "ilkay gundogan": "https://resources.premierleague.com/premierleague/photos/players/110x140/p53469.png",
        "mason mount": "https://resources.premierleague.com/premierleague/photos/players/110x140/p186202.png",
        "jack harrison": "https://resources.premierleague.com/premierleague/photos/players/110x140/p146674.png",
        "tyrone mings": "https://resources.premierleague.com/premierleague/photos/players/110x140/p124252.png",
        "hugo lloris": "https://resources.premierleague.com/premierleague/photos/players/110x140/p37915.png",
        "pascal groß": "https://resources.premierleague.com/premierleague/photos/players/110x140/p107184.png",
        "pascal gross": "https://resources.premierleague.com/premierleague/photos/players/110x140/p107184.png",
        "gabriel jesus": "https://resources.premierleague.com/premierleague/photos/players/110x140/p146779.png",
        "gabriel fernando de jesus": "https://resources.premierleague.com/premierleague/photos/players/110x140/p146779.png",
        "wilfried zaha": "https://resources.premierleague.com/premierleague/photos/players/110x140/p101668.png",
        "jacob ramsey": "https://resources.premierleague.com/premierleague/photos/players/110x140/p231572.png",
        "saïd benrahma": "https://resources.premierleague.com/premierleague/photos/players/110x140/p171233.png",
        "said benrahma": "https://resources.premierleague.com/premierleague/photos/players/110x140/p171233.png",
        "jordan pickford": "https://resources.premierleague.com/premierleague/photos/players/110x140/p107073.png",
        "rodri": "https://resources.premierleague.com/premierleague/photos/players/110x140/p169194.png",
        "rodrigo hernandez": "https://resources.premierleague.com/premierleague/photos/players/110x140/p169194.png",
        "alexis mac allister": "https://resources.premierleague.com/premierleague/photos/players/110x140/p231789.png",
        "callum wilson": "https://resources.premierleague.com/premierleague/photos/players/110x140/p93043.png",
        "douglas luiz": "https://resources.premierleague.com/premierleague/photos/players/110x140/p167940.png",
        "douglas luiz soares de paulo": "https://resources.premierleague.com/premierleague/photos/players/110x140/p167940.png",
        "pierre-emile højbjerg": "https://resources.premierleague.com/premierleague/photos/players/110x140/p119291.png",
        "pierre-emile hojbjerg": "https://resources.premierleague.com/premierleague/photos/players/110x140/p119291.png",
        "eric dier": "https://resources.premierleague.com/premierleague/photos/players/110x140/p108224.png",
        "fabian schär": "https://resources.premierleague.com/premierleague/photos/players/110x140/p109190.png",
        "fabian schar": "https://resources.premierleague.com/premierleague/photos/players/110x140/p109190.png",
        "kieran trippier": "https://resources.premierleague.com/premierleague/photos/players/110x140/p66969.png",
        "michail antonio": "https://resources.premierleague.com/premierleague/photos/players/110x140/p90853.png",
        "emiliano buendia": "https://resources.premierleague.com/premierleague/photos/players/110x140/p171381.png",
        "emiliano buendía stati": "https://resources.premierleague.com/premierleague/photos/players/110x140/p171381.png",
        "bruno fernandes": "https://resources.premierleague.com/premierleague/photos/players/110x140/p141746.png",
        "reece james": "https://resources.premierleague.com/premierleague/photos/players/110x140/p221115.png",
        "william saliba": "https://resources.premierleague.com/premierleague/photos/players/110x140/p226597.png",
        "gabriel": "https://resources.premierleague.com/premierleague/photos/players/110x140/p211881.png",
        "gabriel magalhães": "https://resources.premierleague.com/premierleague/photos/players/110x140/p211881.png",
        "rúben dias": "https://resources.premierleague.com/premierleague/photos/players/110x140/p184573.png",
        "ruben dias": "https://resources.premierleague.com/premierleague/photos/players/110x140/p184573.png",
        "bernardo silva": "https://resources.premierleague.com/premierleague/photos/players/110x140/p140386.png",
        "jack grealish": "https://resources.premierleague.com/premierleague/photos/players/110x140/p96802.png",
        "cristiano ronaldo": "https://resources.premierleague.com/premierleague/photos/players/110x140/p14937.png",
        "cristiano ronaldo dos santos aveiro": "https://resources.premierleague.com/premierleague/photos/players/110x140/p14937.png",
        # Additional players for wider coverage
        "cole palmer": "https://resources.premierleague.com/premierleague/photos/players/110x140/p244854.png",
        "alexander isak": "https://resources.premierleague.com/premierleague/photos/players/110x140/p191422.png",
        "darwin núñez": "https://resources.premierleague.com/premierleague/photos/players/110x140/p232411.png",
        "darwin nunez": "https://resources.premierleague.com/premierleague/photos/players/110x140/p232411.png",
        "joão pedro": "https://resources.premierleague.com/premierleague/photos/players/110x140/p228618.png",
        "joao pedro": "https://resources.premierleague.com/premierleague/photos/players/110x140/p228618.png",
        "diogo jota": "https://resources.premierleague.com/premierleague/photos/players/110x140/p170738.png",
        "luis díaz": "https://resources.premierleague.com/premierleague/photos/players/110x140/p226221.png",
        "luis diaz": "https://resources.premierleague.com/premierleague/photos/players/110x140/p226221.png",
        "luis fernando díaz marulanda": "https://resources.premierleague.com/premierleague/photos/players/110x140/p226221.png",
        "pedro neto": "https://resources.premierleague.com/premierleague/photos/players/110x140/p204544.png",
        "eberechi eze": "https://resources.premierleague.com/premierleague/photos/players/110x140/p193235.png",
        "dominic solanke": "https://resources.premierleague.com/premierleague/photos/players/110x140/p177815.png",
        "julián álvarez": "https://resources.premierleague.com/premierleague/photos/players/110x140/p230082.png",
        "julian alvarez": "https://resources.premierleague.com/premierleague/photos/players/110x140/p230082.png",
        "anthony gordon": "https://resources.premierleague.com/premierleague/photos/players/110x140/p229384.png",
        "miguel almirón": "https://resources.premierleague.com/premierleague/photos/players/110x140/p121677.png",
        "miguel almiron": "https://resources.premierleague.com/premierleague/photos/players/110x140/p121677.png",
        "matheus cunha": "https://resources.premierleague.com/premierleague/photos/players/110x140/p171778.png",
        "yoane wissa": "https://resources.premierleague.com/premierleague/photos/players/110x140/p180061.png",
        "dejan kulusevski": "https://resources.premierleague.com/premierleague/photos/players/110x140/p205651.png",
        "richarlison": "https://resources.premierleague.com/premierleague/photos/players/110x140/p152302.png",
        "richarlison de andrade": "https://resources.premierleague.com/premierleague/photos/players/110x140/p152302.png",
    }


# ────────────────────────────────────────────────────────────
# 3. Streamlit page config
# ────────────────────────────────────────────────────────────
from PIL import Image
page_icon = Image.open('c:/Users/LOQ/OneDrive/Desktop/M3_working (3)/M3_working/M3/Logo.png')

st.set_page_config(
    page_title="FPL Intelligence Hub",
    page_icon=page_icon,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ────────────────────────────────────────────────────────────
# Global styling
# ────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Rajdhani:wght@400;600;700&display=swap');

    :root {
        --fpl-purple: #37003c;
        --fpl-pink: #ff2882;
        --fpl-cyan: #00ff87;
        --fpl-dark: #1a1a2e;
        --fpl-card-bg: rgba(12, 12, 30, 0.95);
        --grass-green: #2ecc71;
        --pitch-dark: #0a4d2e;
    }

    .main {
        background: 
            repeating-linear-gradient(
                0deg,
                rgba(14, 77, 46, 0.1) 0px,
                rgba(14, 77, 46, 0.1) 40px,
                rgba(10, 60, 38, 0.15) 40px,
                rgba(10, 60, 38, 0.15) 80px
            ),
            radial-gradient(circle at top, #37003c 0%, #0b1020 40%, #050814 100%);
        position: relative;
    }

    @keyframes stadium-lights {
        0%, 100% { opacity: 0.3; }
        50% { opacity: 0.6; }
    }

    .main::before {
        content: '';
        position: fixed;
        top: 0;
        left: 0;
        right: 0;
        height: 200px;
        background: radial-gradient(ellipse at top, rgba(255, 255, 255, 0.1) 0%, transparent 70%);
        pointer-events: none;
        animation: stadium-lights 4s ease-in-out infinite;
        z-index: 0;
    }

    .fpl-header {
        background: 
            linear-gradient(135deg, rgba(55, 0, 60, 0.95), rgba(74, 14, 78, 0.95)),
            url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cpath d='M30 0l5 15h16l-13 10 5 15-13-10-13 10 5-15-13-10h16z' fill='%2300ff87' fill-opacity='0.05'/%3E%3C/svg%3E");
        padding: 2rem 2.5rem;
        border-radius: 20px;
        margin-bottom: 2rem;
        box-shadow: 
            0 15px 40px rgba(0, 0, 0, 0.7),
            inset 0 1px 0 rgba(255, 255, 255, 0.1);
        border: 2px solid rgba(0, 255, 135, 0.3);
        position: relative;
        overflow: hidden;
    }

    .fpl-header::after {
        content: '⚽';
        position: absolute;
        right: 30px;
        top: 50%;
        transform: translateY(-50%);
        font-size: 8rem;
        opacity: 0.08;
        animation: rotate-ball 20s linear infinite;
    }

    @keyframes rotate-ball {
        from { transform: translateY(-50%) rotate(0deg); }
        to { transform: translateY(-50%) rotate(360deg); }
    }

    .main-title {
        font-family: 'Bebas Neue', sans-serif;
        font-size: 3.5rem;
        font-weight: 900;
        color: white;
        margin: 0;
        text-shadow: 
            0 0 20px rgba(0, 255, 135, 0.5),
            0 4px 12px rgba(0,0,0,0.8);
        letter-spacing: 2px;
        position: relative;
        z-index: 1;
    }

    .subtitle {
        font-family: 'Rajdhani', sans-serif;
        font-size: 1.15rem;
        color: var(--fpl-cyan);
        margin-top: 0.5rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 1px;
        position: relative;
        z-index: 1;
    }

    [data-testid="stSidebar"] {
        background: 
            linear-gradient(180deg, 
                var(--fpl-purple) 0%, 
                #2d0034 50%,
                #1a0020 100%
            );
        border-right: 2px solid rgba(0, 255, 135, 0.2);
    }

    [data-testid="stSidebar"]::before {
        content: '⚽ 🏆 ⚽';
        display: block;
        text-align: center;
        font-size: 1.5rem;
        padding: 1rem 0;
        opacity: 0.3;
    }

    [data-testid="stSidebar"] h2, 
    [data-testid="stSidebar"] h3 {
        font-family: 'Bebas Neue', sans-serif;
        color: var(--fpl-cyan);
        font-weight: 700;
        letter-spacing: 1px;
        text-shadow: 0 2px 8px rgba(0, 255, 135, 0.3);
    }

    [data-testid="stSidebar"] label {
        font-family: 'Rajdhani', sans-serif;
        color: white !important;
        font-weight: 600;
    }

    .stTextInput input {
        background: 
            linear-gradient(90deg, 
                rgba(255, 255, 255, 0.03) 0%,
                rgba(255, 255, 255, 0.08) 50%,
                rgba(255, 255, 255, 0.03) 100%
            );
        border: 2px solid rgba(0, 255, 135, 0.2);
        border-radius: 12px;
        color: white;
        font-size: 1.1rem;
        padding: 1rem 1.2rem;
        font-family: 'Rajdhani', sans-serif;
        font-weight: 600;
        transition: all 0.3s ease;
    }

    .stTextInput input:focus {
        border-color: var(--fpl-pink);
        box-shadow: 
            0 0 25px rgba(255, 40, 130, 0.4),
            0 0 50px rgba(0, 255, 135, 0.2);
        background: rgba(255, 255, 255, 0.1);
    }

    .stButton button {
        background: linear-gradient(135deg, var(--fpl-pink) 0%, #ff0066 100%);
        color: white;
        font-family: 'Bebas Neue', sans-serif;
        font-weight: 700;
        font-size: 1.3rem;
        letter-spacing: 1px;
        padding: 0.8rem 2rem;
        border: none;
        border-radius: 50px;
        box-shadow: 
            0 6px 20px rgba(255, 40, 130, 0.5),
            inset 0 1px 0 rgba(255, 255, 255, 0.2);
        transition: all 0.3s cubic-bezier(0.68, -0.55, 0.265, 1.55);
        position: relative;
        overflow: hidden;
    }

    .stButton button::before {
        content: '';
        position: absolute;
        top: 50%;
        left: 50%;
        width: 0;
        height: 0;
        background: rgba(255, 255, 255, 0.2);
        border-radius: 50%;
        transform: translate(-50%, -50%);
        transition: width 0.6s, height 0.6s;
    }

    .stButton button:hover::before {
        width: 300px;
        height: 300px;
    }

    .stButton button:hover {
        transform: translateY(-3px) scale(1.05);
        box-shadow: 
            0 10px 30px rgba(255, 40, 130, 0.8),
            0 0 40px rgba(0, 255, 135, 0.3);
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 10px;
        background: linear-gradient(135deg, rgba(55, 0, 60, 0.5), rgba(12, 12, 30, 0.8));
        padding: 1rem;
        border-radius: 15px;
        margin-bottom: 2rem;
    }
    
    .stTabs [data-baseweb="tab"] {
        height: 60px;
        background: rgba(0, 0, 0, 0.3);
        border-radius: 10px;
        padding: 0 2rem;
        font-family: 'Bebas Neue', sans-serif;
        font-size: 1.2rem;
        color: rgba(255, 255, 255, 0.7);
        border: 2px solid transparent;
        transition: all 0.3s ease;
    }
    
    .stTabs [data-baseweb="tab"]:hover {
        background: rgba(0, 255, 135, 0.1);
        border-color: var(--fpl-cyan);
        color: var(--fpl-cyan);
        transform: translateY(-2px);
    }
    
    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, var(--fpl-cyan), var(--fpl-pink));
        color: white;
        border-color: var(--fpl-cyan);
        box-shadow: 0 5px 20px rgba(0, 255, 135, 0.4);
    }
    
    .stTabs [data-baseweb="tab-panel"] {
        padding-top: 2rem;
    }

    .player-card {
        background: rgba(0, 0, 0, 0.4);
        padding: 0;
        border-radius: 12px;
        margin: 0.5rem 0;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        cursor: pointer;
        position: relative;
        overflow: hidden;
        border: 2px solid rgba(0, 255, 135, 0.2);
    }
    
    .player-card::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background: linear-gradient(135deg, transparent, rgba(0, 255, 135, 0.1));
        opacity: 0;
        transition: opacity 0.3s ease;
    }
    
    .player-card:hover {
        transform: translateY(-8px) scale(1.02);
        box-shadow: 0 15px 40px rgba(0, 255, 135, 0.4);
        background: rgba(0, 255, 135, 0.05);
        border-color: var(--fpl-cyan);
    }
    
    .player-card:hover::before {
        opacity: 1;
    }

    .player-photo-container {
        width: 100%;
        height: 200px;
        background: linear-gradient(135deg, rgba(55, 0, 60, 0.9), rgba(12, 12, 30, 0.9));
        display: flex;
        align-items: center;
        justify-content: center;
        overflow: hidden;
        position: relative;
    }

    .player-photo {
        width: 100%;
        height: 100%;
        object-fit: contain;
        transition: transform 0.3s ease;
        padding: 1rem;
    }

    .player-card:hover .player-photo {
        transform: scale(1.15);
    }

    .player-info-section {
        padding: 1.2rem;
        position: relative;
        z-index: 1;
    }
    
    .player-name {
        font-family: 'Bebas Neue', sans-serif;
        font-size: 1.4rem;
        color: white;
        margin-bottom: 0.5rem;
        transition: color 0.3s ease;
    }
    
    .player-card:hover .player-name {
        color: var(--fpl-cyan);
        text-shadow: 0 0 10px rgba(0, 255, 135, 0.5);
    }

    .player-card-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
        gap: 1.5rem;
        margin-top: 1rem;
    }

    .player-card[data-number]::after {
        content: attr(data-number);
        position: absolute;
        top: 10px;
        right: 10px;
        font-size: 3rem;
        font-family: 'Bebas Neue', sans-serif;
        font-weight: 900;
        color: rgba(255, 255, 255, 0.2);
        background: rgba(0, 0, 0, 0.5);
        padding: 0.2rem 0.8rem;
        border-radius: 50%;
        line-height: 1;
        pointer-events: none;
        z-index: 10;
    }

    .player-header {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        margin-bottom: 1rem;
    }

    .player-meta {
        font-family: 'Rajdhani', sans-serif;
        font-size: 0.85rem;
        text-transform: uppercase;
        letter-spacing: 0.1em;
        color: var(--fpl-cyan);
        font-weight: 600;
    }

    .badge {
        display: inline-block;
        padding: 0.25rem 0.7rem;
        border-radius: 20px;
        font-size: 0.75rem;
        font-family: 'Bebas Neue', sans-serif;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
    }

    .badge-pos {
        background: linear-gradient(135deg, var(--fpl-pink), #ff0066);
        color: white;
        border: 1px solid rgba(255, 255, 255, 0.2);
    }

    .badge-team {
        background: linear-gradient(135deg, var(--fpl-cyan), #00cc70);
        color: var(--fpl-dark);
        border: 1px solid rgba(0, 0, 0, 0.1);
        font-weight: 900;
    }

    .stat-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin: 0.4rem 0;
        padding: 0.3rem 0;
        font-family: 'Rajdhani', sans-serif;
        font-size: 0.95rem;
        font-weight: 600;
        color: rgba(255,255,255,0.9);
        border-bottom: 1px solid rgba(255, 255, 255, 0.05);
    }

    .stat-label {
        opacity: 0.7;
        text-transform: uppercase;
        font-size: 0.8rem;
        letter-spacing: 0.5px;
    }

    .stat-label::before {
        content: '▸ ';
        color: var(--fpl-cyan);
    }

    .stat-value {
        font-family: 'Bebas Neue', sans-serif;
        font-size: 1.2rem;
        color: var(--fpl-cyan);
        text-shadow: 0 0 10px rgba(0, 255, 135, 0.3);
    }

    .stat-badge {
        display: inline-block;
        background: rgba(0, 255, 135, 0.1);
        padding: 0.3rem 0.8rem;
        border-radius: 20px;
        margin: 0.2rem;
        font-size: 0.85rem;
        border: 1px solid rgba(0, 255, 135, 0.3);
    }

    .score-bar-container {
        margin-top: 0.8rem;
        background: 
            repeating-linear-gradient(
                90deg,
                rgba(14, 77, 46, 0.3) 0px,
                rgba(14, 77, 46, 0.3) 10px,
                rgba(10, 60, 38, 0.3) 10px,
                rgba(10, 60, 38, 0.3) 20px
            );
        border-radius: 50px;
        overflow: hidden;
        height: 8px;
        position: relative;
        border: 1px solid rgba(0, 255, 135, 0.2);
    }

    .score-bar-fill {
        height: 100%;
        background: linear-gradient(90deg, 
            var(--fpl-pink) 0%, 
            var(--fpl-cyan) 100%
        );
        box-shadow: 0 0 15px rgba(0, 255, 135, 0.6);
        transition: width 1s ease;
    }

    .score-text {
        margin-top: 0.4rem;
        font-family: 'Rajdhani', sans-serif;
        font-size: 0.8rem;
        color: var(--fpl-cyan);
        text-align: right;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }

    .comparison-card {
        background: linear-gradient(135deg, rgba(55, 0, 60, 0.6), rgba(12, 12, 30, 0.8));
        padding: 2rem;
        border-radius: 20px;
        border: 2px solid var(--fpl-cyan);
        box-shadow: 0 10px 30px rgba(0, 255, 135, 0.2);
        transition: all 0.3s ease;
    }

    .comparison-card:hover {
        box-shadow: 0 15px 50px rgba(0, 255, 135, 0.4);
        transform: translateY(-5px);
    }

    .result-card {
        background: 
            linear-gradient(135deg, 
                rgba(55, 0, 60, 0.75), 
                rgba(5, 8, 20, 0.95)
            );
        border-left: 5px solid var(--fpl-cyan);
        padding: 1.8rem 2rem;
        border-radius: 16px;
        margin: 1rem 0 2rem 0;
        backdrop-filter: blur(15px);
        border: 2px solid rgba(0, 255, 135, 0.2);
        box-shadow: 
            0 12px 35px rgba(0,0,0,0.7),
            inset 0 1px 0 rgba(255, 255, 255, 0.05);
        position: relative;
    }

    .result-card::before {
        content: '🏆';
        position: absolute;
        top: 15px;
        right: 20px;
        font-size: 3rem;
        opacity: 0.1;
    }

    h2, h3, h4 {
        font-family: 'Bebas Neue', sans-serif !important;
        color: var(--fpl-cyan) !important;
        letter-spacing: 1px !important;
        text-shadow: 0 2px 8px rgba(0, 255, 135, 0.3) !important;
    }

    .streamlit-expanderHeader {
        font-family: 'Rajdhani', sans-serif;
        font-weight: 700;
        background: rgba(12, 12, 30, 0.5) !important;
        border: 1px solid rgba(0, 255, 135, 0.15) !important;
        border-radius: 8px !important;
    }

    .stSlider > div > div > div {
        background: linear-gradient(90deg, var(--fpl-purple), var(--pitch-dark));
    }

    .stSlider > div > div > div > div {
        background: linear-gradient(135deg, var(--fpl-pink), var(--fpl-cyan));
        box-shadow: 0 0 15px rgba(255, 40, 130, 0.5);
    }

    .stInfo {
        background: rgba(0, 255, 135, 0.1) !important;
        border-left: 4px solid var(--fpl-cyan) !important;
        border-radius: 8px !important;
    }

    .stWarning {
        background: rgba(255, 193, 7, 0.1) !important;
        border-left: 4px solid #ffc107 !important;
        border-radius: 8px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ────────────────────────────────────────────────────────────
# Image Helper
# ────────────────────────────────────────────────────────────
def get_base64_image(image_path: str) -> str:
    """Convert image to base64 string for embedding in HTML"""
    with open(image_path, "rb") as img_file:
        return base64.b64encode(img_file.read()).decode()

# ────────────────────────────────────────────────────────────
# Hero section
# ────────────────────────────────────────────────────────────
def render_hero_section() -> None:
    logo_base64 = get_base64_image('c:/Users/LOQ/OneDrive/Desktop/M3_working (3)/M3_working/M3/Logo.png')
    st.markdown(
        f"""
        <div class='fpl-header'>
            <div class='main-title'>
                <img src='data:image/png;base64,{logo_base64}' 
                     style='width: 120px; height: 120px; vertical-align: middle; margin-right: 20px; 
                            background: rgba(255, 255, 255, 0.15); padding: 10px; border-radius: 15px;'>
                FPL INTELLIGENCE HUB
            </div>
            <div class='subtitle'>AI-Powered Fantasy Premier League Analytics | 2021–2023 Seasons</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ────────────────────────────────────────────────────────────
# Player comparison + charts
# ────────────────────────────────────────────────────────────
def render_comparison_card(player: Dict[str, Any], side: str) -> None:
    name = player.get("name", "Unknown")
    team = player.get("team", "N/A")
    position = player.get("position", "N/A")
    total_points = player.get("total_points", 0)
    goals = player.get("goals", 0)
    assists = player.get("assists", 0)
    
    # Debug output
    print(f"[DEBUG] Comparison Card for {name}:")
    print(f"  Full player data: {player}")
    print(f"  goals={goals}, assists={assists}, total_points={total_points}")
    
    photo_url = get_player_photo_url(name, team, position)

    border_color = "#00ff87" if side == "left" else "#e90052"

    st.markdown(
        f"""
        <div class="comparison-card" style="border-color: {border_color};">
            <div style="text-align: center; margin-bottom: 1.5rem;">
                <img src="{photo_url}" 
                     style="width: 120px; height: 120px; border-radius: 50%; object-fit: cover; 
                            border: 4px solid {border_color}; margin-bottom: 1rem; box-shadow: 0 5px 20px rgba(0,0,0,0.5);">
                <h2 style="margin: 0; color: {border_color};">{name}</h2>
                <p style="color: rgba(255,255,255,0.7); margin-top: 0.5rem;">
                    {team} | {position}
                </p>
            </div>
            <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin-top: 1rem;">
                <div style="text-align: center; background: rgba(0,0,0,0.3); padding: 1rem; border-radius: 10px;">
                    <div style="font-size: 2rem; color: {border_color}; font-weight: bold;">{total_points}</div>
                    <div style="color: rgba(255,255,255,0.6); font-size: 0.85rem;">Points</div>
                </div>
                <div style="text-align: center; background: rgba(0,0,0,0.3); padding: 1rem; border-radius: 10px;">
                    <div style="font-size: 2rem; color: {border_color}; font-weight: bold;">{goals}</div>
                    <div style="color: rgba(255,255,255,0.6); font-size: 0.85rem;">Goals</div>
                </div>
                <div style="text-align: center; background: rgba(0,0,0,0.3); padding: 1rem; border-radius: 10px;">
                    <div style="font-size: 2rem; color: {border_color}; font-weight: bold;">{assists}</div>
                    <div style="color: rgba(255,255,255,0.6); font-size: 0.85rem;">Assists</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_radar_comparison(player1: Dict[str, Any], player2: Dict[str, Any]) -> None:
    categories = ["Points", "Goals", "Assists"]

    p1_values = [
        player1.get("total_points", 0) / 10,
        player1.get("goals", 0) * 5,
        player1.get("assists", 0) * 5,
    ]
    p2_values = [
        player2.get("total_points", 0) / 10,
        player2.get("goals", 0) * 5,
        player2.get("assists", 0) * 5,
    ]

    fig = go.Figure()
    fig.add_trace(
        go.Scatterpolar(
            r=p1_values,
            theta=categories,
            fill="toself",
            name=player1.get("name", "Player 1"),
            line=dict(color="#00ff87", width=2),
        )
    )
    fig.add_trace(
        go.Scatterpolar(
            r=p2_values,
            theta=categories,
            fill="toself",
            name=player2.get("name", "Player 2"),
            line=dict(color="#e90052", width=2),
        )
    )

    fig.update_layout(
        polar=dict(
            radialaxis=dict(
                visible=True,
                range=[0, max(max(p1_values), max(p2_values)) * 1.2],
            ),
            bgcolor="rgba(0,0,0,0.3)",
        ),
        showlegend=True,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="white"),
        height=400,
    )
    st.plotly_chart(fig, use_container_width=True)


def render_bar_comparison(player1: Dict[str, Any], player2: Dict[str, Any]) -> None:
    stats = {
        "Total Points": [player1.get("total_points", 0), player2.get("total_points", 0)],
        "Goals": [player1.get("goals", 0), player2.get("goals", 0)],
        "Assists": [player1.get("assists", 0), player2.get("assists", 0)],
    }

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name=player1.get("name", "Player 1"),
            x=list(stats.keys()),
            y=[stats[k][0] for k in stats.keys()],
            marker_color="#00ff87",
            text=[stats[k][0] for k in stats.keys()],
            textposition="auto",
        )
    )
    fig.add_trace(
        go.Bar(
            name=player2.get("name", "Player 2"),
            x=list(stats.keys()),
            y=[stats[k][1] for k in stats.keys()],
            marker_color="#e90052",
            text=[stats[k][1] for k in stats.keys()],
            textposition="auto",
        )
    )

    fig.update_layout(
        barmode="group",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="white"),
        height=400,
        xaxis=dict(gridcolor="rgba(255,255,255,0.1)"),
        yaxis=dict(gridcolor="rgba(255,255,255,0.1)"),
    )
    st.plotly_chart(fig, use_container_width=True)


def render_player_comparison(players: List[Dict[str, Any]]) -> None:
    if len(players) < 2:
        st.info("💡 Select at least 2 players to compare.")
        return

    st.markdown("### 📊 Player Comparison")

    player_names = [p.get("name", "Unknown") for p in players[:10]]

    col1, col2 = st.columns(2)
    with col1:
        player1_name = st.selectbox("👤 Player 1", player_names, key="cmp_p1")
    with col2:
        player2_name = st.selectbox(
            "👤 Player 2",
            player_names,
            index=1 if len(player_names) > 1 else 0,
            key="cmp_p2",
        )

    player1 = next((p for p in players if p.get("name") == player1_name), None)
    player2 = next((p for p in players if p.get("name") == player2_name), None)
    if not player1 or not player2:
        return

    col1, col2 = st.columns(2)
    with col1:
        render_comparison_card(player1, "left")
    with col2:
        render_comparison_card(player2, "right")

    st.markdown("#### 📈 Performance Radar")
    render_radar_comparison(player1, player2)

    st.markdown("#### 📊 Stats Breakdown")
    render_bar_comparison(player1, player2)


# ────────────────────────────────────────────────────────────
# Squad charts + squad builder
# ────────────────────────────────────────────────────────────
def render_squad_charts(results: List[Dict[str, Any]]) -> None:
    all_players: List[Dict[str, Any]] = []
    for pos_data in results:
        all_players.extend(pos_data.get("top_players", []))
    if not all_players:
        return

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("#### 📊 Position Distribution")
        position_counts: Dict[str, int] = {}
        for pos_data in results:
            pos = pos_data.get("position", "Unknown")
            count = len(pos_data.get("top_players", []))
            position_counts[pos] = count

        fig = go.Figure(
            data=[
                go.Pie(
                    labels=list(position_counts.keys()),
                    values=list(position_counts.values()),
                    hole=0.4,
                    marker=dict(
                        colors=["#FFC107", "#2196F3", "#4CAF50", "#F44336"]
                    ),
                    textfont=dict(size=16, color="white"),
                )
            ]
        )
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="white"),
            height=300,
            showlegend=True,
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.markdown("#### 💰 Budget Allocation")
        position_costs: Dict[str, float] = {}
        for pos_data in results:
            pos = pos_data.get("position", "Unknown")
            cost = sum(
                p.get("price", 0) for p in pos_data.get("top_players", [])
            )
            position_costs[pos] = cost

        fig = go.Figure(
            data=[
                go.Bar(
                    x=list(position_costs.keys()),
                    y=list(position_costs.values()),
                    marker=dict(
                        color=list(position_costs.values()),
                        colorscale="Viridis",
                        showscale=False,
                    ),
                    text=[f"£{v:.1f}m" for v in position_costs.values()],
                    textposition="auto",
                )
            ]
        )
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="white"),
            height=300,
            xaxis=dict(gridcolor="rgba(255,255,255,0.1)"),
            yaxis=dict(
                gridcolor="rgba(255,255,255,0.1)", title="Cost (£m)"
            ),
        )
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("#### ⭐ Top 5 Point Scorers in Squad")
    sorted_players = sorted(
        all_players, key=lambda x: x.get("total_points", 0), reverse=True
    )[:5]

    fig = go.Figure(
        data=[
            go.Bar(
                y=[p.get("player", "Unknown") for p in sorted_players],
                x=[p.get("total_points", 0) for p in sorted_players],
                orientation="h",
                marker=dict(
                    color=[p.get("total_points", 0) for p in sorted_players],
                    colorscale="Plasma",
                    showscale=False,
                ),
                text=[p.get("total_points", 0) for p in sorted_players],
                textposition="auto",
            )
        ]
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="white"),
        height=300,
        xaxis=dict(
            gridcolor="rgba(255,255,255,0.1)", title="Total Points"
        ),
        yaxis=dict(gridcolor="rgba(255,255,255,0.1)"),
    )
    st.plotly_chart(fig, use_container_width=True)


def render_player_cards(players: List[Dict[str, Any]]) -> None:
    if not players:
        st.info("No players found for this query.")
        return

    st.markdown("#### 🎯 Top Recommended Players")
    st.markdown("<div class='player-card-grid'>", unsafe_allow_html=True)

    for idx, p in enumerate(players, 1):
        name = p.get("name", "Unknown")
        team = p.get("team", "Unknown")
        pos = p.get("position", "?")
        goals = p.get("goals", 0)
        assists = p.get("assists", 0)
        pts = p.get("total_points", 0)
        score = p.get("score") or 0.0
        score_pct = max(0.0, min(float(score) * 100.0, 100.0))
        
        # Debug: print player data to console
        print(f"[DEBUG] Rendering card for {name}: goals={goals}, assists={assists}, pts={pts}")
        
        photo_url = get_player_photo_url(name, team, pos)

        card_html = f"""
        <div class="player-card" data-number="{idx}">
            <div class="player-photo-container">
                <img src="{photo_url}" 
                     class="player-photo"
                     alt="{name}"
                     loading="lazy">
            </div>
            <div class="player-info-section">
                <div class="player-header">
                    <div>
                        <div class="player-name">{name}</div>
                        <div class="player-meta">{team}</div>
                    </div>
                    <div style="text-align: right;">
                        <div><span class="badge badge-pos">{pos}</span></div>
                        <div style="margin-top: 0.3rem;"><span class="badge badge-team">{team}</span></div>
                    </div>
                </div>
                <div class="stat-row"><span class="stat-label">Goals</span><span class="stat-value">{goals}</span></div>
                <div class="stat-row"><span class="stat-label">Assists</span><span class="stat-value">{assists}</span></div>
                <div class="stat-row"><span class="stat-label">Total Points</span><span class="stat-value">{pts}</span></div>
                <div class="score-bar-container"><div class="score-bar-fill" style="width:{score_pct:.1f}%"></div></div>
                <div class="score-text">⚡ Match Score: {score:.3f}</div>
            </div>
        </div>
        """
        st.markdown(card_html, unsafe_allow_html=True)

    st.markdown("</div>", unsafe_allow_html=True)


def render_captain_picks(results: List[Dict[str, Any]]) -> None:
    if not results:
        st.info("No captain recommendations found.")
        return

    st.markdown("#### 👑 Captain Recommendations")

    for idx, player in enumerate(results[:5], 1):
        name = player.get("player", "Unknown")
        pos = player.get("position", "?")
        pts = player.get("total_points", 0)
        goals = player.get("goals", 0)
        assists = player.get("assists", 0)

        icon = "👑" if idx == 1 else "⭐" if idx == 2 else "🎯"

        st.markdown(
            f"""
            <div class="result-card" style="margin-bottom: 1rem;">
                <h4 style="color: var(--fpl-cyan); margin: 0;">
                    {icon} #{idx} - {name}
                </h4>
                <p style="margin: 0.5rem 0; color: rgba(255,255,255,0.8);">
                    <strong>Position:</strong> {pos} | 
                    <strong>Points:</strong> {pts} | 
                    <strong>Goals:</strong> {goals} | 
                    <strong>Assists:</strong> {assists}
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_squad_builder(results: List[Dict[str, Any]]) -> None:
    if not results:
        st.info("No squad data found.")
        return

    st.markdown("### 🏆 Optimized 15-Player Squad (100M Budget)")

    render_squad_charts(results)

    st.markdown("---")
    st.markdown("### 👥 Squad Members")

    total_cost = 0.0
    total_points = 0.0
    squad_by_position: Dict[str, List[Dict[str, Any]]] = {}

    for position_data in results:
        position = position_data.get("position", "?")
        players = position_data.get("top_players", [])
        if players:
            squad_by_position[position] = players

    position_order = ["GK", "DEF", "MID", "FWD"]
    position_colors = {
        "GK": "#FFC107",
        "DEF": "#2196F3",
        "MID": "#4CAF50",
        "FWD": "#F44336",
    }
    position_icons = {
        "GK": "🧤",
        "DEF": "🛡️",
        "MID": "⚡",
        "FWD": "⚽",
    }

    for position in position_order:
        if position not in squad_by_position:
            continue

        players = squad_by_position[position]
        color = position_colors.get(position, "#00ff87")
        icon = position_icons.get(position, "⚽")

        st.markdown(
            f"""
            <div style="background: linear-gradient(135deg, rgba(55, 0, 60, 0.5), rgba(12, 12, 30, 0.8)); 
                 border-left: 5px solid {color}; padding: 1rem; border-radius: 12px; margin: 1rem 0;">
                <h4 style="color: {color}; margin: 0 0 0.5rem 0; font-family: 'Bebas Neue', sans-serif;">
                    {icon} {position} ({len(players)} Players)
                </h4>
            </div>
            """,
            unsafe_allow_html=True,
        )

        cols = st.columns(min(len(players), 3))
        for idx, player in enumerate(players):
            name = player.get("player", "Unknown")
            pts = float(player.get("total_points", 0))
            price = float(player.get("price", 0))
            value_ratio = float(player.get("value_ratio", 0) or 0)
            goals = player.get("goals", 0)
            assists = player.get("assists", 0)

            total_cost += price
            total_points += pts

            if value_ratio > 0:
                actual_value = value_ratio
            else:
                actual_value = pts / price if price > 0 else 0

            photo_url = get_player_photo_url(name, None, position)

            with cols[idx % 3]:
                st.markdown(
                    f"""
                    <div class="player-card" style="border: 2px solid {color};">
                        <div style="width: 100%; height: 120px; background: linear-gradient(135deg, rgba(55, 0, 60, 0.5), rgba(12, 12, 30, 0.8)); 
                             display: flex; align-items: center; justify-content: center; overflow: hidden; border-radius: 10px 10px 0 0;">
                            <img src="{photo_url}" 
                                 style="width: 100%; height: 100%; object-fit: contain; padding: 0.5rem;">
                        </div>
                        <div style="padding: 1rem;">
                            <div class="player-name">{name}</div>
                            <div style="color: rgba(255,255,255,0.7); font-size: 0.9rem; margin: 0.3rem 0;">
                                💰 <strong>£{price:.1f}m</strong>
                            </div>
                            <div style="color: rgba(255,255,255,0.7); font-size: 0.9rem; margin: 0.3rem 0;">
                                📊 <strong>{int(pts)} pts</strong> | G: {goals} | A: {assists}
                            </div>
                            <div style="margin-top: 0.8rem;">
                                <span class="stat-badge" style="color: {color};">
                                    ⚡ {actual_value:.2f} pts/£
                                </span>
                            </div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    budget_remaining = 100 - total_cost
    budget_color = "#4CAF50" if budget_remaining >= 0 else "#F44336"

    st.markdown("---")
    st.markdown(
        f"""
        <div style="background: linear-gradient(135deg, rgba(55, 0, 60, 0.9), rgba(12, 12, 30, 0.95)); 
             padding: 2rem; border-radius: 16px; border: 2px solid var(--fpl-cyan);
             box-shadow: 0 10px 30px rgba(0, 255, 135, 0.2);">
            <h3 style="color: var(--fpl-cyan); margin-top: 0; font-family: 'Bebas Neue', sans-serif;">
                📊 Squad Summary
            </h3>
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; margin-top: 1rem;">
                <div style="text-align: center; padding: 1rem; background: rgba(0,0,0,0.3); border-radius: 8px;">
                    <div style="font-size: 0.9rem; color: rgba(255,255,255,0.6); margin-bottom: 0.5rem;">Total Cost</div>
                    <div style="font-size: 2rem; color: var(--fpl-pink); font-family: 'Bebas Neue', sans-serif;">
                        £{total_cost:.1f}m
                    </div>
                </div>
                <div style="text-align: center; padding: 1rem; background: rgba(0,0,0,0.3); border-radius: 8px;">
                    <div style="font-size: 0.9rem; color: rgba(255,255,255,0.6); margin-bottom: 0.5rem;">Budget Remaining</div>
                    <div style="font-size: 2rem; color: {budget_color}; font-family: 'Bebas Neue', sans-serif;">
                        £{budget_remaining:.1f}m
                    </div>
                </div>
                <div style="text-align: center; padding: 1rem; background: rgba(0,0,0,0.3); border-radius: 8px;">
                    <div style="font-size: 0.9rem; color: rgba(255,255,255,0.6); margin-bottom: 0.5rem;">Total Points</div>
                    <div style="font-size: 2rem; color: var(--fpl-cyan); font-family: 'Bebas Neue', sans-serif;">
                        {int(total_points)}
                    </div>
                </div>
                <div style="text-align: center; padding: 1rem; background: rgba(0,0,0,0.3); border-radius: 8px;">
                    <div style="font-size: 0.9rem; color: rgba(255,255,255,0.6); margin-bottom: 0.5rem;">Squad Size</div>
                    <div style="font-size: 2rem; color: white; font-family: 'Bebas Neue', sans-serif;">
                        {sum(len(squad_by_position.get(pos, [])) for pos in position_order)} / 15
                    </div>
                </div>
            </div>
            <div style="margin-top: 1.5rem; padding: 1rem; background: rgba(0, 255, 135, 0.1); 
                 border-radius: 8px; border-left: 4px solid var(--fpl-cyan);">
                <strong>💡 Formation:</strong> 
                {len(squad_by_position.get('GK', []))} GK - 
                {len(squad_by_position.get('DEF', []))} DEF - 
                {len(squad_by_position.get('MID', []))} MID - 
                {len(squad_by_position.get('FWD', []))} FWD
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ────────────────────────────────────────────────────────────
# Model Comparison Tab
# ────────────────────────────────────────────────────────────
def render_model_comparison_tab():
    """Tab for running model evaluation"""
    
    st.markdown("## 🔬 Model Comparison Evaluation")
    
    # Tabs for LLM and Embedding comparison
    comp_tabs = st.tabs(["🤖 LLM Models", "🔍 Embedding Models"])
    
    # Tab 1: LLM Model Comparison
    with comp_tabs[0]:
        st.info("""
        This feature tests all 3 LLM models on the same set of queries
        to compare their performance on response time, accuracy, and quality.
        """)
    
    if st.button("🚀 Run Full Evaluation", type="primary"):
        with st.spinner("Running evaluation... This may take 5-10 minutes"):
            
            evaluator = ModelEvaluator()
            client = Neo4jClient()
            
            # Progress bar
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            # Run evaluation
            results = evaluator.evaluate_all_models(client)
            progress_bar.progress(80)
            
            # Calculate metrics
            metrics = evaluator.calculate_metrics(results)
            progress_bar.progress(90)
            
            # Save report
            json_file, md_file = evaluator.save_results(results, metrics)
            progress_bar.progress(100)
            
            st.success(f"✅ Evaluation complete! Report saved to: {md_file}")
            
            # Display summary
            st.markdown("### 📊 Summary Results")
            
            # Create comparison dataframe
            import pandas as pd
            
            comparison_data = []
            for model, model_metrics in metrics.items():
                model_name = model.split("/")[-1]
                comparison_data.append({
                    "Model": model_name,
                    "Success Rate": f"{model_metrics['success_rate']:.1f}%",
                    "Avg Response Time": f"{model_metrics['avg_response_time']:.2f}s",
                    "Avg Tokens": f"{model_metrics['avg_tokens']:.0f}",
                    "Min/Max Time": f"{model_metrics['min_response_time']:.2f}s / {model_metrics['max_response_time']:.2f}s"
                })
            
            df = pd.DataFrame(comparison_data)
            st.dataframe(df, use_container_width=True)
            
            # Bar chart comparison
            fig = go.Figure()
            
            model_names = [m.split("/")[-1] for m in metrics.keys()]
            response_times = [metrics[m]['avg_response_time'] for m in metrics.keys()]
            
            fig.add_trace(go.Bar(
                x=model_names,
                y=response_times,
                text=[f"{t:.2f}s" for t in response_times],
                textposition='auto',
                marker_color=['#00ff87', '#ff2882', '#667eea']
            ))
            
            fig.update_layout(
                title="Average Response Time Comparison",
                xaxis_title="Model",
                yaxis_title="Time (seconds)",
                height=400,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="white"),
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            client.close()
    
    # Tab 2: Embedding Model Comparison
    with comp_tabs[1]:
        st.info("""
        Compare the two embedding models (MiniLM-L6 vs MiniLM-L12) on semantic player search.
        This tests retrieval quality, speed, and accuracy for player-focused queries.
        """)
        
        test_query = st.text_input(
            "Enter a test query:",
            value="Who are the best strikers for FPL?",
            key="embedding_test_query"
        )
        
        top_k = st.slider("Number of results to retrieve:", 5, 20, 10, key="embedding_top_k")
        
        if st.button("🔍 Compare Embedding Models", type="primary", key="compare_embeddings"):
            import time
            from app.embedding_retrieval import semantic_player_search
            
            with st.spinner("Running embedding comparison..."):
                # Get season filter if active
                season_name_for_test = None
                if 'season_filter' in locals() and season_filter != "All Seasons":
                    season = int(season_filter.split("-")[0])
                    season_name_for_test = f"{season}-{(season + 1) % 100:02d}"
                
                results_comparison = {}
                
                # Test MiniLM-L6
                st.markdown("### Testing MiniLM-L6...")
                start_time = time.time()
                players_l6 = semantic_player_search(
                    test_query, 
                    top_k=top_k, 
                    model_key="MiniLM-L6",
                    season_name=season_name_for_test
                )
                l6_time = time.time() - start_time
                
                results_comparison["MiniLM-L6"] = {
                    "players": players_l6,
                    "time": l6_time,
                    "count": len(players_l6)
                }
                
                # Test MiniLM-L12
                st.markdown("### Testing MiniLM-L12...")
                start_time = time.time()
                players_l12 = semantic_player_search(
                    test_query, 
                    top_k=top_k, 
                    model_key="MiniLM-L12",
                    season_name=season_name_for_test
                )
                l12_time = time.time() - start_time
                
                results_comparison["MiniLM-L12"] = {
                    "players": players_l12,
                    "time": l12_time,
                    "count": len(players_l12)
                }
                
                # Display comparison metrics
                st.success("✅ Comparison complete!")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    st.metric("MiniLM-L6 Speed", f"{l6_time:.3f}s")
                    st.metric("Players Found", len(players_l6))
                
                with col2:
                    st.metric("MiniLM-L12 Speed", f"{l12_time:.3f}s", 
                             delta=f"{l12_time - l6_time:.3f}s")
                    st.metric("Players Found", len(players_l12))
                
                # Side-by-side comparison of top results
                st.markdown("### 🎯 Top Results Comparison")
                
                col_l6, col_l12 = st.columns(2)
                
                with col_l6:
                    st.markdown("#### MiniLM-L6 Results")
                    if players_l6:
                        for i, p in enumerate(players_l6[:5], 1):
                            score_display = f" (score: {p.score:.3f})" if hasattr(p, 'score') and p.score > 0 else ""
                            st.write(f"{i}. **{p.name}** ({p.position}, {p.team})")
                            st.caption(f"   Goals: {p.goals}, Assists: {p.assists}, Points: {p.total_points}{score_display}")
                    else:
                        st.warning("No results found")
                
                with col_l12:
                    st.markdown("#### MiniLM-L12 Results")
                    if players_l12:
                        for i, p in enumerate(players_l12[:5], 1):
                            score_display = f" (score: {p.score:.3f})" if hasattr(p, 'score') and p.score > 0 else ""
                            st.write(f"{i}. **{p.name}** ({p.position}, {p.team})")
                            st.caption(f"   Goals: {p.goals}, Assists: {p.assists}, Points: {p.total_points}{score_display}")
                    else:
                        st.warning("No results found")
                
                # Overlap analysis
                st.markdown("### 📊 Result Overlap Analysis")
                
                if players_l6 and players_l12:
                    names_l6 = {p.name for p in players_l6}
                    names_l12 = {p.name for p in players_l12}
                    
                    overlap = names_l6 & names_l12
                    only_l6 = names_l6 - names_l12
                    only_l12 = names_l12 - names_l6
                    
                    overlap_pct = (len(overlap) / max(len(names_l6), len(names_l12))) * 100
                    
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        st.metric("Common Players", len(overlap), 
                                 delta=f"{overlap_pct:.1f}% overlap")
                    
                    with col2:
                        st.metric("Only in L6", len(only_l6))
                    
                    with col3:
                        st.metric("Only in L12", len(only_l12))
                    
                    if only_l6:
                        with st.expander("Players only in MiniLM-L6"):
                            st.write(", ".join(sorted(only_l6)))
                    
                    if only_l12:
                        with st.expander("Players only in MiniLM-L12"):
                            st.write(", ".join(sorted(only_l12)))
                
                # Speed comparison chart
                st.markdown("### ⚡ Speed Comparison")
                
                fig_speed = go.Figure()
                
                fig_speed.add_trace(go.Bar(
                    x=["MiniLM-L6", "MiniLM-L12"],
                    y=[l6_time, l12_time],
                    text=[f"{l6_time:.3f}s", f"{l12_time:.3f}s"],
                    textposition='auto',
                    marker_color=['#00ff87', '#667eea']
                ))
                
                fig_speed.update_layout(
                    title="Retrieval Speed Comparison",
                    xaxis_title="Embedding Model",
                    yaxis_title="Time (seconds)",
                    height=400,
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="white"),
                    showlegend=False
                )
                
                st.plotly_chart(fig_speed, use_container_width=True)


# ─────────────────────────────────────────────────────────
# FPL QUIZ TAB
# ─────────────────────────────────────────────────────────

def render_fpl_quiz_tab(client: Neo4jClient):
    """Interactive FPL quiz with 10 questions about the 2021-22 and 2022-23 seasons"""
    
    st.markdown("## 🎯 FPL Knowledge Quiz")
    st.info("Test your knowledge about the 2021-22 and 2022-23 FPL seasons! Answer 10 questions and see your score.")
    
    # Initialize session state for quiz
    if "quiz_started" not in st.session_state:
        st.session_state.quiz_started = False
    if "quiz_answers" not in st.session_state:
        st.session_state.quiz_answers = {}
    if "quiz_submitted" not in st.session_state:
        st.session_state.quiz_submitted = False
    
    # Define quiz questions with correct answers
    quiz_questions = [
        {
            "question": "Who was the top scorer in the 2022-23 season?",
            "options": ["Harry Kane", "Erling Haaland", "Mohamed Salah", "Ivan Toney"],
            "correct": "Erling Haaland",
            "season": "2022-23"
        },
        {
            "question": "Which team had the most clean sheets in 2021-22?",
            "options": ["Man City", "Liverpool", "Chelsea", "Arsenal"],
            "correct": "Man City",
            "season": "2021-22"
        },
        {
            "question": "Who provided the most assists in 2022-23?",
            "options": ["Kevin De Bruyne", "Bruno Fernandes", "Bukayo Saka", "Kieran Trippier"],
            "correct": "Kevin De Bruyne",
            "season": "2022-23"
        },
        {
            "question": "How many goals did Erling Haaland score in his debut 2022-23 season?",
            "options": ["28", "30", "36", "42"],
            "correct": "36",
            "season": "2022-23"
        },
        {
            "question": "Who was the top FPL scorer (total points) in 2021-22?",
            "options": ["Mohamed Salah", "Son Heung-min", "Cristiano Ronaldo", "Harry Kane"],
            "correct": "Mohamed Salah",
            "season": "2021-22"
        },
        {
            "question": "Which goalkeeper kept the most clean sheets in 2022-23?",
            "options": ["Alisson", "Ederson", "Aaron Ramsdale", "David De Gea"],
            "correct": "Ederson",
            "season": "2022-23"
        },
        {
            "question": "Which defender scored the most goals in 2022-23?",
            "options": ["Trent Alexander-Arnold", "Reece James", "Kieran Trippier", "Ben White"],
            "correct": "Kieran Trippier",
            "season": "2022-23"
        },
        {
            "question": "Who won the Golden Boot in 2021-22?",
            "options": ["Salah & Son", "Salah", "Son", "Kane"],
            "correct": "Salah & Son",
            "season": "2021-22"
        },
        {
            "question": "Which midfielder had the highest total FPL points in 2022-23?",
            "options": ["Kevin De Bruyne", "Martin Ødegaard", "Bruno Fernandes", "Bukayo Saka"],
            "correct": "Bukayo Saka",
            "season": "2022-23"
        },
        {
            "question": "Which team won the Premier League in 2022-23?",
            "options": ["Man City", "Arsenal", "Liverpool", "Newcastle"],
            "correct": "Man City",
            "season": "2022-23"
        }
    ]
    
    if not st.session_state.quiz_started:
        if st.button("🚀 Start Quiz", type="primary", use_container_width=True):
            st.session_state.quiz_started = True
            st.session_state.quiz_answers = {}
            st.session_state.quiz_submitted = False
            st.rerun()
    else:
        if not st.session_state.quiz_submitted:
            # Display questions
            st.markdown("---")
            for i, q in enumerate(quiz_questions, 1):
                st.markdown(f"### Question {i}")
                st.markdown(f"**{q['question']}** _{q['season']}_")
                
                answer = st.radio(
                    f"Select your answer:",
                    options=q['options'],
                    key=f"q_{i}",
                    label_visibility="collapsed"
                )
                st.session_state.quiz_answers[i] = answer
                st.markdown("---")
            
            # Submit button
            col1, col2, col3 = st.columns([1, 1, 1])
            with col2:
                if st.button("📝 Submit Quiz", type="primary", use_container_width=True):
                    st.session_state.quiz_submitted = True
                    st.rerun()
        
        else:
            # Calculate score
            score = 0
            results = []
            
            for i, q in enumerate(quiz_questions, 1):
                user_answer = st.session_state.quiz_answers.get(i, "")
                is_correct = user_answer == q['correct']
                if is_correct:
                    score += 1
                
                results.append({
                    "question": q['question'],
                    "user_answer": user_answer,
                    "correct_answer": q['correct'],
                    "is_correct": is_correct,
                    "season": q['season']
                })
            
            # Display score
            st.balloons()
            
            # Score card
            score_percentage = (score / len(quiz_questions)) * 100
            
            col1, col2, col3 = st.columns([1, 2, 1])
            with col2:
                st.markdown(f"""
                <div style="text-align: center; padding: 30px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 15px;">
                    <h1 style="color: white; font-size: 60px; margin: 0;">🎉</h1>
                    <h2 style="color: white;">Your Score</h2>
                    <h1 style="color: #00ff87; font-size: 72px; margin: 10px 0;">{score}/10</h1>
                    <h3 style="color: white;">{score_percentage:.0f}%</h3>
                </div>
                """, unsafe_allow_html=True)
            
            st.markdown("---")
            
            # Performance message
            if score >= 9:
                st.success("🏆 Outstanding! You're an FPL expert!")
            elif score >= 7:
                st.success("⭐ Great job! You know your FPL stats!")
            elif score >= 5:
                st.info("👍 Good effort! Keep learning!")
            else:
                st.warning("📚 Keep practicing! Review the stats and try again!")
            
            st.markdown("---")
            st.markdown("### 📊 Detailed Results")
            
            # Show results
            for i, result in enumerate(results, 1):
                with st.expander(f"Question {i}: {result['question']}", expanded=False):
                    if result['is_correct']:
                        st.success(f"✅ Correct! Your answer: **{result['user_answer']}**")
                    else:
                        st.error(f"❌ Incorrect. Your answer: **{result['user_answer']}**")
                        st.info(f"Correct answer: **{result['correct_answer']}**")
                    st.caption(f"Season: {result['season']}")
            
            # Restart button
            st.markdown("---")
            col1, col2, col3 = st.columns([1, 1, 1])
            with col2:
                if st.button("🔄 Restart Quiz", type="primary", use_container_width=True):
                    st.session_state.quiz_started = False
                    st.session_state.quiz_answers = {}
                    st.session_state.quiz_submitted = False
                    st.rerun()


# ────────────────────────────────────────────────────────────
# MAIN APP LOGIC
# ────────────────────────────────────────────────────────────
render_hero_section()

# Add Premier League logo to sidebar with styling
logo_base64_sidebar = get_base64_image('c:/Users/LOQ/OneDrive/Desktop/M3_working (3)/M3_working/M3/Logo.png')
st.sidebar.markdown(
    f"""
    <div style='text-align: center; padding: 20px 10px;'>
        <img src='data:image/png;base64,{logo_base64_sidebar}' 
             style='width: 100%; 
                    background: rgba(255, 255, 255, 0.15); 
                    padding: 20px; 
                    border-radius: 15px;
                    box-sizing: border-box;'>
    </div>
    """,
    unsafe_allow_html=True
)
st.sidebar.markdown("---")

st.sidebar.markdown("## ⚙️ Settings")

retrieval_mode = st.sidebar.selectbox(
    "🔍 Retrieval Strategy",
    ["baseline", "embedding", "hybrid"],
    index=2,
    help="Choose how to search the knowledge graph",
)

llm_model = st.sidebar.selectbox(
    "🤖 LLM Model",
    [
        "meta-llama/Llama-3.2-1B-Instruct",
        "meta-llama/Llama-3.2-3B-Instruct",
        "HuggingFaceH4/zephyr-7b-beta",
    ],
    index=0,
    help="Select the AI model for generating answers",
)

embedding_model = st.sidebar.selectbox(
    "🔍 Embedding Model",
    ["MiniLM-L6", "MiniLM-L12"],
    index=0,
    help="Select embedding model for semantic search (L12 is more accurate but slower)",
)

season_filter = st.sidebar.selectbox(
    "📅 Season Filter",
    ["All Seasons", "2021-22", "2022-23"],
    index=0,
    help="Filter all data by specific season",
)

max_new_tokens = st.sidebar.slider(
    "📝 Max Response Tokens",
    min_value=64,
    max_value=512,
    value=256,
    step=32,
    help="Maximum length of generated response",
)

temperature = st.sidebar.slider(
    "🌡️ Temperature",
    min_value=0.0,
    max_value=1.0,
    value=0.25,
    step=0.05,
    help="Higher = more creative, Lower = more focused",
)

st.sidebar.markdown("---")
st.sidebar.markdown("### 📊 About")
st.sidebar.info(
    """
    **Graph-RAG System**

    🔹 Neo4j Knowledge Graph  
    🔹 Semantic Embeddings  
    🔹 Hybrid Retrieval  
    🔹 LLM Answer Generation
    """
)

if not HF_TOKEN:
    st.sidebar.warning("⚠️ HF_TOKEN not set – LLM may fail")

st.sidebar.markdown("---")
st.sidebar.caption("🎯 Built for FPL Analytics | Milestone 3")

st.markdown("### 💬 Ask Your Question")

with st.expander("💡 Example Questions", expanded=False):
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(
            """
        **🎯 Player Recommendations:**
        - Best midfielders in 2022 by total points  
        - Top goalkeepers with most saves in 2021-22  
        - Strong Arsenal midfielder who scores and assists  

        **⚡ Captain Picks:**
        - Best captain for gameweek 10 in 2022-23
        - Who to captain for gameweek 15?
        """
        )
    with col2:
        st.markdown(
            """
        **📊 Player Stats:**
        - How many goals did Haaland score in 2022/23?  
        - Chelsea attacking fullback with most assists  

        **🏆 Squad Builder:**
        - Build me the best squad with 100m budget for 2022-23
        """
        )

query = st.text_input(
    "Enter your question:",
    value="",
    placeholder="Example: Build me the best squad with 100m budget for 2022-23",
    label_visibility="collapsed",
)

# 🔹 Keep track of whether user has run the main answer once
if "run_answer" not in st.session_state:
    st.session_state.run_answer = False

col_run, _ = st.columns([1, 5])
run_clicked = col_run.button(
    "🚀 Generate Answer", type="primary", use_container_width=True
)

# If user clicked it in this run, flip the flag on
if run_clicked:
    st.session_state.run_answer = True


if st.session_state.run_answer and query.strip():
    client = Neo4jClient()
    with st.spinner("🔍 Searching knowledge graph..."):
        # Convert season filter to format expected by queries
        season_override = None
        if season_filter != "All Seasons":
            season_override = int(season_filter.split("-")[0])
        
        retrieval_result: Dict[str, Any] = run_retrieval(
            query, retrieval_mode, client, embedding_model=embedding_model, season_override=season_override
        )

    if retrieval_mode == "baseline":
        baseline_ctx = retrieval_result
        embed_ctx = None
        embedding_players: List[Dict[str, Any]] = []
    elif retrieval_mode == "embedding":
        baseline_ctx = None
        embed_ctx = retrieval_result
        embedding_players = retrieval_result.get("players", [])
    else:  # hybrid
        baseline_ctx = retrieval_result.get("baseline")
        embed_ctx = retrieval_result.get("embedding")
        embedding_players = (embed_ctx or {}).get("players", [])

    st.markdown("---")
    
    # Show active season filter
    if season_filter != "All Seasons":
        st.info(f"📅 Showing data for season **{season_filter}** only")
    
    st.markdown("## 🧠 AI-Generated Insight")

    tabs = st.tabs(
    ["✨ Answer", "🎯 Player Recommendations", "🏆 Squad Builder", "📊 Raw Retrieval", "🔬 Model Comparison", "🎯 FPL Trivia"]
    )

    # Tab 1: Answer
    with tabs[0]:
        try:
            if not HF_TOKEN:
                st.warning("⚠️ HF_TOKEN is not set – cannot call LLM.")
            else:
                with st.spinner("🤖 AI is thinking..."):
                    answer_text = generate_answer(
                        question=query,
                        baseline=baseline_ctx,
                        embedding=embed_ctx,
                        model_name=llm_model,
                        max_new_tokens=max_new_tokens,
                        temperature=temperature,
                    )
                st.markdown(
                    f"""
                    <div class='result-card'>
                        <h3 style='margin-top: 0;'>✨ Answer</h3>
                        {answer_text}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        except Exception as e:
            st.error(f"❌ LLM call failed: {e}")

    # Tab 2: Player Recommendations
    with tabs[1]:
        from app.intents import classify_intent

        intent = classify_intent(query)
        
        # Normalize baseline results to match expected format
        def normalize_player_data(players: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            """Normalize baseline results to match embedding format"""
            
            # Get team information for players from the embedding index
            player_teams = {}
            if embedding_players:
                for ep in embedding_players:
                    player_teams[ep.get("name", "").lower()] = ep.get("team", "Unknown")
            
            # If no embedding data, query the database for team info
            if not player_teams and players:
                player_names = [p.get("player") for p in players if p.get("player")]
                if player_names:
                    team_query = """
                    MATCH (p:Player)-[:PLAYED_IN]->(f:Fixture)
                           -[:HAS_HOME_TEAM|:HAS_AWAY_TEAM]->(t:Team)
                    WHERE p.player_name IN $player_names
                    WITH p, t.name AS team_name, count(*) AS appearances
                    ORDER BY appearances DESC
                    WITH p.player_name AS player, collect(team_name)[0] AS main_team
                    RETURN player, main_team
                    """
                    try:
                        team_results = client.run_query(team_query, {"player_names": player_names})
                        for tr in team_results:
                            player_teams[tr["player"].lower()] = tr["main_team"]
                    except Exception as e:
                        print(f"[WARNING] Could not fetch team data: {e}")
            
            normalized = []
            for p in players:
                # Always normalize to ensure consistent field names
                if "player" in p:
                    # Baseline format (player/position/etc)
                    player_name = p.get("player", "Unknown")
                    team = p.get("team") or player_teams.get(player_name.lower(), "Unknown")
                elif "name" in p:
                    # Already has name field
                    player_name = p.get("name", "Unknown")
                    team = p.get("team", "Unknown")
                else:
                    # Skip malformed entries
                    continue
                    
                normalized.append({
                    "name": player_name,
                    "team": team,
                    "position": p.get("position", "?"),
                    "goals": int(p.get("goals", p.get("goals_scored", 0)) or 0),
                    "assists": int(p.get("assists", 0) or 0),
                    "total_points": int(p.get("total_points", 0) or 0),
                    "saves": int(p.get("saves", 0) or 0),
                    "clean_sheets": int(p.get("clean_sheets", 0) or 0),
                    "minutes": int(p.get("minutes", 0) or 0),
                    "score": float(p.get("score", 1.0) or 1.0)
                })
            return normalized
        
        # Use baseline results for player recommendations
        players_to_display = None
        
        if intent.value == "captain_query" and baseline_ctx:
            render_captain_picks(baseline_ctx.get("results", []))
        elif baseline_ctx and baseline_ctx.get("results"):
            # Use baseline (Cypher) results for player recommendations
            raw_players = baseline_ctx.get("results", [])
            players_to_display = normalize_player_data(raw_players)
            if players_to_display:
                render_player_comparison(players_to_display)
                st.markdown("---")
                st.markdown("### 📋 All Results")
                render_player_cards(players_to_display)
                with st.expander("🔍 See raw player JSON"):
                    st.json(players_to_display)
        elif retrieval_mode in ("embedding", "hybrid") and embedding_players:
            # Fallback to embedding results if no baseline
            render_player_comparison(embedding_players)
            st.markdown("---")
            st.markdown("### 📋 All Results")
            render_player_cards(embedding_players)
            with st.expander("🔍 See raw player JSON"):
                st.json(embedding_players)
        else:
            st.info(
                "ℹ️ No player recommendations found. Try player-focused queries!"
            )

    # Tab 3: Squad Builder
    with tabs[2]:
        from app.intents import classify_intent

        intent = classify_intent(query)
        if intent.value == "squad_builder":
            results = None
            if retrieval_mode == "hybrid" and isinstance(
                retrieval_result, dict
            ):
                baseline_data = retrieval_result.get("baseline")
                if baseline_data and "results" in baseline_data:
                    results = baseline_data["results"]
            elif retrieval_mode == "baseline":
                if baseline_ctx and "results" in baseline_ctx:
                    results = baseline_ctx["results"]

            if results and isinstance(results, list):
                first_item = results[0]
                if isinstance(first_item, dict) and "position" in first_item and "top_players" in first_item:
                    render_squad_builder(results)
                else:
                    st.error("❌ Unexpected data structure for squad builder.")
                    st.json(results[:3])
            else:
                st.warning(
                    "⚠️ No squad data found. Try: 'Build me the best squad with 100m budget for 2022-23'."
                )
        else:
            st.info("💡 Ask a squad-building question to use this tab.")

    # Tab 4: Raw Retrieval
    with tabs[3]:
        st.markdown("### 📊 Retrieval Debug View")
        
        if retrieval_mode in ("baseline", "hybrid") and baseline_ctx:
            with st.expander("🔍 Cypher Query", expanded=False):
                st.code(baseline_ctx["cypher"], language="cypher")
            with st.expander("📄 Baseline Results", expanded=True):
                st.json(baseline_ctx["results"])

        if retrieval_mode in ("embedding", "hybrid") and embed_ctx:
            with st.expander("🎯 Embedding Results (JSON)", expanded=False):
                st.json(embed_ctx)

    # Tab 5: Model Comparison
    with tabs[4]:
        render_model_comparison_tab()
    
    # Tab 6: FPL Quiz
    with tabs[5]:
        render_fpl_quiz_tab(client)

    client.close()

elif run_clicked and not query.strip():
    st.warning("⚠️ Please enter a question first!")
else:
    st.info(
        "👆 Enter your FPL question above and click **Generate Answer** to get AI-powered insights!"
    )



# milestone3/app/config.py

import os
from pathlib import Path
from dotenv import load_dotenv

# --- ALWAYS load .env from M3 root ---
# detect repo root no matter where Python is called from
FILE_DIR = Path(__file__).resolve().parent       # milestone3/app
PROJECT_ROOT = FILE_DIR.parent.parent            # M3/
ENV_PATH = PROJECT_ROOT / ".env"

print("[config] PROJECT_ROOT =", PROJECT_ROOT)
print("[config] ENV_PATH =", ENV_PATH, "exists:", ENV_PATH.exists())

# force load
if ENV_PATH.exists():
    load_dotenv(ENV_PATH)
else:
    print("[config] WARNING: .env not found.")

# read variables
NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USER = os.getenv("NEO4J_USER")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
HF_TOKEN = os.getenv("HF_TOKEN")

print("NEO4J_URI:", repr(NEO4J_URI))
print("HF_TOKEN set:", bool(HF_TOKEN))

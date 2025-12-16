# milestone3/debug_env.py

import os
from pathlib import Path
from dotenv import load_dotenv   # ← FIXED IMPORT

# Resolve paths
ROOT_DIR = Path(__file__).resolve().parents[1]   # milestone3/
ENV_PATH = ROOT_DIR.parent / ".env"              # project_root/.env

print("ROOT_DIR =", ROOT_DIR)
print("ENV_PATH =", ENV_PATH, "exists:", ENV_PATH.exists())

# Load .env
load_dotenv(ENV_PATH)

# Debug prints
print("Loaded NEO4J_URI:", os.getenv("NEO4J_URI"))
print("Loaded NEO4J_USER:", os.getenv("NEO4J_USER"))
print("Loaded NEO4J_PASSWORD set:", bool(os.getenv("NEO4J_PASSWORD")))

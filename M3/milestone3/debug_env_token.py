import os
from dotenv import load_dotenv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"

print("ROOT:", ROOT)
print("ENV EXISTS:", ENV.exists())
print("ENV PATH:", ENV)

load_dotenv(ENV)

print("Raw HF_TOKEN:", os.getenv("HF_TOKEN"))
print("HF_TOKEN set:", bool(os.getenv("HF_TOKEN")))

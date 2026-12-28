import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
POSTGRES_URL = os.getenv("POSTGRES_URL", "postgresql://repair:repair@127.0.0.1:55432/repair")
MONGO_URL = os.getenv("MONGO_URL", "mongodb://127.0.0.1:57017")
MONGO_DB = os.getenv("MONGO_DB", "repair")
LLM_MODEL = os.getenv("LLM_MODEL", "").strip()

IST = timezone(timedelta(hours=5, minutes=30))


def tomorrow() -> date:
    return datetime.now(IST).date() + timedelta(days=1)

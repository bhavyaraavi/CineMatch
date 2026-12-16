import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"

DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = Path(os.getenv("CINEMATCH_DB_PATH", str(DATA_DIR / "cinematch.db")))
RATINGS_CSV_PATH = DATA_DIR / "movielens_ratings.csv"

SECRET_KEY = os.getenv("CINEMATCH_SECRET_KEY", "cinematch-dev-secret-change-in-production-9f8a7b6c")
TOKEN_EXPIRE_HOURS = int(os.getenv("CINEMATCH_TOKEN_EXPIRE_HOURS", "72"))

TMDB_API_KEY = os.getenv("TMDB_API_KEY", "").strip()
TMDB_BASE_URL = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p"

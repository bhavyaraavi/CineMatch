"""Generate and load MovieLens-format collaborative filtering ratings dataset."""

import csv
import random
from pathlib import Path
from typing import Dict, List

from app.config import RATINGS_CSV_PATH
from app.data.movies_seed import MOVIES_SEED


# Archetype taste profiles so collaborative filtering discovers genuine taste clusters
TASTE_CLUSTERS: List[Dict] = [
    {
        "name": "SciFi_MindBender",
        "users": range(1001, 1007),
        "likes": {1: 5.0, 2: 5.0, 4: 4.5, 8: 4.5, 10: 5.0, 14: 4.5, 19: 4.5, 38: 4.5, 42: 4.0, 49: 4.5},
        "dislikes": {53: 2.0, 44: 2.5},
    },
    {
        "name": "Thriller_Noir",
        "users": range(1007, 1013),
        "likes": {3: 5.0, 5: 5.0, 9: 4.5, 17: 5.0, 18: 4.5, 29: 5.0, 30: 4.5, 31: 4.5, 32: 4.0, 40: 4.5, 46: 4.5, 55: 4.5},
        "dislikes": {53: 2.0, 34: 3.0},
    },
    {
        "name": "Romance_Indie",
        "users": range(1013, 1019),
        "likes": {7: 5.0, 20: 5.0, 25: 4.5, 26: 5.0, 27: 4.5, 35: 4.5, 43: 4.5, 44: 4.5, 51: 4.0, 54: 5.0, 60: 4.0},
        "dislikes": {24: 2.0, 22: 2.5},
    },
    {
        "name": "Action_Spectacle",
        "users": range(1019, 1025),
        "likes": {3: 5.0, 4: 5.0, 6: 4.5, 10: 4.5, 22: 5.0, 23: 5.0, 24: 4.5, 36: 4.5, 37: 5.0, 47: 5.0, 48: 5.0, 50: 4.5, 58: 4.5},
        "dislikes": {60: 2.0, 43: 2.5},
    },
    {
        "name": "Animation_FeelGood",
        "users": range(1025, 1031),
        "likes": {6: 5.0, 12: 4.5, 13: 5.0, 15: 4.5, 21: 4.5, 25: 5.0, 28: 5.0, 33: 5.0, 34: 5.0, 41: 5.0, 53: 4.5, 57: 5.0},
        "dislikes": {40: 2.0, 59: 1.5},
    },
]


def ensure_movielens_csv(csv_path: Path = RATINGS_CSV_PATH) -> Path:
    """Create movielens_ratings.csv if it does not exist yet."""
    if csv_path.exists():
        return csv_path

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(42)
    all_ids = [m["id"] for m in MOVIES_SEED]
    rows = []
    base_ts = 1700000000

    for cluster in TASTE_CLUSTERS:
        for uid in cluster["users"]:
            for mid, base_score in cluster["likes"].items():
                if rng.random() < 0.88:
                    jitter = rng.choice([-0.5, 0.0, 0.0, 0.5])
                    score = max(3.5, min(5.0, base_score + jitter))
                    rows.append((uid, mid, score, base_ts + rng.randint(0, 5000000)))
            for mid, base_score in cluster["dislikes"].items():
                if rng.random() < 0.75:
                    jitter = rng.choice([-0.5, 0.0, 0.5])
                    score = max(1.0, min(3.0, base_score + jitter))
                    rows.append((uid, mid, score, base_ts + rng.randint(0, 5000000)))
            # Add a few neutral/diverse watches
            extra = rng.sample(all_ids, k=6)
            for mid in extra:
                if mid not in cluster["likes"] and mid not in cluster["dislikes"]:
                    score = rng.choice([3.0, 3.5, 4.0, 4.5])
                    rows.append((uid, mid, score, base_ts + rng.randint(0, 5000000)))

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["userId", "movieId", "rating", "timestamp"])
        writer.writerows(rows)

    return csv_path

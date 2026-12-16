import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional

from app.auth import hash_password
from app.config import DB_PATH
from app.data.movielens_seed import ensure_movielens_csv
from app.data.movies_seed import MOVIES_SEED


def _dict_factory(cursor: sqlite3.Cursor, row: tuple) -> Dict[str, Any]:
    return {col[0]: row[idx] for idx, col in enumerate(cursor.description)}


@contextmanager
def get_db(db_path: Path = DB_PATH) -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = _dict_factory
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def deserialize_movie(row: Dict[str, Any]) -> Dict[str, Any]:
    """Convert JSON string columns in a movie row into Python lists/booleans."""
    movie = dict(row)
    for field in ("genres", "keywords", "cast_members", "moods"):
        val = movie.get(field)
        if isinstance(val, str):
            try:
                movie[field] = json.loads(val)
            except json.JSONDecodeError:
                movie[field] = []
        elif val is None:
            movie[field] = []
    movie["is_featured"] = bool(movie.get("is_featured", 0))
    if not movie.get("poster_url"):
        movie["poster_url"] = f"/api/art/poster/{movie['id']}.svg"
    if not movie.get("backdrop_url"):
        movie["backdrop_url"] = f"/api/art/backdrop/{movie['id']}.svg"
    movie["fallback_poster_url"] = f"/api/art/poster/{movie['id']}.svg"
    movie["fallback_backdrop_url"] = f"/api/art/backdrop/{movie['id']}.svg"
    return movie


def deserialize_user(row: Dict[str, Any]) -> Dict[str, Any]:
    user = dict(row)
    user.pop("password_hash", None)
    for field in ("favourite_genres", "favourite_movies"):
        val = user.get(field)
        if isinstance(val, str):
            try:
                user[field] = json.loads(val)
            except json.JSONDecodeError:
                user[field] = []
        elif val is None:
            user[field] = []
    return user


def init_db(db_path: Path = DB_PATH) -> None:
    """Create tables and seed initial movies, MovieLens CSV, and demo users/reviews."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    ensure_movielens_csv()

    with get_db(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT DEFAULT '',
                avatar_color TEXT DEFAULT '#7c3aed',
                bio TEXT DEFAULT '',
                favourite_genres TEXT DEFAULT '[]',
                favourite_movies TEXT DEFAULT '[]',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS movies (
                id INTEGER PRIMARY KEY,
                tmdb_id INTEGER,
                title TEXT NOT NULL,
                tagline TEXT DEFAULT '',
                overview TEXT DEFAULT '',
                genres TEXT DEFAULT '[]',
                keywords TEXT DEFAULT '[]',
                cast_members TEXT DEFAULT '[]',
                director TEXT DEFAULT '',
                release_year INTEGER NOT NULL,
                language TEXT DEFAULT 'English',
                runtime INTEGER DEFAULT 120,
                imdb_rating REAL DEFAULT 7.5,
                vote_count INTEGER DEFAULT 1000,
                popularity REAL DEFAULT 50.0,
                trending_score REAL DEFAULT 50.0,
                poster_url TEXT DEFAULT '',
                backdrop_url TEXT DEFAULT '',
                trailer_key TEXT DEFAULT '',
                moods TEXT DEFAULT '[]',
                is_featured INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS watchlist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                movie_id INTEGER NOT NULL,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, movie_id),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (movie_id) REFERENCES movies(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS ratings_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                movie_id INTEGER NOT NULL,
                rating REAL NOT NULL CHECK(rating >= 0.5 AND rating <= 5.0),
                review_text TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, movie_id),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (movie_id) REFERENCES movies(id) ON DELETE CASCADE
            );
            """
        )

        # Seed movies if empty
        poster_map_path = Path(__file__).resolve().parent / "data" / "poster_urls.json"
        poster_map: Dict[str, str] = {}
        if poster_map_path.exists():
            try:
                poster_map = json.loads(poster_map_path.read_text(encoding="utf-8"))
            except Exception:
                poster_map = {}

        count = conn.execute("SELECT COUNT(*) AS cnt FROM movies").fetchone()["cnt"]
        if count == 0:
            for m in MOVIES_SEED:
                poster = m.get("poster_url") or poster_map.get(str(m["id"])) or f"/api/art/poster/{m['id']}.svg"
                backdrop = m.get("backdrop_url") or f"/api/art/backdrop/{m['id']}.svg"
                conn.execute(
                    """
                    INSERT INTO movies (
                        id, tmdb_id, title, tagline, overview, genres, keywords,
                        cast_members, director, release_year, language, runtime,
                        imdb_rating, vote_count, popularity, trending_score,
                        poster_url, backdrop_url, trailer_key, moods, is_featured
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        m["id"],
                        m.get("tmdb_id"),
                        m["title"],
                        m.get("tagline", ""),
                        m.get("overview", ""),
                        json.dumps(m.get("genres", [])),
                        json.dumps(m.get("keywords", [])),
                        json.dumps(m.get("cast_members", [])),
                        m.get("director", ""),
                        m["release_year"],
                        m.get("language", "English"),
                        m.get("runtime", 120),
                        m.get("imdb_rating", 7.5),
                        m.get("vote_count", 1000),
                        m.get("popularity", 50.0),
                        m.get("trending_score", 50.0),
                        poster,
                        backdrop,
                        m.get("trailer_key", ""),
                        json.dumps(m.get("moods", [])),
                        1 if m.get("is_featured") else 0,
                    ),
                )

        # Seed demo user & sample community users for rich collaborative filtering & reviews
        user_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
        if user_cnt == 0:
            demo_pw = hash_password("cinematch123")
            conn.execute(
                """
                INSERT INTO users (username, email, password_hash, full_name, avatar_color, bio, favourite_genres, favourite_movies)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "alex_cinema",
                    "demo@cinematch.ai",
                    demo_pw,
                    "Alex Rivera",
                    "#7c3aed",
                    "Sci-fi enthusiast, Nolan admirer, and weekend thriller binge-watcher.",
                    json.dumps(["Sci-Fi", "Thriller", "Action"]),
                    json.dumps([1, 2, 3]),
                ),
            )
            conn.execute(
                """
                INSERT INTO users (username, email, password_hash, full_name, avatar_color, bio, favourite_genres, favourite_movies)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "maya_films",
                    "maya@cinematch.ai",
                    demo_pw,
                    "Maya Lin",
                    "#2563eb",
                    "Lover of world cinema, Studio Ghibli, and emotional dramas.",
                    json.dumps(["Drama", "Romance", "Animation"]),
                    json.dumps([5, 13, 26]),
                ),
            )

            # Seed sample watchlist for demo user (id=1)
            for mid in (4, 8, 14, 19, 38):
                conn.execute(
                    "INSERT OR IGNORE INTO watchlist (user_id, movie_id) VALUES (1, ?)",
                    (mid,),
                )

            # Seed authentic ratings and reviews
            sample_reviews = [
                (1, 1, 5.0, "Masterpiece of layered storytelling and practical visual effects. Hans Zimmer's score elevates every dream level."),
                (1, 2, 5.0, "Emotional, scientifically grounded, and visually breathtaking. The docking sequence is unforgettable."),
                (1, 3, 5.0, "Heath Ledger's performance redefines cinematic tension. Still the gold standard for crime thrillers."),
                (1, 10, 4.5, "Revolutionary sci-fi action that still feels razor sharp decades later."),
                (2, 5, 5.0, "Razor-sharp satire with an unforgettable tonal shift. Every frame is meticulous."),
                (2, 13, 5.0, "Pure magic from start to finish. A timeless animated journey."),
                (2, 26, 4.5, "Quiet, devastating, and deeply human."),
                (2, 1, 4.5, "Complex heist architecture wrapped in emotional weight."),
            ]
            for uid, mid, rating, review in sample_reviews:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO ratings_reviews (user_id, movie_id, rating, review_text)
                    VALUES (?, ?, ?, ?)
                    """,
                    (uid, mid, rating, review),
                )


def fetch_all_movies(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM movies ORDER BY id ASC").fetchall()
    return [deserialize_movie(r) for r in rows]


def fetch_movie_by_id(conn: sqlite3.Connection, movie_id: int) -> Optional[Dict[str, Any]]:
    row = conn.execute("SELECT * FROM movies WHERE id = ?", (movie_id,)).fetchone()
    return deserialize_movie(row) if row else None

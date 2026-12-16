"""CineMatch FastAPI Backend Application."""

from __future__ import annotations

import json
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.auth import (
    create_access_token,
    get_current_user_id,
    get_optional_user_id,
    hash_password,
    verify_password,
)
from app.config import DB_PATH, STATIC_DIR
from app.database import (
    deserialize_movie,
    deserialize_user,
    fetch_all_movies,
    fetch_movie_by_id,
    get_db,
    init_db,
)
from app.ml.recommender import MOOD_PROFILES, CineMatchRecommender
from app.services.art_service import generate_backdrop_svg, generate_poster_svg
from app.services.tmdb_service import (
    fetch_tmdb_movie_details,
    is_tmdb_configured,
    search_tmdb_movies,
)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# --- Pydantic Schemas ---
class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(default="", max_length=80)


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=80)
    bio: Optional[str] = Field(default=None, max_length=300)
    avatar_color: Optional[str] = Field(default=None, max_length=20)
    favourite_genres: Optional[List[str]] = None
    favourite_movies: Optional[List[int]] = None


class ReviewRequest(BaseModel):
    rating: float = Field(..., ge=0.5, le=5.0)
    review_text: str = Field(default="", max_length=1500)


def _get_recommender(app_instance: FastAPI) -> CineMatchRecommender:
    return app_instance.state.recommender


def _reload_recommender(app_instance: FastAPI) -> None:
    with get_db(DB_PATH) as conn:
        movies = fetch_all_movies(conn)
    app_instance.state.recommender = CineMatchRecommender(movies)


@asynccontextmanager
async def lifespan(app_instance: FastAPI):
    init_db(DB_PATH)
    _reload_recommender(app_instance)
    yield


app = FastAPI(
    title="CineMatch API",
    description="Intelligent Movie Discovery & Hybrid ML Recommendation Engine",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# --- Helper Queries ---
def _get_user_context(
    conn, user_id: Optional[int]
) -> Tuple[Optional[Dict[str, Any]], List[int], Dict[int, float], List[Tuple[int, int, float]]]:
    live_rows = conn.execute("SELECT user_id, movie_id, rating FROM ratings_reviews").fetchall()
    live_db_ratings = [(r["user_id"], r["movie_id"], float(r["rating"])) for r in live_rows]

    if user_id is None:
        return None, [], {}, live_db_ratings

    user_row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user_row:
        return None, [], {}, live_db_ratings

    user = deserialize_user(user_row)
    watch_rows = conn.execute(
        "SELECT movie_id FROM watchlist WHERE user_id = ? ORDER BY added_at DESC", (user_id,)
    ).fetchall()
    watchlist_ids = [r["movie_id"] for r in watch_rows]

    user_ratings_rows = conn.execute(
        "SELECT movie_id, rating FROM ratings_reviews WHERE user_id = ?", (user_id,)
    ).fetchall()
    user_ratings = {r["movie_id"]: float(r["rating"]) for r in user_ratings_rows}

    return user, watchlist_ids, user_ratings, live_db_ratings


def _attach_user_flags(
    movies: List[Dict[str, Any]],
    watchlist_set: set[int],
    user_ratings: Dict[int, float],
) -> List[Dict[str, Any]]:
    enriched = []
    for m in movies:
        item = dict(m)
        item["in_watchlist"] = item["id"] in watchlist_set
        item["user_rating"] = user_ratings.get(item["id"])
        enriched.append(item)
    return enriched


# --- Health & Bespoke SVG Artwork ---
@app.get("/api/health")
def health_check() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": "CineMatch",
        "tmdb_configured": is_tmdb_configured(),
    }


@app.get("/api/art/poster/{movie_id}.svg")
def get_poster_svg(movie_id: int) -> Response:
    with get_db(DB_PATH) as conn:
        movie = fetch_movie_by_id(conn, movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found")
    svg = generate_poster_svg(
        title=movie["title"],
        release_year=movie["release_year"],
        genres=movie["genres"],
        imdb_rating=movie["imdb_rating"],
        director=movie.get("director", ""),
    )
    return Response(content=svg, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/art/backdrop/{movie_id}.svg")
def get_backdrop_svg(movie_id: int) -> Response:
    with get_db(DB_PATH) as conn:
        movie = fetch_movie_by_id(conn, movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found")
    svg = generate_backdrop_svg(
        title=movie["title"],
        release_year=movie["release_year"],
        genres=movie["genres"],
        tagline=movie.get("tagline", ""),
    )
    return Response(content=svg, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})


# --- Authentication & Profile ---
@app.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest) -> Dict[str, Any]:
    username = payload.username.strip()
    email = payload.email.strip().lower()
    if not re.match(r"^[a-zA-Z0-9_.-]{3,32}$", username):
        raise HTTPException(
            status_code=400,
            detail="Username must be 3-32 characters (letters, numbers, _, ., -).",
        )
    if not EMAIL_REGEX.match(email):
        raise HTTPException(status_code=400, detail="Please provide a valid email address.")

    pw_hash = hash_password(payload.password)
    with get_db(DB_PATH) as conn:
        existing = conn.execute(
            "SELECT id FROM users WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?)",
            (username, email),
        ).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="Username or email is already registered.")

        cur = conn.execute(
            """
            INSERT INTO users (username, email, password_hash, full_name, avatar_color, bio, favourite_genres, favourite_movies)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                username,
                email,
                pw_hash,
                payload.full_name.strip() or username,
                "#7c3aed",
                "Movie explorer on CineMatch.",
                json.dumps(["Sci-Fi", "Thriller"]),
                json.dumps([]),
            ),
        )
        user_id = cur.lastrowid
        user_row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    user = deserialize_user(user_row)
    token = create_access_token(user["id"], user["username"])
    return {"access_token": token, "token_type": "bearer", "user": user}


@app.post("/api/auth/login")
def login(payload: LoginRequest) -> Dict[str, Any]:
    ident = payload.identifier.strip()
    with get_db(DB_PATH) as conn:
        user_row = conn.execute(
            "SELECT * FROM users WHERE LOWER(email) = LOWER(?) OR LOWER(username) = LOWER(?)",
            (ident, ident),
        ).fetchone()
        if not user_row or not verify_password(payload.password, user_row["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email/username or password.")

    user = deserialize_user(user_row)
    token = create_access_token(user["id"], user["username"])
    return {"access_token": token, "token_type": "bearer", "user": user}


@app.get("/api/auth/me")
def get_me(user_id: int = Depends(get_current_user_id)) -> Dict[str, Any]:
    with get_db(DB_PATH) as conn:
        user, watchlist_ids, user_ratings, _ = _get_user_context(conn, user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        reviews_rows = conn.execute(
            """
            SELECT r.movie_id, r.rating, r.review_text, r.updated_at,
                   m.title, m.release_year, m.poster_url, m.genres
            FROM ratings_reviews r
            JOIN movies m ON m.id = r.movie_id
            WHERE r.user_id = ?
            ORDER BY r.updated_at DESC
            """,
            (user_id,),
        ).fetchall()
        fav_movies = []
        if user["favourite_movies"]:
            placeholders = ",".join("?" for _ in user["favourite_movies"])
            fav_rows = conn.execute(
                f"SELECT * FROM movies WHERE id IN ({placeholders})",
                tuple(user["favourite_movies"]),
            ).fetchall()
            fav_movies = [deserialize_movie(r) for r in fav_rows]

    for rev in reviews_rows:
        if isinstance(rev.get("genres"), str):
            rev["genres"] = json.loads(rev["genres"])

    return {
        "user": user,
        "stats": {
            "watchlist_count": len(watchlist_ids),
            "ratings_count": len(user_ratings),
            "favourite_genres_count": len(user["favourite_genres"]),
            "favourite_movies_count": len(user["favourite_movies"]),
        },
        "watchlist_ids": watchlist_ids,
        "ratings": user_ratings,
        "reviews": reviews_rows,
        "favourite_movie_objects": fav_movies,
    }


@app.put("/api/profile")
def update_profile(
    payload: ProfileUpdateRequest, user_id: int = Depends(get_current_user_id)
) -> Dict[str, Any]:
    with get_db(DB_PATH) as conn:
        user_row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user_row:
            raise HTTPException(status_code=404, detail="User not found")
        current = deserialize_user(user_row)

        full_name = payload.full_name.strip() if payload.full_name is not None else current["full_name"]
        bio = payload.bio.strip() if payload.bio is not None else current["bio"]
        avatar_color = payload.avatar_color or current["avatar_color"]
        fav_genres = payload.favourite_genres if payload.favourite_genres is not None else current["favourite_genres"]
        fav_movies = payload.favourite_movies if payload.favourite_movies is not None else current["favourite_movies"]

        conn.execute(
            """
            UPDATE users
            SET full_name = ?, bio = ?, avatar_color = ?, favourite_genres = ?, favourite_movies = ?
            WHERE id = ?
            """,
            (full_name, bio, avatar_color, json.dumps(fav_genres), json.dumps(fav_movies), user_id),
        )
        updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    return {"user": deserialize_user(updated)}


# --- Movies & Discovery Endpoints ---
@app.get("/api/movies/home")
def get_home_feed(
    request: Request, user_id: Optional[int] = Depends(get_optional_user_id)
) -> Dict[str, Any]:
    recommender = _get_recommender(request.app)
    with get_db(DB_PATH) as conn:
        all_movies = fetch_all_movies(conn)
        user, watchlist_ids, user_ratings, live_ratings = _get_user_context(conn, user_id)

    watch_set = set(watchlist_ids)

    hero = [m for m in all_movies if m["is_featured"]]
    if not hero:
        hero = sorted(all_movies, key=lambda m: m["trending_score"], reverse=True)[:5]

    trending = sorted(all_movies, key=lambda m: m["trending_score"], reverse=True)[:12]
    popular = sorted(all_movies, key=lambda m: m["popularity"], reverse=True)[:12]
    top_rated = sorted(all_movies, key=lambda m: (m["imdb_rating"], m["vote_count"]), reverse=True)[:12]

    fav_genres = user["favourite_genres"] if user else []
    liked_ids = user["favourite_movies"] if user else []
    recs = recommender.recommend(
        mode="hybrid",
        user_id=user_id,
        favourite_genres=fav_genres,
        liked_movie_ids=liked_ids,
        watchlist_ids=watchlist_ids,
        user_ratings=user_ratings,
        live_db_ratings=live_ratings,
        limit=12,
        exclude_rated=True,
    )

    genre_counts: Dict[str, int] = {}
    for m in all_movies:
        for g in m["genres"]:
            genre_counts[g] = genre_counts.get(g, 0) + 1
    genres_list = [
        {"name": g, "count": cnt}
        for g, cnt in sorted(genre_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    moods_list = [
        {"key": k, "label": v["label"], "description": v["description"]}
        for k, v in MOOD_PROFILES.items()
    ]

    return {
        "hero": _attach_user_flags(hero, watch_set, user_ratings),
        "trending": _attach_user_flags(trending, watch_set, user_ratings),
        "popular": _attach_user_flags(popular, watch_set, user_ratings),
        "top_rated": _attach_user_flags(top_rated, watch_set, user_ratings),
        "recommended_for_you": _attach_user_flags(recs, watch_set, user_ratings),
        "genres": genres_list,
        "moods": moods_list,
    }


@app.get("/api/movies")
def list_movies(
    q: str = Query(default=""),
    genre: str = Query(default=""),
    language: str = Query(default=""),
    year_from: Optional[int] = Query(default=None),
    year_to: Optional[int] = Query(default=None),
    min_rating: Optional[float] = Query(default=None),
    mood: str = Query(default=""),
    sort: str = Query(default="trending"),
    limit: int = Query(default=60, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user_id: Optional[int] = Depends(get_optional_user_id),
) -> Dict[str, Any]:
    with get_db(DB_PATH) as conn:
        all_movies = fetch_all_movies(conn)
        _, watchlist_ids, user_ratings, _ = _get_user_context(conn, user_id)

    watch_set = set(watchlist_ids)

    all_genres = sorted({g for m in all_movies for g in m["genres"]})
    all_languages = sorted({m["language"] for m in all_movies if m.get("language")})
    years = [m["release_year"] for m in all_movies] or [1970, 2025]

    filtered = all_movies
    q_norm = q.strip().lower()
    if q_norm:
        filtered = [
            m
            for m in filtered
            if q_norm in m["title"].lower()
            or q_norm in m.get("director", "").lower()
            or any(q_norm in c.lower() for c in m.get("cast_members", []))
            or any(q_norm in g.lower() for g in m.get("genres", []))
            or any(q_norm in k.lower() for k in m.get("keywords", []))
        ]

    if genre.strip():
        g_norm = genre.strip().lower()
        filtered = [m for m in filtered if any(g.lower() == g_norm for g in m["genres"])]

    if language.strip():
        l_norm = language.strip().lower()
        filtered = [m for m in filtered if m.get("language", "").lower() == l_norm]

    if year_from is not None:
        filtered = [m for m in filtered if m["release_year"] >= year_from]

    if year_to is not None:
        filtered = [m for m in filtered if m["release_year"] <= year_to]

    if min_rating is not None:
        filtered = [m for m in filtered if m["imdb_rating"] >= min_rating]

    if mood.strip():
        m_norm = mood.strip().lower()
        filtered = [m for m in filtered if any(mm.lower() == m_norm for mm in m.get("moods", []))]

    sort_key = sort.lower()
    if sort_key == "popular":
        filtered.sort(key=lambda m: m["popularity"], reverse=True)
    elif sort_key == "top_rated":
        filtered.sort(key=lambda m: (m["imdb_rating"], m["vote_count"]), reverse=True)
    elif sort_key == "year_desc":
        filtered.sort(key=lambda m: (m["release_year"], m["imdb_rating"]), reverse=True)
    elif sort_key == "title":
        filtered.sort(key=lambda m: m["title"].lower())
    else:
        filtered.sort(key=lambda m: m["trending_score"], reverse=True)

    total = len(filtered)
    sliced = filtered[offset : offset + limit]

    return {
        "movies": _attach_user_flags(sliced, watch_set, user_ratings),
        "total": total,
        "filters": {
            "genres": all_genres,
            "languages": all_languages,
            "min_year": min(years),
            "max_year": max(years),
        },
    }


@app.get("/api/movies/{movie_id}")
def get_movie_details(
    movie_id: int,
    request: Request,
    user_id: Optional[int] = Depends(get_optional_user_id),
) -> Dict[str, Any]:
    recommender = _get_recommender(request.app)
    with get_db(DB_PATH) as conn:
        movie = fetch_movie_by_id(conn, movie_id)
        if not movie:
            raise HTTPException(status_code=404, detail="Movie not found")

        _, watchlist_ids, user_ratings, _ = _get_user_context(conn, user_id)
        reviews = conn.execute(
            """
            SELECT r.id, r.user_id, r.rating, r.review_text, r.created_at, r.updated_at,
                   u.username, u.full_name, u.avatar_color
            FROM ratings_reviews r
            JOIN users u ON u.id = r.user_id
            WHERE r.movie_id = ?
            ORDER BY r.updated_at DESC
            """,
            (movie_id,),
        ).fetchall()

    watch_set = set(watchlist_ids)
    similar = recommender.get_similar_movies(movie_id, limit=8)
    user_review = next((r for r in reviews if user_id is not None and r["user_id"] == user_id), None)

    avg_user_rating = (
        round(sum(r["rating"] for r in reviews) / len(reviews), 2) if reviews else None
    )

    movie["in_watchlist"] = movie_id in watch_set
    movie["user_rating"] = user_ratings.get(movie_id)
    movie["user_review"] = user_review
    movie["community_rating_avg"] = avg_user_rating
    movie["community_rating_count"] = len(reviews)

    return {
        "movie": movie,
        "reviews": reviews,
        "similar_movies": _attach_user_flags(similar, watch_set, user_ratings),
    }


@app.get("/api/movies/{movie_id}/similar")
def get_similar_movies_route(
    movie_id: int,
    request: Request,
    limit: int = Query(default=8, ge=1, le=20),
    user_id: Optional[int] = Depends(get_optional_user_id),
) -> Dict[str, Any]:
    recommender = _get_recommender(request.app)
    if movie_id not in recommender.movie_by_id:
        raise HTTPException(status_code=404, detail="Movie not found")
    with get_db(DB_PATH) as conn:
        _, watchlist_ids, user_ratings, _ = _get_user_context(conn, user_id)

    similar = recommender.get_similar_movies(movie_id, limit=limit)
    return {"similar_movies": _attach_user_flags(similar, set(watchlist_ids), user_ratings)}


# --- Recommendation Engine Routes ---
@app.get("/api/recommendations")
def get_recommendations(
    request: Request,
    mode: str = Query(default="hybrid"),
    mood: str = Query(default=""),
    seed_movie_id: Optional[int] = Query(default=None),
    genres: str = Query(default=""),
    limit: int = Query(default=12, ge=1, le=30),
    user_id: Optional[int] = Depends(get_optional_user_id),
) -> Dict[str, Any]:
    recommender = _get_recommender(request.app)
    with get_db(DB_PATH) as conn:
        user, watchlist_ids, user_ratings, live_ratings = _get_user_context(conn, user_id)

    fav_genres = list(user["favourite_genres"]) if user else []
    liked_ids = list(user["favourite_movies"]) if user else []

    if genres.strip():
        fav_genres = [g.strip() for g in genres.split(",") if g.strip()]
    if seed_movie_id is not None:
        if seed_movie_id not in recommender.movie_by_id:
            raise HTTPException(status_code=404, detail="Seed movie not found")
        liked_ids = [seed_movie_id] + [mid for mid in liked_ids if mid != seed_movie_id]

    recs = recommender.recommend(
        mode=mode,
        user_id=user_id,
        favourite_genres=fav_genres,
        liked_movie_ids=liked_ids,
        watchlist_ids=watchlist_ids,
        user_ratings=user_ratings,
        live_db_ratings=live_ratings,
        mood=mood or None,
        limit=limit,
        exclude_rated=(seed_movie_id is None),
    )

    return {
        "mode": mode,
        "mood": mood or None,
        "recommendations": _attach_user_flags(recs, set(watchlist_ids), user_ratings),
    }


@app.get("/api/recommendations/mood/{mood}")
def get_mood_recommendations(
    mood: str,
    request: Request,
    limit: int = Query(default=12, ge=1, le=30),
    user_id: Optional[int] = Depends(get_optional_user_id),
) -> Dict[str, Any]:
    mood_key = mood.strip().lower()
    if mood_key not in MOOD_PROFILES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported mood '{mood}'. Choose from: {', '.join(MOOD_PROFILES.keys())}",
        )
    recommender = _get_recommender(request.app)
    with get_db(DB_PATH) as conn:
        user, watchlist_ids, user_ratings, live_ratings = _get_user_context(conn, user_id)

    recs = recommender.recommend(
        mode="mood",
        user_id=user_id,
        favourite_genres=user["favourite_genres"] if user else [],
        liked_movie_ids=user["favourite_movies"] if user else [],
        watchlist_ids=watchlist_ids,
        user_ratings=user_ratings,
        live_db_ratings=live_ratings,
        mood=mood_key,
        limit=limit,
        exclude_rated=False,
    )
    return {
        "mood": mood_key,
        "profile": MOOD_PROFILES[mood_key],
        "recommendations": _attach_user_flags(recs, set(watchlist_ids), user_ratings),
    }


# --- Watchlist Routes ---
@app.get("/api/watchlist")
def get_watchlist(user_id: int = Depends(get_current_user_id)) -> Dict[str, Any]:
    with get_db(DB_PATH) as conn:
        rows = conn.execute(
            """
            SELECT m.*, w.added_at
            FROM watchlist w
            JOIN movies m ON m.id = w.movie_id
            WHERE w.user_id = ?
            ORDER BY w.added_at DESC
            """,
            (user_id,),
        ).fetchall()
        _, _, user_ratings, _ = _get_user_context(conn, user_id)

    movies = [deserialize_movie(r) for r in rows]
    for m in movies:
        m["in_watchlist"] = True
        m["user_rating"] = user_ratings.get(m["id"])
    return {"movies": movies, "total": len(movies)}


@app.post("/api/watchlist/{movie_id}", status_code=status.HTTP_201_CREATED)
def add_to_watchlist(movie_id: int, user_id: int = Depends(get_current_user_id)) -> Dict[str, Any]:
    with get_db(DB_PATH) as conn:
        movie = fetch_movie_by_id(conn, movie_id)
        if not movie:
            raise HTTPException(status_code=404, detail="Movie not found")
        conn.execute(
            "INSERT OR IGNORE INTO watchlist (user_id, movie_id) VALUES (?, ?)",
            (user_id, movie_id),
        )
    return {"message": f"Added '{movie['title']}' to your watchlist.", "in_watchlist": True}


@app.delete("/api/watchlist/{movie_id}")
def remove_from_watchlist(movie_id: int, user_id: int = Depends(get_current_user_id)) -> Dict[str, Any]:
    with get_db(DB_PATH) as conn:
        conn.execute(
            "DELETE FROM watchlist WHERE user_id = ? AND movie_id = ?",
            (user_id, movie_id),
        )
    return {"message": "Removed from watchlist.", "in_watchlist": False}


# --- Ratings & Reviews ---
@app.post("/api/movies/{movie_id}/review")
def submit_review(
    movie_id: int,
    payload: ReviewRequest,
    user_id: int = Depends(get_current_user_id),
) -> Dict[str, Any]:
    with get_db(DB_PATH) as conn:
        movie = fetch_movie_by_id(conn, movie_id)
        if not movie:
            raise HTTPException(status_code=404, detail="Movie not found")

        conn.execute(
            """
            INSERT INTO ratings_reviews (user_id, movie_id, rating, review_text, updated_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id, movie_id) DO UPDATE SET
                rating = excluded.rating,
                review_text = excluded.review_text,
                updated_at = CURRENT_TIMESTAMP
            """,
            (user_id, movie_id, payload.rating, payload.review_text.strip()),
        )
        reviews = conn.execute(
            """
            SELECT r.id, r.user_id, r.rating, r.review_text, r.created_at, r.updated_at,
                   u.username, u.full_name, u.avatar_color
            FROM ratings_reviews r
            JOIN users u ON u.id = r.user_id
            WHERE r.movie_id = ?
            ORDER BY r.updated_at DESC
            """,
            (movie_id,),
        ).fetchall()

    return {
        "message": "Your rating and review have been saved.",
        "reviews": reviews,
        "user_rating": payload.rating,
    }


@app.delete("/api/movies/{movie_id}/review")
def delete_review(movie_id: int, user_id: int = Depends(get_current_user_id)) -> Dict[str, Any]:
    with get_db(DB_PATH) as conn:
        conn.execute(
            "DELETE FROM ratings_reviews WHERE user_id = ? AND movie_id = ?",
            (user_id, movie_id),
        )
    return {"message": "Review removed."}


# --- Optional Live TMDB Integration ---
@app.get("/api/tmdb/status")
def tmdb_status() -> Dict[str, Any]:
    return {"configured": is_tmdb_configured()}


@app.get("/api/tmdb/search")
async def tmdb_search(q: str = Query(..., min_length=1)) -> Dict[str, Any]:
    return await search_tmdb_movies(q)


@app.post("/api/tmdb/import/{tmdb_id}")
async def tmdb_import(
    tmdb_id: int,
    request: Request,
    user_id: int = Depends(get_current_user_id),
) -> Dict[str, Any]:
    if not is_tmdb_configured():
        raise HTTPException(
            status_code=400,
            detail="TMDB_API_KEY is not configured on the server.",
        )
    details = await fetch_tmdb_movie_details(tmdb_id)
    if not details:
        raise HTTPException(status_code=404, detail="Movie not found on TMDB.")

    with get_db(DB_PATH) as conn:
        existing = conn.execute("SELECT * FROM movies WHERE tmdb_id = ?", (tmdb_id,)).fetchone()
        if existing:
            return {"movie": deserialize_movie(existing), "imported": False}

        max_id_row = conn.execute("SELECT COALESCE(MAX(id), 0) AS max_id FROM movies").fetchone()
        new_id = int(max_id_row["max_id"]) + 1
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
                new_id,
                details["tmdb_id"],
                details["title"],
                details["tagline"],
                details["overview"],
                json.dumps(details["genres"]),
                json.dumps(details["keywords"]),
                json.dumps(details["cast_members"]),
                details["director"],
                details["release_year"],
                details["language"],
                details["runtime"],
                details["imdb_rating"],
                details["vote_count"],
                details["popularity"],
                details["trending_score"],
                details["poster_url"],
                details["backdrop_url"],
                details["trailer_key"],
                json.dumps(details["moods"]),
                0,
            ),
        )
        saved = fetch_movie_by_id(conn, new_id)

    _reload_recommender(request.app)
    return {"movie": saved, "imported": True}


# --- SPA Catch-All Serving ---
@app.get("/{full_path:path}", response_class=HTMLResponse)
def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API route not found")
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        return HTMLResponse("<h1>CineMatch frontend not built yet.</h1>", status_code=200)
    return FileResponse(str(index_file))

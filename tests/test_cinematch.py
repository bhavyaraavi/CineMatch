"""Automated test suite for CineMatch ML engine, database, auth, and FastAPI endpoints."""

import asyncio
import os
import tempfile
from pathlib import Path

# Isolate test database before importing app modules
_TEST_DB_DIR = tempfile.mkdtemp(prefix="cinematch_test_")
os.environ["CINEMATCH_DB_PATH"] = str(Path(_TEST_DB_DIR) / "test_cinematch.db")

import httpx  # noqa: E402
import pytest  # noqa: E402

from app.config import DB_PATH  # noqa: E402
from app.database import init_db  # noqa: E402
from app.main import _reload_recommender, app  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def setup_app_state():
    init_db(DB_PATH)
    _reload_recommender(app)


def _run(coro):
    return asyncio.run(coro)


def test_health_and_home_feed():
    async def scenario():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            r = await client.get("/api/health")
            assert r.status_code == 200
            assert r.json()["status"] == "ok"

            home = await client.get("/api/movies/home")
            assert home.status_code == 200
            data = home.json()
            assert len(data["hero"]) >= 1
            assert len(data["trending"]) >= 10
            assert len(data["popular"]) >= 10
            assert len(data["top_rated"]) >= 10
            assert len(data["recommended_for_you"]) >= 6
            assert len(data["genres"]) >= 8
            assert len(data["moods"]) == 5

    _run(scenario())


def test_search_and_multi_filters():
    async def scenario():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            r = await client.get("/api/movies", params={"q": "Inception"})
            assert r.status_code == 200
            titles = [m["title"] for m in r.json()["movies"]]
            assert "Inception" in titles

            r2 = await client.get(
                "/api/movies",
                params={"genre": "Sci-Fi", "min_rating": 8.5, "sort": "top_rated"},
            )
            assert r2.status_code == 200
            movies = r2.json()["movies"]
            assert len(movies) >= 3
            for m in movies:
                assert "Sci-Fi" in m["genres"]
                assert m["imdb_rating"] >= 8.5

    _run(scenario())


def test_content_collaborative_hybrid_and_mood_recommendations():
    async def scenario():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            sim_resp = await client.get("/api/movies/1/similar")
            assert sim_resp.status_code == 200
            sim_movies = sim_resp.json()["similar_movies"]
            assert len(sim_movies) >= 5
            assert all("similarity_score" in m and "reason" in m for m in sim_movies)

            for mode in ("content", "collaborative", "hybrid"):
                rec = await client.get(
                    "/api/recommendations",
                    params={"mode": mode, "seed_movie_id": 1, "limit": 6},
                )
                assert rec.status_code == 200
                items = rec.json()["recommendations"]
                assert len(items) == 6
                assert all(
                    "match_percent" in m and "scores" in m and "reason" in m
                    for m in items
                )

            for mood in ("happy", "sad", "romantic", "thriller", "action"):
                mr = await client.get(f"/api/recommendations/mood/{mood}")
                assert mr.status_code == 200
                assert len(mr.json()["recommendations"]) >= 6

    _run(scenario())


def test_auth_profile_watchlist_and_reviews_flow():
    async def scenario():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            demo_login = await client.post(
                "/api/auth/login",
                json={"identifier": "demo@cinematch.ai", "password": "cinematch123"},
            )
            assert demo_login.status_code == 200
            assert demo_login.json()["user"]["username"] == "alex_cinema"

            reg = await client.post(
                "/api/auth/register",
                json={
                    "username": "tester_cine",
                    "email": "tester@cinematch.test",
                    "password": "password123",
                    "full_name": "Test User",
                },
            )
            assert reg.status_code == 201
            token = reg.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            prof = await client.put(
                "/api/profile",
                headers=headers,
                json={
                    "bio": "Loves mind-bending sci-fi.",
                    "favourite_genres": ["Sci-Fi", "Mystery"],
                    "favourite_movies": [1, 2],
                },
            )
            assert prof.status_code == 200
            assert prof.json()["user"]["favourite_genres"] == ["Sci-Fi", "Mystery"]

            add_w = await client.post("/api/watchlist/4", headers=headers)
            assert add_w.status_code == 201
            get_w = await client.get("/api/watchlist", headers=headers)
            assert any(m["id"] == 4 for m in get_w.json()["movies"])
            del_w = await client.delete("/api/watchlist/4", headers=headers)
            assert del_w.status_code == 200

            rev = await client.post(
                "/api/movies/4/review",
                headers=headers,
                json={"rating": 5.0, "review_text": "Monumental sci-fi spectacle!"},
            )
            assert rev.status_code == 200
            assert any(
                r["review_text"] == "Monumental sci-fi spectacle!"
                for r in rev.json()["reviews"]
            )

            pers = await client.get(
                "/api/recommendations",
                headers=headers,
                params={"mode": "hybrid", "limit": 6},
            )
            assert pers.status_code == 200
            assert len(pers.json()["recommendations"]) == 6

            del_rev = await client.delete("/api/movies/4/review", headers=headers)
            assert del_rev.status_code == 200

    _run(scenario())


def test_svg_art_and_spa_routes():
    async def scenario():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            p = await client.get("/api/art/poster/1.svg")
            assert p.status_code == 200
            assert "image/svg+xml" in p.headers["content-type"]

            b = await client.get("/api/art/backdrop/1.svg")
            assert b.status_code == 200
            assert "image/svg+xml" in b.headers["content-type"]

            for route in (
                "/",
                "/discover",
                "/trending",
                "/popular",
                "/top-rated",
                "/genres",
                "/movie/1",
                "/watchlist",
                "/profile",
                "/login",
                "/register",
            ):
                page = await client.get(route)
                assert page.status_code == 200
                assert "CineMatch" in page.text

    _run(scenario())

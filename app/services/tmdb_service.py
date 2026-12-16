"""Optional live TMDB API v3 integration with graceful curated fallback."""

from typing import Any, Dict, List, Optional

import httpx

from app.config import TMDB_API_KEY, TMDB_BASE_URL, TMDB_IMAGE_BASE


def is_tmdb_configured() -> bool:
    return bool(TMDB_API_KEY)


async def search_tmdb_movies(query: str, page: int = 1) -> Dict[str, Any]:
    """Search TMDB API v3 if TMDB_API_KEY is configured."""
    if not TMDB_API_KEY:
        return {
            "configured": False,
            "results": [],
            "message": "TMDB_API_KEY is not set; using built-in curated TMDB-aligned catalog.",
        }

    url = f"{TMDB_BASE_URL}/search/movie"
    params = {"api_key": TMDB_API_KEY, "query": query, "page": page, "include_adult": "false"}
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

    results: List[Dict[str, Any]] = []
    for item in data.get("results", [])[:12]:
        poster_path = item.get("poster_path")
        backdrop_path = item.get("backdrop_path")
        release_date = item.get("release_date") or ""
        year = int(release_date[:4]) if len(release_date) >= 4 and release_date[:4].isdigit() else 2024
        results.append(
            {
                "tmdb_id": item.get("id"),
                "title": item.get("title") or item.get("original_title") or "Untitled",
                "overview": item.get("overview") or "",
                "release_year": year,
                "imdb_rating": round(float(item.get("vote_average") or 7.0), 1),
                "vote_count": int(item.get("vote_count") or 0),
                "popularity": round(float(item.get("popularity") or 50.0), 1),
                "poster_url": f"{TMDB_IMAGE_BASE}/w500{poster_path}" if poster_path else "",
                "backdrop_url": f"{TMDB_IMAGE_BASE}/w1280{backdrop_path}" if backdrop_path else "",
            }
        )
    return {"configured": True, "results": results}


async def fetch_tmdb_movie_details(tmdb_id: int) -> Optional[Dict[str, Any]]:
    """Fetch full movie details, credits, keywords, and YouTube trailer from TMDB API v3."""
    if not TMDB_API_KEY:
        return None

    url = f"{TMDB_BASE_URL}/movie/{tmdb_id}"
    params = {
        "api_key": TMDB_API_KEY,
        "append_to_response": "credits,videos,keywords",
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(url, params=params)
        if resp.status_code != 200:
            return None
        data = resp.json()

    genres = [g["name"] for g in data.get("genres", []) if g.get("name")]
    keywords = [k["name"] for k in data.get("keywords", {}).get("keywords", []) if k.get("name")][:10]
    credits = data.get("credits", {})
    cast_members = [c["name"] for c in credits.get("cast", [])[:6] if c.get("name")]
    director = next(
        (c["name"] for c in credits.get("crew", []) if c.get("job") == "Director"),
        "Unknown",
    )
    trailer_key = ""
    for v in data.get("videos", {}).get("results", []):
        if v.get("site") == "YouTube" and v.get("type") in ("Trailer", "Teaser") and v.get("key"):
            trailer_key = v["key"]
            break

    release_date = data.get("release_date") or ""
    year = int(release_date[:4]) if len(release_date) >= 4 and release_date[:4].isdigit() else 2024
    poster_path = data.get("poster_path")
    backdrop_path = data.get("backdrop_path")

    return {
        "tmdb_id": data["id"],
        "title": data.get("title") or "Untitled",
        "tagline": data.get("tagline") or "",
        "overview": data.get("overview") or "",
        "genres": genres or ["Drama"],
        "keywords": keywords,
        "cast_members": cast_members,
        "director": director,
        "release_year": year,
        "language": (data.get("spoken_languages") or [{}])[0].get("english_name", "English"),
        "runtime": int(data.get("runtime") or 120),
        "imdb_rating": round(float(data.get("vote_average") or 7.0), 1),
        "vote_count": int(data.get("vote_count") or 100),
        "popularity": round(float(data.get("popularity") or 50.0), 1),
        "trending_score": round(float(data.get("popularity") or 50.0), 1),
        "poster_url": f"{TMDB_IMAGE_BASE}/w500{poster_path}" if poster_path else "",
        "backdrop_url": f"{TMDB_IMAGE_BASE}/w1280{backdrop_path}" if backdrop_path else "",
        "trailer_key": trailer_key,
        "moods": ["Thriller"] if "Thriller" in genres else ["Happy"],
        "is_featured": False,
    }

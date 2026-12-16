# CineMatch – Discover Your Next Favourite Movie

CineMatch is a full-stack, AI-powered movie discovery and recommendation platform built with **FastAPI**, **Scikit-learn**, **Pandas**, **SQLite**, and a modern **HTML5 / CSS3 / Vanilla ES Modules** dark-theme cinema interface.

---

## Key Features

- **Cinematic Dark UI**: Obsidian, deep navy, and charcoal surfaces accented with purple (`#8b5cf6`) and electric blue (`#3b82f6`), glassmorphism cards, smooth hover animations, and responsive desktop/tablet/mobile navigation.
- **Hybrid ML Recommendation Engine**:
  - **Content-Based Filtering**: `TfidfVectorizer` (1–2 n-grams) + `cosine_similarity` across genres, cast, director, keywords, moods, and plot overview.
  - **Collaborative Filtering**: Mean-centered user-user `cosine_similarity` over a MovieLens-format ratings dataset (`data/movielens_ratings.csv`) merged live with SQLite user ratings.
  - **Hybrid Recommendation**: Weighted ensemble combining content similarity, collaborative predictions, and quality priors with explainable tags (e.g., *"Because you liked Inception"*).
  - **Mood-Based Discovery**: Curated + TF-IDF mood matching for `Happy`, `Sad`, `Romantic`, `Thriller`, and `Action`.
- **Full Discovery & User Flows**:
  - Home spotlight carousel, Trending, Popular, Top Rated, Browse by Genre, and Discover Movies with multi-filter search (genre, language, release year range, minimum IMDb rating, mood, sort order).
  - Movie Details page with embedded YouTube trailer modal/player, cast & director search chips, Watchlist toggle, interactive 5-star ratings & written reviews, and TF-IDF Similar Movies.
  - User Authentication (PBKDF2-SHA256 password hashing + HMAC-SHA256 JWT tokens), User Profile with favourite genres & favourite movies picker, and Watchlist management.
- **Optional Live TMDB API v3 Sync**: Set `TMDB_API_KEY` to search and import live movies from TMDB directly into the SQLite catalog and retrain the TF-IDF engine on the fly. Works 100% out-of-the-box with the curated 60-movie catalog and bespoke SVG artwork fallback even without an API key.

---

## Project Structure

```text
cinematch/
├── app/
│   ├── auth.py                # PBKDF2 hashing & HMAC-SHA256 JWT tokens
│   ├── config.py              # Paths, env vars, TMDB configuration
│   ├── database.py            # SQLite schema & seeding
│   ├── main.py                # FastAPI routes & SPA serving
│   ├── data/
│   │   ├── movies_seed.py     # 60 curated movies with TMDB metadata & trailers
│   │   └── movielens_seed.py  # MovieLens-format collaborative ratings generator
│   ├── ml/
│   │   └── recommender.py     # TF-IDF Content, Collaborative, Hybrid & Mood engine
│   └── services/
│       ├── art_service.py     # SVG poster & backdrop generator fallback
│       └── tmdb_service.py    # Optional live TMDB API v3 client
├── static/
│   ├── index.html             # SPA shell
│   ├── css/styles.css         # Cinematic dark theme & responsive layout
│   └── js/
│       ├── api.js             # REST API client
│       ├── state.js           # Client session & router state
│       ├── components.js      # Reusable UI components
│       ├── pages.js           # All page views
│       └── app.js             # SPA router & event delegation
├── tests/
│   └── test_cinematch.py      # Pytest suite for ML, auth, DB & API routes
└── requirements.txt
```

---

## Installation & Execution

### 1. Create and activate a virtual environment
```bash
python -m venv .venv
```

On Windows PowerShell:
```powershell
.\.venv\Scripts\Activate.ps1
```

On macOS / Linux:
```bash
source .venv/bin/activate
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. (Optional) Configure TMDB API Key
```powershell
$env:TMDB_API_KEY="your_tmdb_v3_api_key"
```

### 4. Start the server
```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open your browser at **http://127.0.0.1:8000**.

### Demo Account
You can register a new account or click **"Quick Demo Sign-In"** on `/login`:
- **Email**: `demo@cinematch.ai`
- **Password**: `cinematch123`

---

## Running Automated Tests

```bash
pytest -v
```

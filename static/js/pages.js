import { api, setSession } from "./api.js";
import {
  escapeHtml,
  openTrailerModal,
  renderHeroBanner,
  renderMovieCard,
  renderNavbar,
  renderSkeletonGrid,
} from "./components.js";
import { navigate, refreshAuthSession, showToast, state } from "./state.js";

const ALL_GENRES = [
  "Action",
  "Adventure",
  "Animation",
  "Comedy",
  "Crime",
  "Drama",
  "Fantasy",
  "Horror",
  "Mystery",
  "Romance",
  "Sci-Fi",
  "Thriller",
];

const MOOD_LIST = [
  { key: "happy", label: "Happy", emoji: "&#128516;" },
  { key: "sad", label: "Sad / Emotional", emoji: "&#128546;" },
  { key: "romantic", label: "Romantic", emoji: "&#10084;" },
  { key: "thriller", label: "Thriller", emoji: "&#128269;" },
  { key: "action", label: "Action", emoji: "&#9889;" },
];

export async function renderHomePage(root) {
  root.innerHTML = `
    <div id="home-hero-slot"></div>
    <div class="container">
      <div class="discovery-strip">
        <form id="home-search-form" class="hero-search-form">
          <input id="home-search-input" class="input-field" type="search" placeholder="Search by movie title, director, actor, or keyword (e.g. Inception, Nolan, cyberpunk)..." />
          <button type="submit" class="btn btn-primary">Search Movies</button>
        </form>
        <div class="mood-bar" id="home-mood-bar">
          <span class="mood-bar-label">Pick Your Mood:</span>
          ${MOOD_LIST.map(
            (m) => `<button class="chip" data-mood="${m.key}">${m.emoji} ${m.label}</button>`
          ).join("")}
        </div>
      </div>

      <section class="section" id="home-recs-section">
        <div class="section-header">
          <div>
            <h2 class="section-title" id="home-recs-title">Recommended For You</h2>
            <p class="section-subtitle" id="home-recs-subtitle">
              ${
                state.user
                  ? `Personalized hybrid picks for ${escapeHtml(state.user.username)} using TF-IDF & Collaborative Filtering`
                  : "Smart hybrid recommendations — sign in or pick a mood to personalize further"
              }
            </p>
          </div>
          <div class="engine-switcher" id="home-engine-switcher">
            <button class="engine-tab active" data-rec-mode="hybrid">Hybrid AI</button>
            <button class="engine-tab" data-rec-mode="content">Content (TF-IDF)</button>
            <button class="engine-tab" data-rec-mode="collaborative">Collaborative</button>
          </div>
        </div>
        <div id="home-recs-grid">${renderSkeletonGrid(6)}</div>
      </section>

      <section class="section">
        <div class="section-header">
          <div>
            <h2 class="section-title">Trending Movies</h2>
            <p class="section-subtitle">What cinema lovers are watching right now</p>
          </div>
          <a href="/trending" data-nav="/trending" class="btn btn-glass btn-sm">View All &rarr;</a>
        </div>
        <div id="home-trending-grid">${renderSkeletonGrid(6)}</div>
      </section>

      <section class="section">
        <div class="section-header">
          <div>
            <h2 class="section-title">Popular Movies</h2>
            <p class="section-subtitle">Blockbusters and audience favourites worldwide</p>
          </div>
          <a href="/popular" data-nav="/popular" class="btn btn-glass btn-sm">View All &rarr;</a>
        </div>
        <div id="home-popular-grid">${renderSkeletonGrid(6)}</div>
      </section>

      <section class="section">
        <div class="section-header">
          <div>
            <h2 class="section-title">Top Rated Movies</h2>
            <p class="section-subtitle">Highest IMDb rated masterpieces of all time</p>
          </div>
          <a href="/top-rated" data-nav="/top-rated" class="btn btn-glass btn-sm">View All &rarr;</a>
        </div>
        <div id="home-toprated-grid">${renderSkeletonGrid(6)}</div>
      </section>

      <section class="section">
        <div class="section-header">
          <div>
            <h2 class="section-title">Browse by Genre</h2>
            <p class="section-subtitle">Jump straight into your favourite cinematic world</p>
          </div>
          <a href="/genres" data-nav="/genres" class="btn btn-glass btn-sm">All Genres &rarr;</a>
        </div>
        <div id="home-genres-grid" class="genre-grid"></div>
      </section>
    </div>
  `;

  // Wire search
  const searchForm = document.getElementById("home-search-form");
  const searchInput = document.getElementById("home-search-input");
  if (searchForm && searchInput) {
    searchForm.addEventListener("submit", (e) => {
      e.preventDefault();
      const q = searchInput.value.trim();
      navigate(q ? `/discover?q=${encodeURIComponent(q)}` : "/discover");
    });
  }

  try {
    const feed = await api.getHomeFeed();
    renderHeroBanner(feed.hero, document.getElementById("home-hero-slot"));

    const renderGrid = (elId, movies, showReason = false) => {
      const el = document.getElementById(elId);
      if (!el) return;
      el.innerHTML = `<div class="movies-grid">${movies
        .slice(0, 6)
        .map((m) => renderMovieCard(m, { showReason }))
        .join("")}</div>`;
    };

    renderGrid("home-recs-grid", feed.recommended_for_you, true);
    renderGrid("home-trending-grid", feed.trending, false);
    renderGrid("home-popular-grid", feed.popular, false);
    renderGrid("home-toprated-grid", feed.top_rated, false);

    const genresGrid = document.getElementById("home-genres-grid");
    if (genresGrid) {
      genresGrid.innerHTML = (feed.genres || [])
        .slice(0, 12)
        .map(
          (g) => `
        <a href="/genres/${encodeURIComponent(g.name)}" data-nav="/genres/${encodeURIComponent(g.name)}" class="genre-tile">
          <h3>${escapeHtml(g.name)}</h3>
          <p>${g.count} curated titles</p>
        </a>`
        )
        .join("");
    }

    // Wire engine switcher
    const engineTabs = document.querySelectorAll("#home-engine-switcher .engine-tab");
    const recsGrid = document.getElementById("home-recs-grid");
    const recsTitle = document.getElementById("home-recs-title");
    const recsSub = document.getElementById("home-recs-subtitle");

    engineTabs.forEach((tab) => {
      tab.addEventListener("click", async () => {
        engineTabs.forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        document.querySelectorAll("#home-mood-bar .chip").forEach((c) => c.classList.remove("active"));
        const mode = tab.getAttribute("data-rec-mode");
        recsGrid.innerHTML = renderSkeletonGrid(6);
        try {
          const data = await api.getRecommendations({ mode, limit: 6 });
          const titles = {
            hybrid: "Recommended For You (Hybrid AI)",
            content: "Content-Based Picks (TF-IDF + Cosine)",
            collaborative: "Collaborative Filtering Picks",
          };
          recsTitle.textContent = titles[mode] || "Recommended For You";
          recsSub.textContent =
            mode === "content"
              ? "Matched by genres, cast, director, keywords & plot cosine similarity"
              : mode === "collaborative"
              ? "Predicted from MovieLens & CineMatch users with similar taste"
              : "Blending TF-IDF content similarity and collaborative user taste";
          recsGrid.innerHTML = `<div class="movies-grid">${data.recommendations
            .map((m) => renderMovieCard(m, { showReason: true }))
            .join("")}</div>`;
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });

    // Wire mood bar
    const moodChips = document.querySelectorAll("#home-mood-bar .chip");
    moodChips.forEach((chip) => {
      chip.addEventListener("click", async () => {
        const mood = chip.getAttribute("data-mood");
        const wasActive = chip.classList.contains("active");
        moodChips.forEach((c) => c.classList.remove("active"));
        if (wasActive) {
          // Reset back to hybrid
          const hybridTab = document.querySelector('#home-engine-switcher [data-rec-mode="hybrid"]');
          if (hybridTab) hybridTab.click();
          return;
        }
        chip.classList.add("active");
        engineTabs.forEach((t) => t.classList.remove("active"));
        recsGrid.innerHTML = renderSkeletonGrid(6);
        try {
          const res = await api.getMoodRecommendations(mood, 6);
          recsTitle.textContent = `${res.profile.label} Picks`;
          recsSub.textContent = res.profile.description;
          recsGrid.innerHTML = `<div class="movies-grid">${res.recommendations
            .map((m) => renderMovieCard(m, { showReason: true }))
            .join("")}</div>`;
          document.getElementById("home-recs-section")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  } catch (err) {
    root.innerHTML = `<div class="container"><div class="empty-state"><h3>Unable to load home feed</h3><p>${escapeHtml(err.message)}</p></div></div>`;
  }
}

export async function renderDiscoverPage(root) {
  const params = new URLSearchParams(window.location.search);
  const initialQ = params.get("q") || "";
  const initialGenre = params.get("genre") || "";
  const initialMood = params.get("mood") || "";
  const initialMode = params.get("mode") || "catalog";

  root.innerHTML = `
    <div class="page-hero-banner">
      <div class="container" style="display:flex;justify-content:space-between;align-items:flex-end;gap:16px;flex-wrap:wrap;">
        <div>
          <h1>Discover Movies</h1>
          <p>Search, filter by genre, language, release year, and rating — or switch to our AI Recommendation Lab.</p>
        </div>
        <div class="engine-switcher" id="discover-mode-tabs">
          <button class="engine-tab ${initialMode === "catalog" ? "active" : ""}" data-dmode="catalog">Catalog &amp; Filters</button>
          <button class="engine-tab ${initialMode === "hybrid" ? "active" : ""}" data-dmode="hybrid">Hybrid AI</button>
          <button class="engine-tab ${initialMode === "content" ? "active" : ""}" data-dmode="content">TF-IDF Content</button>
          <button class="engine-tab ${initialMode === "collaborative" ? "active" : ""}" data-dmode="collaborative">Collaborative</button>
        </div>
      </div>
    </div>

    <div class="container">
      <form id="discover-filters" class="filter-panel">
        <div class="filter-group" style="grid-column: span 2;">
          <label for="f-q">Search Title / Cast / Director</label>
          <input id="f-q" class="input-field" type="search" value="${escapeHtml(initialQ)}" placeholder="e.g. Nolan, Interstellar, Tokyo..." />
        </div>
        <div class="filter-group">
          <label for="f-genre">Genre</label>
          <select id="f-genre" class="input-field">
            <option value="">All Genres</option>
            ${ALL_GENRES.map(
              (g) => `<option value="${g}" ${initialGenre.toLowerCase() === g.toLowerCase() ? "selected" : ""}>${g}</option>`
            ).join("")}
          </select>
        </div>
        <div class="filter-group">
          <label for="f-language">Language</label>
          <select id="f-language" class="input-field">
            <option value="">All Languages</option>
            <option value="English">English</option>
            <option value="Korean">Korean</option>
            <option value="Japanese">Japanese</option>
            <option value="French">French</option>
            <option value="Hindi">Hindi</option>
            <option value="Spanish">Spanish</option>
          </select>
        </div>
        <div class="filter-group">
          <label for="f-year-from">Year From</label>
          <input id="f-year-from" class="input-field" type="number" min="1950" max="2026" placeholder="1970" />
        </div>
        <div class="filter-group">
          <label for="f-year-to">Year To</label>
          <input id="f-year-to" class="input-field" type="number" min="1950" max="2026" placeholder="2025" />
        </div>
        <div class="filter-group">
          <label for="f-rating">Min IMDb Rating</label>
          <select id="f-rating" class="input-field">
            <option value="">Any Rating</option>
            <option value="7.0">7.0+</option>
            <option value="7.5">7.5+</option>
            <option value="8.0">8.0+</option>
            <option value="8.5">8.5+</option>
          </select>
        </div>
        <div class="filter-group">
          <label for="f-mood">Mood</label>
          <select id="f-mood" class="input-field">
            <option value="">Any Mood</option>
            ${MOOD_LIST.map(
              (m) => `<option value="${m.key}" ${initialMood === m.key ? "selected" : ""}>${m.label}</option>`
            ).join("")}
          </select>
        </div>
        <div class="filter-group">
          <label for="f-sort">Sort By</label>
          <select id="f-sort" class="input-field">
            <option value="trending">Trending</option>
            <option value="popular">Popularity</option>
            <option value="top_rated">Highest Rated</option>
            <option value="year_desc">Newest First</option>
            <option value="title">Title (A–Z)</option>
          </select>
        </div>
        <div class="filter-group" style="display:flex;gap:8px;">
          <button type="submit" class="btn btn-primary btn-sm" style="flex:1;">Apply</button>
          <button type="button" id="f-reset-btn" class="btn btn-outline btn-sm">Reset</button>
        </div>
      </form>

      <div id="discover-status" style="margin:20px 0 12px;color:#94a3b8;font-size:0.9rem;"></div>
      <div id="discover-results">${renderSkeletonGrid(12)}</div>
    </div>
  `;

  let currentMode = initialMode;
  const form = document.getElementById("discover-filters");
  const statusEl = document.getElementById("discover-status");
  const resultsEl = document.getElementById("discover-results");

  async function loadResults() {
    resultsEl.innerHTML = renderSkeletonGrid(8);
    try {
      if (currentMode !== "catalog") {
        const genreVal = document.getElementById("f-genre").value;
        const moodVal = document.getElementById("f-mood").value;
        const res = await api.getRecommendations({
          mode: currentMode,
          genres: genreVal,
          mood: moodVal,
          limit: 18,
        });
        const labelMap = {
          hybrid: "Hybrid AI Recommendations (TF-IDF + Collaborative Filtering)",
          content: "Content-Based Filtering (TF-IDF Cosine Similarity)",
          collaborative: "Collaborative Filtering (MovieLens + Community Ratings)",
        };
        statusEl.textContent = `${res.recommendations.length} personalized picks via ${labelMap[currentMode]}`;
        if (!res.recommendations.length) {
          resultsEl.innerHTML = `<div class="empty-state"><h3>No recommendations found</h3><p>Try rating a few movies or selecting favourite genres in your profile.</p></div>`;
          return;
        }
        resultsEl.innerHTML = `<div class="movies-grid">${res.recommendations
          .map((m) => renderMovieCard(m, { showReason: true }))
          .join("")}</div>`;
        return;
      }

      const payload = {
        q: document.getElementById("f-q").value.trim(),
        genre: document.getElementById("f-genre").value,
        language: document.getElementById("f-language").value,
        year_from: document.getElementById("f-year-from").value,
        year_to: document.getElementById("f-year-to").value,
        min_rating: document.getElementById("f-rating").value,
        mood: document.getElementById("f-mood").value,
        sort: document.getElementById("f-sort").value,
        limit: 60,
      };
      const res = await api.listMovies(payload);
      statusEl.textContent = `Showing ${res.movies.length} of ${res.total} matching movies`;
      if (!res.movies.length) {
        resultsEl.innerHTML = `
          <div class="empty-state">
            <h3>No movies matched your filters</h3>
            <p>Try clearing one or more filters or broadening your search term.</p>
            <button id="empty-reset-btn" class="btn btn-primary">Reset All Filters</button>
          </div>`;
        document.getElementById("empty-reset-btn")?.addEventListener("click", resetFilters);
        return;
      }
      resultsEl.innerHTML = `<div class="movies-grid">${res.movies
        .map((m) => renderMovieCard(m, { showReason: false }))
        .join("")}</div>`;
    } catch (err) {
      resultsEl.innerHTML = `<div class="empty-state"><h3>Could not load movies</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  }

  function resetFilters() {
    document.getElementById("f-q").value = "";
    document.getElementById("f-genre").value = "";
    document.getElementById("f-language").value = "";
    document.getElementById("f-year-from").value = "";
    document.getElementById("f-year-to").value = "";
    document.getElementById("f-rating").value = "";
    document.getElementById("f-mood").value = "";
    document.getElementById("f-sort").value = "trending";
    loadResults();
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    loadResults();
  });
  document.getElementById("f-reset-btn")?.addEventListener("click", resetFilters);
  ["f-genre", "f-language", "f-rating", "f-mood", "f-sort"].forEach((id) => {
    document.getElementById(id)?.addEventListener("change", loadResults);
  });

  document.querySelectorAll("#discover-mode-tabs .engine-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll("#discover-mode-tabs .engine-tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      currentMode = tab.getAttribute("data-dmode");
      loadResults();
    });
  });

  await loadResults();
}

export async function renderCollectionPage(root, type) {
  const config = {
    trending: {
      title: "Trending Movies",
      subtitle: "Real-time momentum across CineMatch — ranked by trending velocity and audience buzz.",
      sort: "trending",
    },
    popular: {
      title: "Popular Movies",
      subtitle: "Most-watched global blockbusters, cult classics, and audience favourites.",
      sort: "popular",
    },
    "top-rated": {
      title: "Top Rated Movies",
      subtitle: "Critically acclaimed cinema ranked by IMDb rating and vote depth.",
      sort: "top_rated",
    },
  }[type];

  root.innerHTML = `
    <div class="page-hero-banner">
      <div class="container">
        <h1>${config.title}</h1>
        <p>${config.subtitle}</p>
      </div>
    </div>
    <div class="container">
      <div class="mood-bar" style="margin-top:22px;" id="collection-genre-bar">
        <span class="mood-bar-label">Quick Genre Filter:</span>
        <button class="chip active" data-cgenre="">All</button>
        ${["Action", "Sci-Fi", "Thriller", "Drama", "Romance", "Animation", "Comedy"]
          .map((g) => `<button class="chip" data-cgenre="${g}">${g}</button>`)
          .join("")}
      </div>
      <div class="section" id="collection-grid">${renderSkeletonGrid(12)}</div>
    </div>
  `;

  const gridEl = document.getElementById("collection-grid");
  async function load(genre = "") {
    gridEl.innerHTML = renderSkeletonGrid(12);
    try {
      const res = await api.listMovies({ sort: config.sort, genre, limit: 36 });
      if (!res.movies.length) {
        gridEl.innerHTML = `<div class="empty-state"><h3>No movies found in this category</h3></div>`;
        return;
      }
      gridEl.innerHTML = `<div class="movies-grid">${res.movies
        .map((m, idx) => renderMovieCard(m, { showReason: false, rank: idx + 1 }))
        .join("")}</div>`;
    } catch (err) {
      gridEl.innerHTML = `<div class="empty-state"><h3>Error</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  }

  document.querySelectorAll("#collection-genre-bar .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll("#collection-genre-bar .chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      load(chip.getAttribute("data-cgenre"));
    });
  });

  await load("");
}

export async function renderGenresPage(root, selectedGenre = "") {
  const decodedGenre = selectedGenre ? decodeURIComponent(selectedGenre) : "";

  root.innerHTML = `
    <div class="page-hero-banner">
      <div class="container">
        <h1>${decodedGenre ? `${escapeHtml(decodedGenre)} Movies` : "Browse by Genre"}</h1>
        <p>Explore CineMatch's curated collections across every cinematic genre.</p>
      </div>
    </div>
    <div class="container">
      <div class="section">
        <div id="genres-tiles-wrap" class="genre-grid"></div>
      </div>
      <div class="section">
        <div class="section-header">
          <h2 class="section-title" id="genre-movies-heading">${decodedGenre ? `${escapeHtml(decodedGenre)} Collection` : "All Featured Titles"}</h2>
        </div>
        <div id="genre-movies-grid">${renderSkeletonGrid(8)}</div>
      </div>
    </div>
  `;

  try {
    const [homeFeed, moviesRes] = await Promise.all([
      api.getHomeFeed(),
      api.listMovies({ genre: decodedGenre, sort: "top_rated", limit: 60 }),
    ]);

    const tilesWrap = document.getElementById("genres-tiles-wrap");
    if (tilesWrap) {
      tilesWrap.innerHTML = (homeFeed.genres || [])
        .map(
          (g) => `
        <a href="/genres/${encodeURIComponent(g.name)}" data-nav="/genres/${encodeURIComponent(g.name)}"
           class="genre-tile" style="${decodedGenre.toLowerCase() === g.name.toLowerCase() ? "border-color:#8b5cf6;box-shadow:0 0 24px rgba(139,92,246,0.35);" : ""}">
          <h3>${escapeHtml(g.name)}</h3>
          <p>${g.count} movies</p>
        </a>`
        )
        .join("");
    }

    const moviesGrid = document.getElementById("genre-movies-grid");
    if (!moviesRes.movies.length) {
      moviesGrid.innerHTML = `<div class="empty-state"><h3>No movies found for "${escapeHtml(decodedGenre)}"</h3><a href="/genres" data-nav="/genres" class="btn btn-primary">View All Genres</a></div>`;
    } else {
      moviesGrid.innerHTML = `<div class="movies-grid">${moviesRes.movies
        .map((m) => renderMovieCard(m, { showReason: false }))
        .join("")}</div>`;
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

export async function renderMovieDetailsPage(root, movieId) {
  root.innerHTML = `<div class="container" style="padding-top:40px;">${renderSkeletonGrid(4)}</div>`;
  try {
    const data = await api.getMovieDetails(movieId);
    const m = data.movie;
    const similar = data.similar_movies || [];
    let reviews = data.reviews || [];
    let selectedRating = m.user_rating || 0;

    const backdrop = escapeHtml(m.backdrop_url || m.fallback_backdrop_url);
    const fallbackBackdrop = escapeHtml(m.fallback_backdrop_url);
    const poster = escapeHtml(m.poster_url || m.fallback_poster_url);
    const fallbackPoster = escapeHtml(m.fallback_poster_url);

    root.innerHTML = `
      <section class="details-hero">
        <img class="details-backdrop" src="${backdrop}" alt="${escapeHtml(m.title)}" onerror="this.onerror=null;this.src='${fallbackBackdrop}'" />
        <div class="details-overlay"></div>
        <div class="container details-grid">
          <div class="details-poster">
            <img src="${poster}" alt="${escapeHtml(m.title)} poster" onerror="this.onerror=null;this.src='${fallbackPoster}'" />
          </div>
          <div class="details-info">
            <h1>${escapeHtml(m.title)} <span style="font-weight:500;color:#94a3b8;font-size:0.62em;">(${m.release_year})</span></h1>
            ${m.tagline ? `<p class="details-tagline">"${escapeHtml(m.tagline)}"</p>` : ""}
            <div class="details-facts">
              <span class="rating-badge">&#9733; ${Number(m.imdb_rating).toFixed(1)} / 10 IMDb</span>
              ${
                m.community_rating_avg
                  ? `<span class="fact-pill">&#9733; ${m.community_rating_avg}/5 CineMatch (${m.community_rating_count})</span>`
                  : ""
              }
              <span class="fact-pill">${m.runtime} min</span>
              <span class="fact-pill">${escapeHtml(m.language)}</span>
              ${(m.genres || []).map((g) => `<a href="/genres/${encodeURIComponent(g)}" data-nav="/genres/${encodeURIComponent(g)}" class="genre-tag">${escapeHtml(g)}</a>`).join("")}
            </div>
            <p class="details-overview">${escapeHtml(m.overview)}</p>

            <div style="margin-bottom:18px;">
              <div style="font-size:0.85rem;color:#94a3b8;margin-bottom:6px;">
                <strong style="color:#f8fafc;">Director:</strong>
                <span class="cast-chip" data-search-term="${escapeHtml(m.director)}" style="margin-left:6px;">${escapeHtml(m.director)}</span>
              </div>
              <div style="font-size:0.85rem;color:#94a3b8;margin-top:10px;"><strong style="color:#f8fafc;">Top Cast:</strong></div>
              <div class="cast-grid">
                ${(m.cast_members || [])
                  .map((actor) => `<span class="cast-chip" data-search-term="${escapeHtml(actor)}">${escapeHtml(actor)}</span>`)
                  .join("")}
              </div>
            </div>

            <div class="hero-actions" style="margin-top:22px;">
              <button id="details-trailer-btn" class="btn btn-primary">&#9654; Watch Trailer</button>
              <button id="details-watchlist-btn" class="btn btn-glass" data-watchlist-toggle="${m.id}">
                ${m.in_watchlist ? "&#10003; In Watchlist" : "+ Add to Watchlist"}
              </button>
            </div>
          </div>
        </div>
      </section>

      <div class="container">
        <!-- Inline Trailer Preview -->
        <section class="section">
          <div class="section-header">
            <div>
              <h2 class="section-title">Trailer &amp; Spotlight</h2>
              <p class="section-subtitle">Official preview for ${escapeHtml(m.title)}</p>
            </div>
          </div>
          <div class="glass-panel" style="padding:14px;">
            <div class="trailer-embed-wrap" style="border-radius:12px;overflow:hidden;">
              ${
                m.trailer_key
                  ? `<iframe src="https://www.youtube.com/embed/${encodeURIComponent(m.trailer_key)}?rel=0" title="${escapeHtml(m.title)} Trailer" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>`
                  : `<div style="display:grid;place-items:center;height:100%;color:#94a3b8;">Trailer key unavailable.</div>`
              }
            </div>
          </div>
        </section>

        <!-- Rate & Review Section -->
        <section class="section">
          <div class="section-header">
            <div>
              <h2 class="section-title">Ratings &amp; Reviews</h2>
              <p class="section-subtitle">Your rating immediately improves Collaborative Filtering recommendations</p>
            </div>
          </div>
          <div class="glass-panel">
            ${
              state.user
                ? `
              <form id="review-form">
                <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;margin-bottom:12px;">
                  <div>
                    <span style="font-size:0.9rem;color:#cbd5e1;font-weight:600;">Your Rating:</span>
                    <div class="star-picker" id="star-picker" style="margin-left:10px;">
                      ${[1, 2, 3, 4, 5]
                        .map(
                          (s) =>
                            `<button type="button" class="star-btn ${selectedRating >= s ? "active" : ""}" data-star="${s}" aria-label="Rate ${s} stars">&#9733;</button>`
                        )
                        .join("")}
                      <span id="star-label" style="margin-left:8px;font-size:0.86rem;color:#facc15;font-weight:700;">${selectedRating ? `${selectedRating} / 5` : "Select stars"}</span>
                    </div>
                  </div>
                </div>
                <textarea id="review-text" class="input-field" rows="3" placeholder="Share what you loved (or didn't) about ${escapeHtml(m.title)}...">${escapeHtml(m.user_review?.review_text || "")}</textarea>
                <div style="display:flex;gap:10px;margin-top:12px;">
                  <button type="submit" class="btn btn-primary btn-sm">${m.user_review ? "Update Review" : "Submit Rating & Review"}</button>
                  ${m.user_review ? `<button type="button" id="delete-review-btn" class="btn btn-outline btn-sm">Delete Review</button>` : ""}
                </div>
              </form>`
                : `
              <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;">
                <p style="margin:0;color:#cbd5e1;">Sign in to rate ${escapeHtml(m.title)} and get personalized recommendations.</p>
                <a href="/login" data-nav="/login" class="btn btn-primary btn-sm">Sign In to Rate</a>
              </div>`
            }
            <div id="reviews-list" style="margin-top:20px;"></div>
          </div>
        </section>

        <!-- Similar Movies (TF-IDF Cosine Similarity) -->
        <section class="section">
          <div class="section-header">
            <div>
              <h2 class="section-title">Similar Movies</h2>
              <p class="section-subtitle">Computed via TF-IDF Vectorization &amp; Cosine Similarity on genres, plot, cast, and director</p>
            </div>
          </div>
          <div class="movies-grid">
            ${similar.map((sm) => renderMovieCard(sm, { showReason: true })).join("")}
          </div>
        </section>
      </div>
    `;

    function renderReviewsList() {
      const listEl = document.getElementById("reviews-list");
      if (!listEl) return;
      if (!reviews.length) {
        listEl.innerHTML = `<p style="color:#94a3b8;font-size:0.9rem;margin:0;">No community reviews yet. Be the first to review!</p>`;
        return;
      }
      listEl.innerHTML = reviews
        .map(
          (r) => `
        <div class="review-card">
          <div class="review-card-header">
            <div style="display:flex;align-items:center;gap:10px;">
              <span class="avatar-circle" style="background:${escapeHtml(r.avatar_color || "#7c3aed")}">${escapeHtml((r.username || "U").slice(0, 1).toUpperCase())}</span>
              <div>
                <strong style="font-size:0.92rem;">${escapeHtml(r.full_name || r.username)}</strong>
                <span style="color:#64748b;font-size:0.8rem;margin-left:6px;">@${escapeHtml(r.username)}</span>
              </div>
            </div>
            <span class="rating-badge">&#9733; ${Number(r.rating).toFixed(1)} / 5</span>
          </div>
          <p style="margin:0;color:#cbd5e1;font-size:0.92rem;">${escapeHtml(r.review_text || "Rated without written review.")}</p>
        </div>`
        )
        .join("");
    }
    renderReviewsList();

    document.getElementById("details-trailer-btn")?.addEventListener("click", () => openTrailerModal(m));
    root.querySelectorAll("[data-search-term]").forEach((chip) => {
      chip.addEventListener("click", () => {
        navigate(`/discover?q=${encodeURIComponent(chip.getAttribute("data-search-term"))}`);
      });
    });

    // Star picker & Review submission
    const starBtns = document.querySelectorAll("#star-picker .star-btn");
    const starLabel = document.getElementById("star-label");
    starBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedRating = Number(btn.getAttribute("data-star"));
        starBtns.forEach((b) => {
          b.classList.toggle("active", Number(b.getAttribute("data-star")) <= selectedRating);
        });
        if (starLabel) starLabel.textContent = `${selectedRating} / 5`;
      });
    });

    document.getElementById("review-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!selectedRating || selectedRating < 0.5) {
        showToast("Please select a star rating from 1 to 5.", "error");
        return;
      }
      const reviewText = document.getElementById("review-text").value;
      try {
        const res = await api.submitReview(m.id, { rating: selectedRating, review_text: reviewText });
        reviews = res.reviews;
        renderReviewsList();
        showToast("Rating & review saved! Recommendations updated.");
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    document.getElementById("delete-review-btn")?.addEventListener("click", async () => {
      try {
        await api.deleteReview(m.id);
        showToast("Review deleted.");
        renderMovieDetailsPage(root, movieId);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  } catch (err) {
    root.innerHTML = `<div class="container"><div class="empty-state"><h3>Movie not found</h3><p>${escapeHtml(err.message)}</p><a href="/discover" data-nav="/discover" class="btn btn-primary">Back to Discover</a></div></div>`;
  }
}

export async function renderWatchlistPage(root) {
  root.innerHTML = `
    <div class="page-hero-banner">
      <div class="container">
        <h1>My Watchlist</h1>
        <p>Movies you've saved to watch next — synced with your recommendation profile.</p>
      </div>
    </div>
    <div class="container" id="watchlist-body" style="margin-top:24px;">${renderSkeletonGrid(6)}</div>
  `;

  const body = document.getElementById("watchlist-body");
  if (!state.user) {
    body.innerHTML = `
      <div class="empty-state">
        <h3>Sign in to access your Watchlist</h3>
        <p>Save movies across sessions and unlock personalized Hybrid AI recommendations.</p>
        <div style="display:flex;gap:12px;justify-content:center;flex-wrap:wrap;">
          <a href="/login" data-nav="/login" class="btn btn-primary">Sign In</a>
          <a href="/register" data-nav="/register" class="btn btn-glass">Create Account</a>
        </div>
      </div>`;
    return;
  }

  try {
    const res = await api.getWatchlist();
    if (!res.movies.length) {
      body.innerHTML = `
        <div class="empty-state">
          <h3>Your Watchlist is empty</h3>
          <p>Tap the + button on any movie card to save it here.</p>
          <a href="/discover" data-nav="/discover" class="btn btn-primary">Explore Movies</a>
        </div>`;
      return;
    }
    const totalHours = (res.movies.reduce((acc, m) => acc + (m.runtime || 120), 0) / 60).toFixed(1);
    body.innerHTML = `
      <p style="color:#94a3b8;margin-bottom:18px;">${res.total} saved titles • ~${totalHours} hours of cinema</p>
      <div class="movies-grid">${res.movies
        .map((m) => renderMovieCard(m, { showReason: false }))
        .join("")}</div>`;
  } catch (err) {
    body.innerHTML = `<div class="empty-state"><h3>Could not load watchlist</h3><p>${escapeHtml(err.message)}</p></div>`;
  }
}

export async function renderProfilePage(root) {
  if (!state.user) {
    navigate("/login");
    return;
  }

  root.innerHTML = `<div class="container" style="padding-top:40px;">${renderSkeletonGrid(4)}</div>`;

  try {
    const [me, allMoviesRes] = await Promise.all([
      api.getMe(),
      api.listMovies({ sort: "top_rated", limit: 60 }),
    ]);
    const user = me.user;
    const allMovies = allMoviesRes.movies || [];
    let selectedGenres = new Set(user.favourite_genres || []);
    let selectedFavMovies = new Set(user.favourite_movies || []);

    root.innerHTML = `
      <div class="page-hero-banner">
        <div class="container">
          <h1>Your Cinema Profile</h1>
          <p>Customize your favourite genres and films to steer CineMatch's TF-IDF &amp; Collaborative engines.</p>
        </div>
      </div>

      <div class="container profile-layout">
        <!-- Left column: profile card + stats -->
        <div class="glass-panel">
          <div style="display:flex;align-items:center;gap:14px;margin-bottom:16px;">
            <div class="avatar-circle" style="width:56px;height:56px;font-size:1.4rem;background:${escapeHtml(user.avatar_color || "#7c3aed")}">
              ${escapeHtml((user.full_name || user.username).slice(0, 1).toUpperCase())}
            </div>
            <div>
              <h2 style="margin:0;font-size:1.25rem;">${escapeHtml(user.full_name || user.username)}</h2>
              <p style="margin:2px 0 0;color:#94a3b8;font-size:0.86rem;">@${escapeHtml(user.username)} • ${escapeHtml(user.email)}</p>
            </div>
          </div>

          <div class="stat-grid">
            <div class="stat-box"><strong>${me.stats.watchlist_count}</strong><span>Watchlist</span></div>
            <div class="stat-box"><strong>${me.stats.ratings_count}</strong><span>Rated Films</span></div>
            <div class="stat-box"><strong>${me.stats.favourite_genres_count}</strong><span>Fav Genres</span></div>
            <div class="stat-box"><strong>${me.stats.favourite_movies_count}</strong><span>Fav Movies</span></div>
          </div>

          <form id="profile-bio-form" style="margin-top:20px;">
            <div class="form-field">
              <label for="p-fullname">Display Name</label>
              <input id="p-fullname" class="input-field" type="text" value="${escapeHtml(user.full_name)}" />
            </div>
            <div class="form-field">
              <label for="p-bio">Cinema Bio</label>
              <textarea id="p-bio" class="input-field" rows="3">${escapeHtml(user.bio)}</textarea>
            </div>
            <button type="submit" class="btn btn-primary btn-sm" style="width:100%;">Save Profile Details</button>
          </form>
        </div>

        <!-- Right column: genre & movie preferences + personalized feed -->
        <div style="display:flex;flex-direction:column;gap:24px;">
          <div class="glass-panel">
            <h3 style="margin:0 0 6px;">Favourite Genres</h3>
            <p style="margin:0 0 14px;color:#94a3b8;font-size:0.88rem;">Select genres you love to boost Content-Based TF-IDF matching.</p>
            <div class="mood-bar" id="profile-genre-chips">
              ${ALL_GENRES.map(
                (g) => `<button type="button" class="chip ${selectedGenres.has(g) ? "active" : ""}" data-pgenre="${g}">${g}</button>`
              ).join("")}
            </div>

            <h3 style="margin:24px 0 6px;">Favourite Movies</h3>
            <p style="margin:0 0 12px;color:#94a3b8;font-size:0.88rem;">Choose up to 8 all-time favourites (drives "Because you liked..." recommendations).</p>
            <div style="display:flex;flex-wrap:wrap;gap:8px;max-height:190px;overflow-y:auto;padding:4px 0;" id="profile-favmovie-chips">
              ${allMovies
                .map(
                  (m) =>
                    `<button type="button" class="chip ${selectedFavMovies.has(m.id) ? "active" : ""}" data-pmovie="${m.id}">${escapeHtml(m.title)} (${m.release_year})</button>`
                )
                .join("")}
            </div>
            <div style="margin-top:16px;">
              <button id="save-prefs-btn" class="btn btn-primary btn-sm">Save Taste Preferences &amp; Refresh AI</button>
            </div>
          </div>

          <div class="glass-panel">
            <div class="section-header" style="margin-bottom:14px;">
              <div>
                <h3 style="margin:0;">Personalized AI Recommendations</h3>
                <p style="margin:2px 0 0;color:#94a3b8;font-size:0.85rem;">Live Hybrid recommendations tailored to your profile</p>
              </div>
            </div>
            <div id="profile-recs-grid">${renderSkeletonGrid(4)}</div>
          </div>

          <div class="glass-panel">
            <h3 style="margin:0 0 12px;">Your Ratings &amp; Reviews (${me.reviews.length})</h3>
            ${
              me.reviews.length
                ? me.reviews
                    .map(
                      (r) => `
                  <div class="review-card" style="display:flex;justify-content:space-between;align-items:center;gap:12px;">
                    <div>
                      <a href="/movie/${r.movie_id}" data-nav="/movie/${r.movie_id}" style="font-weight:700;color:#c4b5fd;">${escapeHtml(r.title)} (${r.release_year})</a>
                      <p style="margin:4px 0 0;color:#cbd5e1;font-size:0.86rem;">${escapeHtml(r.review_text || "Star rating only")}</p>
                    </div>
                    <span class="rating-badge">&#9733; ${Number(r.rating).toFixed(1)}</span>
                  </div>`
                    )
                    .join("")
                : `<p style="color:#94a3b8;margin:0;">You haven't rated any movies yet. Open any movie page to rate it!</p>`
            }
          </div>
        </div>
      </div>
    `;

    async function loadProfileRecs() {
      const el = document.getElementById("profile-recs-grid");
      if (!el) return;
      el.innerHTML = renderSkeletonGrid(4);
      const recs = await api.getRecommendations({ mode: "hybrid", limit: 4 });
      el.innerHTML = `<div class="movies-grid">${recs.recommendations
        .map((m) => renderMovieCard(m, { showReason: true }))
        .join("")}</div>`;
    }

    await loadProfileRecs();

    document.querySelectorAll("#profile-genre-chips .chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        const g = chip.getAttribute("data-pgenre");
        if (selectedGenres.has(g)) selectedGenres.delete(g);
        else selectedGenres.add(g);
        chip.classList.toggle("active");
      });
    });

    document.querySelectorAll("#profile-favmovie-chips .chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        const id = Number(chip.getAttribute("data-pmovie"));
        if (selectedFavMovies.has(id)) {
          selectedFavMovies.delete(id);
          chip.classList.remove("active");
        } else {
          if (selectedFavMovies.size >= 8) {
            showToast("You can select up to 8 favourite movies.", "error");
            return;
          }
          selectedFavMovies.add(id);
          chip.classList.add("active");
        }
      });
    });

    document.getElementById("save-prefs-btn")?.addEventListener("click", async () => {
      try {
        const res = await api.updateProfile({
          favourite_genres: Array.from(selectedGenres),
          favourite_movies: Array.from(selectedFavMovies),
        });
        state.user = res.user;
        showToast("Taste profile saved! Recalculating recommendations...");
        await loadProfileRecs();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    document.getElementById("profile-bio-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await api.updateProfile({
          full_name: document.getElementById("p-fullname").value,
          bio: document.getElementById("p-bio").value,
        });
        state.user = res.user;
        renderNavbar();
        showToast("Profile updated.");
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  } catch (err) {
    root.innerHTML = `<div class="container"><div class="empty-state"><h3>Unable to load profile</h3><p>${escapeHtml(err.message)}</p></div></div>`;
  }
}

export function renderAuthPage(root, mode = "login") {
  const isRegister = mode === "register";
  root.innerHTML = `
    <div class="auth-wrapper">
      <div class="auth-card">
        <h1>${isRegister ? "Create Account" : "Welcome Back"}</h1>
        <p style="margin:0 0 22px;color:#94a3b8;font-size:0.92rem;">
          ${
            isRegister
              ? "Join CineMatch for personalized TF-IDF & Collaborative movie recommendations."
              : "Sign in to access your Watchlist, Ratings, and Hybrid AI picks."
          }
        </p>
        <div id="auth-error" class="form-error hidden"></div>
        <form id="auth-form">
          ${
            isRegister
              ? `
            <div class="form-field">
              <label for="auth-fullname">Full Name</label>
              <input id="auth-fullname" class="input-field" type="text" placeholder="Alex Rivera" />
            </div>
            <div class="form-field">
              <label for="auth-username">Username</label>
              <input id="auth-username" class="input-field" type="text" required minlength="3" placeholder="alex_cinema" />
            </div>
            <div class="form-field">
              <label for="auth-email">Email Address</label>
              <input id="auth-email" class="input-field" type="email" required placeholder="you@example.com" />
            </div>`
              : `
            <div class="form-field">
              <label for="auth-identifier">Email or Username</label>
              <input id="auth-identifier" class="input-field" type="text" required placeholder="demo@cinematch.ai or alex_cinema" />
            </div>`
          }
          <div class="form-field">
            <label for="auth-password">Password</label>
            <input id="auth-password" class="input-field" type="password" required minlength="6" placeholder="••••••••" />
          </div>
          <button type="submit" class="btn btn-primary" style="width:100%;margin-top:6px;">
            ${isRegister ? "Create CineMatch Account" : "Sign In"}
          </button>
        </form>

        ${
          !isRegister
            ? `
          <div style="margin-top:16px;padding-top:16px;border-top:1px solid rgba(148,163,184,0.16);text-align:center;">
            <button id="demo-login-btn" type="button" class="btn btn-glass btn-sm" style="width:100%;">
              Quick Demo Sign-In (alex_cinema)
            </button>
          </div>`
            : ""
        }

        <p style="text-align:center;margin:20px 0 0;font-size:0.88rem;color:#94a3b8;">
          ${
            isRegister
              ? `Already have an account? <a href="/login" data-nav="/login" style="color:#c4b5fd;font-weight:600;">Sign In</a>`
              : `New to CineMatch? <a href="/register" data-nav="/register" style="color:#c4b5fd;font-weight:600;">Create an account</a>`
          }
        </p>
      </div>
    </div>
  `;

  const errBox = document.getElementById("auth-error");
  const showErr = (msg) => {
    errBox.textContent = msg;
    errBox.classList.remove("hidden");
  };

  async function completeLogin(token, user) {
    setSession(token, user);
    await refreshAuthSession();
    renderNavbar();
    showToast(`Welcome, ${user.full_name || user.username}!`);
    navigate("/profile");
  }

  document.getElementById("auth-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    errBox.classList.add("hidden");
    try {
      const password = document.getElementById("auth-password").value;
      if (isRegister) {
        const res = await api.register({
          full_name: document.getElementById("auth-fullname").value,
          username: document.getElementById("auth-username").value,
          email: document.getElementById("auth-email").value,
          password,
        });
        await completeLogin(res.access_token, res.user);
      } else {
        const res = await api.login({
          identifier: document.getElementById("auth-identifier").value,
          password,
        });
        await completeLogin(res.access_token, res.user);
      }
    } catch (err) {
      showErr(err.message);
    }
  });

  document.getElementById("demo-login-btn")?.addEventListener("click", async () => {
    try {
      const res = await api.login({
        identifier: "demo@cinematch.ai",
        password: "cinematch123",
      });
      await completeLogin(res.access_token, res.user);
    } catch (err) {
      showErr(err.message);
    }
  });
}

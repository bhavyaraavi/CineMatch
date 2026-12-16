import { api, clearSession } from "./api.js";
import { navigate, showToast, state } from "./state.js";

export function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function renderSkeletonGrid(count = 8) {
  return `<div class="skeleton-grid">${Array.from({ length: count })
    .map(() => `<div class="skeleton-card"></div>`)
    .join("")}</div>`;
}

export function openTrailerModal(movie) {
  const modal = document.getElementById("trailer-modal");
  const titleEl = document.getElementById("trailer-modal-title");
  const wrap = document.getElementById("trailer-embed-wrap");
  if (!modal || !titleEl || !wrap) return;

  titleEl.textContent = `${movie.title} (${movie.release_year}) — Official Trailer`;
  if (movie.trailer_key) {
    wrap.innerHTML = `
      <iframe
        src="https://www.youtube.com/embed/${encodeURIComponent(movie.trailer_key)}?autoplay=1&rel=0"
        title="${escapeHtml(movie.title)} Trailer"
        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
        allowfullscreen
      ></iframe>`;
  } else {
    wrap.innerHTML = `
      <div style="display:grid;place-items:center;height:100%;padding:24px;text-align:center;">
        <div>
          <p style="color:#cbd5e1;margin-bottom:14px;">Trailer preview unavailable offline.</p>
          <a class="btn btn-primary" target="_blank" rel="noopener" href="https://www.youtube.com/results?search_query=${encodeURIComponent(movie.title + " official trailer")}">
            Search Trailer on YouTube
          </a>
        </div>
      </div>`;
  }
  modal.classList.remove("hidden");
}

export function closeTrailerModal() {
  const modal = document.getElementById("trailer-modal");
  const wrap = document.getElementById("trailer-embed-wrap");
  if (modal) modal.classList.add("hidden");
  if (wrap) wrap.innerHTML = "";
}

export function renderMovieCard(movie, options = {}) {
  const { showReason = true, rank = null } = options;
  const inWatchlist = state.watchlistIds.has(movie.id) || Boolean(movie.in_watchlist);
  const genres = (movie.genres || []).slice(0, 2);
  const poster = escapeHtml(movie.poster_url || `/api/art/poster/${movie.id}.svg`);
  const fallbackPoster = escapeHtml(movie.fallback_poster_url || `/api/art/poster/${movie.id}.svg`);

  const topRightBadge = rank
    ? `<span class="card-rank-pill">#${rank}</span>`
    : movie.match_percent
    ? `<span class="card-match-pill">${movie.match_percent}% Match</span>`
    : "";

  const reasonHtml =
    showReason && movie.reason
      ? `<div class="movie-card-reason" title="${escapeHtml(movie.reason)}">${escapeHtml(movie.reason)}</div>`
      : "";

  return `
    <article class="movie-card" data-movie-id="${movie.id}">
      <div class="movie-poster-wrap">
        <img
          class="movie-poster-img"
          src="${poster}"
          alt="${escapeHtml(movie.title)} poster"
          loading="lazy"
          onerror="this.onerror=null;this.src='${fallbackPoster}'"
        />
        <div class="card-top-badges">
          <span class="card-rating-pill">&#9733; ${Number(movie.imdb_rating).toFixed(1)}</span>
          ${topRightBadge}
        </div>
        <button
          class="card-watchlist-btn ${inWatchlist ? "saved" : ""}"
          data-watchlist-toggle="${movie.id}"
          title="${inWatchlist ? "Remove from Watchlist" : "Add to Watchlist"}"
          aria-label="${inWatchlist ? "Remove from Watchlist" : "Add to Watchlist"}"
        >
          ${inWatchlist ? "&#10003;" : "+"}
        </button>
      </div>
      <div class="movie-card-body">
        <h3 class="movie-card-title">${escapeHtml(movie.title)}</h3>
        <div class="movie-card-meta">
          <span>${movie.release_year}</span>
          <span>${movie.runtime} min</span>
        </div>
        <div class="movie-card-genres">
          ${genres.map((g) => `<span class="genre-tag">${escapeHtml(g)}</span>`).join("")}
        </div>
        ${reasonHtml}
      </div>
    </article>
  `;
}

export function renderNavbar() {
  const nav = document.getElementById("navbar");
  if (!nav) return;
  const path = window.location.pathname;
  const navItems = [
    { href: "/", label: "Home" },
    { href: "/discover", label: "Discover" },
    { href: "/genres", label: "Genres" },
    { href: "/trending", label: "Trending" },
    { href: "/popular", label: "Popular" },
    { href: "/top-rated", label: "Top Rated" },
    { href: "/watchlist", label: "Watchlist" },
  ];

  const isActive = (href) => {
    if (href === "/") return path === "/";
    return path.startsWith(href);
  };

  const user = state.user;
  const initials = user
    ? escapeHtml((user.full_name || user.username || "U").slice(0, 1).toUpperCase())
    : "";

  const authControl = user
    ? `
      <a href="/profile" data-nav="/profile" class="user-pill" title="View Profile">
        <span class="avatar-circle" style="background:${escapeHtml(user.avatar_color || "#7c3aed")}">${initials}</span>
        <span style="font-size:0.86rem;font-weight:600;">${escapeHtml(user.username)}</span>
      </a>
      <button id="logout-btn" class="btn btn-outline btn-sm">Logout</button>
    `
    : `
      <a href="/login" data-nav="/login" class="btn btn-primary btn-sm">Login</a>
    `;

  nav.innerHTML = `
    <div class="nav-inner">
      <a href="/" data-nav="/" class="brand-logo">
        <span class="brand-mark">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
            <polygon points="5 3 19 12 5 21 5 3"></polygon>
          </svg>
        </span>
        <span>Cine<span class="brand-text-accent">Match</span></span>
      </a>

      <nav class="nav-links" aria-label="Primary">
        ${navItems
          .map(
            (item) => `
          <a href="${item.href}" data-nav="${item.href}" class="nav-link ${isActive(item.href) ? "active" : ""}">
            ${item.label}
          </a>`
          )
          .join("")}
      </nav>

      <div class="nav-actions">
        <div class="nav-search-wrap">
          <span class="nav-search-icon">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
              <circle cx="11" cy="11" r="8"></circle>
              <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
            </svg>
          </span>
          <input id="nav-search-input" class="nav-search-input" type="search" placeholder="Search movies, cast..." autocomplete="off" />
          <div id="nav-search-dropdown" class="search-dropdown hidden"></div>
        </div>
        ${authControl}
        <button id="mobile-menu-btn" class="mobile-toggle" aria-label="Toggle menu">&#9776;</button>
      </div>
    </div>
    <div id="mobile-drawer" class="mobile-drawer">
      ${navItems
        .map(
          (item) => `
        <a href="${item.href}" data-nav="${item.href}" class="nav-link ${isActive(item.href) ? "active" : ""}">
          ${item.label}
        </a>`
        )
        .join("")}
      ${
        user
          ? `<a href="/profile" data-nav="/profile" class="nav-link">Profile (${escapeHtml(user.username)})</a>`
          : `<a href="/login" data-nav="/login" class="nav-link">Login / Register</a>`
      }
    </div>
  `;

  // Wire navbar search live suggestions
  const searchInput = document.getElementById("nav-search-input");
  const dropdown = document.getElementById("nav-search-dropdown");
  let debounceTimer = null;

  if (searchInput && dropdown) {
    searchInput.addEventListener("input", () => {
      const q = searchInput.value.trim();
      clearTimeout(debounceTimer);
      if (q.length < 2) {
        dropdown.classList.add("hidden");
        dropdown.innerHTML = "";
        return;
      }
      debounceTimer = setTimeout(async () => {
        try {
          const res = await api.listMovies({ q, limit: 6 });
          if (!res.movies.length) {
            dropdown.innerHTML = `<div style="padding:12px;color:#94a3b8;font-size:0.86rem;">No movies found for "${escapeHtml(q)}"</div>`;
          } else {
            dropdown.innerHTML = res.movies
              .map(
                (m) => `
              <div class="search-result-item" data-movie-id="${m.id}">
                <img class="search-result-thumb" src="${escapeHtml(m.poster_url)}" alt="${escapeHtml(m.title)}" onerror="this.onerror=null;this.src='${escapeHtml(m.fallback_poster_url)}'" />
                <div class="search-result-meta">
                  <h4>${escapeHtml(m.title)}</h4>
                  <p>${m.release_year} • &#9733; ${Number(m.imdb_rating).toFixed(1)} • ${escapeHtml((m.genres || []).slice(0, 2).join(", "))}</p>
                </div>
              </div>`
              )
              .join("");
          }
          dropdown.classList.remove("hidden");
        } catch {
          dropdown.classList.add("hidden");
        }
      }, 220);
    });

    searchInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        const q = searchInput.value.trim();
        dropdown.classList.add("hidden");
        navigate(q ? `/discover?q=${encodeURIComponent(q)}` : "/discover");
      }
    });

    document.addEventListener("click", (e) => {
      if (!e.target.closest(".nav-search-wrap")) {
        dropdown.classList.add("hidden");
      }
    });
  }

  const mobileBtn = document.getElementById("mobile-menu-btn");
  const drawer = document.getElementById("mobile-drawer");
  if (mobileBtn && drawer) {
    mobileBtn.addEventListener("click", () => drawer.classList.toggle("open"));
  }

  const logoutBtn = document.getElementById("logout-btn");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", () => {
      clearSession();
      state.user = null;
      state.watchlistIds = new Set();
      showToast("Signed out of CineMatch.");
      renderNavbar();
      navigate("/");
    });
  }
}

export function renderFooter() {
  const footer = document.getElementById("footer");
  if (!footer) return;
  footer.innerHTML = `
    <div class="footer-inner">
      <div>
        <strong style="color:#f8fafc;">CineMatch</strong> – Discover Your Next Favourite Movie.
        <span style="margin-left:8px;color:#64748b;">Powered by TF-IDF Cosine Similarity & Collaborative Filtering</span>
      </div>
      <div class="footer-links">
        <a href="/discover" data-nav="/discover">Discover</a>
        <a href="/trending" data-nav="/trending">Trending</a>
        <a href="/genres" data-nav="/genres">Genres</a>
        <a href="/watchlist" data-nav="/watchlist">Watchlist</a>
        <a href="/profile" data-nav="/profile">Profile</a>
      </div>
    </div>
  `;
}

export function renderHeroBanner(heroMovies, container) {
  if (!heroMovies || !heroMovies.length || !container) return;
  if (state.heroIndex >= heroMovies.length) state.heroIndex = 0;

  const paint = () => {
    const movie = heroMovies[state.heroIndex];
    const inWatchlist = state.watchlistIds.has(movie.id) || Boolean(movie.in_watchlist);
    const backdrop = escapeHtml(movie.backdrop_url || `/api/art/backdrop/${movie.id}.svg`);
    const fallbackBackdrop = escapeHtml(movie.fallback_backdrop_url || `/api/art/backdrop/${movie.id}.svg`);
    const poster = escapeHtml(movie.poster_url || `/api/art/poster/${movie.id}.svg`);
    const fallbackPoster = escapeHtml(movie.fallback_poster_url || `/api/art/poster/${movie.id}.svg`);

    container.innerHTML = `
      <section class="hero-section">
        <img class="hero-backdrop" src="${backdrop}" alt="${escapeHtml(movie.title)} backdrop" onerror="this.onerror=null;this.src='${fallbackBackdrop}'" />
        <div class="hero-overlay"></div>
        <div class="hero-content">
          <div>
            <div class="hero-kicker">Featured Spotlight • ${escapeHtml((movie.genres || [])[0] || "Cinema")}</div>
            <h1 class="hero-title">${escapeHtml(movie.title)}</h1>
            ${movie.tagline ? `<p class="hero-tagline">"${escapeHtml(movie.tagline)}"</p>` : ""}
            <div class="hero-meta">
              <span class="rating-badge">&#9733; ${Number(movie.imdb_rating).toFixed(1)} IMDb</span>
              <span>${movie.release_year}</span>
              <span>•</span>
              <span>${movie.runtime} min</span>
              <span>•</span>
              <span>${escapeHtml(movie.language)}</span>
              <span>•</span>
              <span>Dir. ${escapeHtml(movie.director)}</span>
            </div>
            <p class="hero-overview">${escapeHtml(movie.overview)}</p>
            <div class="hero-actions">
              <button id="hero-trailer-btn" class="btn btn-primary">&#9654; Watch Trailer</button>
              <a href="/movie/${movie.id}" data-nav="/movie/${movie.id}" class="btn btn-glass">View Details</a>
              <button class="btn btn-outline" data-watchlist-toggle="${movie.id}">
                ${inWatchlist ? "&#10003; In Watchlist" : "+ Add to Watchlist"}
              </button>
            </div>
          </div>
          <div class="hero-poster-preview" data-movie-id="${movie.id}">
            <img src="${poster}" alt="${escapeHtml(movie.title)}" onerror="this.onerror=null;this.src='${fallbackPoster}'" />
          </div>
        </div>
      </section>
      <div class="hero-dots">
        ${heroMovies
          .map(
            (m, i) => `
          <button class="hero-dot ${i === state.heroIndex ? "active" : ""}" data-hero-dot="${i}" aria-label="Show ${escapeHtml(m.title)}"></button>`
          )
          .join("")}
      </div>
    `;

    const trailerBtn = document.getElementById("hero-trailer-btn");
    if (trailerBtn) {
      trailerBtn.addEventListener("click", () => openTrailerModal(movie));
    }
    container.querySelectorAll("[data-hero-dot]").forEach((dot) => {
      dot.addEventListener("click", () => {
        state.heroIndex = Number(dot.getAttribute("data-hero-dot"));
        paint();
      });
    });
  };

  paint();
  clearInterval(state.heroTimer);
  state.heroTimer = setInterval(() => {
    if (!document.getElementById("home-hero-slot")) {
      clearInterval(state.heroTimer);
      return;
    }
    state.heroIndex = (state.heroIndex + 1) % heroMovies.length;
    paint();
  }, 8500);
}

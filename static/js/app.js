import { api } from "./api.js";
import { closeTrailerModal, renderFooter, renderNavbar } from "./components.js";
import {
  renderAuthPage,
  renderCollectionPage,
  renderDiscoverPage,
  renderGenresPage,
  renderHomePage,
  renderMovieDetailsPage,
  renderProfilePage,
  renderWatchlistPage,
} from "./pages.js";
import { navigate, refreshAuthSession, showToast, state } from "./state.js";

async function handleRoute() {
  const root = document.getElementById("main-content");
  if (!root) return;

  renderNavbar();
  window.scrollTo({ top: 0, behavior: "instant" });
  root.classList.remove("page-enter");
  void root.offsetWidth;
  root.classList.add("page-enter");

  const path = window.location.pathname;

  if (path === "/" || path === "") {
    await renderHomePage(root);
  } else if (path === "/discover") {
    await renderDiscoverPage(root);
  } else if (path === "/trending") {
    await renderCollectionPage(root, "trending");
  } else if (path === "/popular") {
    await renderCollectionPage(root, "popular");
  } else if (path === "/top-rated") {
    await renderCollectionPage(root, "top-rated");
  } else if (path === "/genres") {
    await renderGenresPage(root, "");
  } else if (path.startsWith("/genres/")) {
    const genre = path.slice("/genres/".length);
    await renderGenresPage(root, genre);
  } else if (path.startsWith("/movie/")) {
    const id = Number(path.slice("/movie/".length));
    await renderMovieDetailsPage(root, id);
  } else if (path === "/watchlist") {
    await renderWatchlistPage(root);
  } else if (path === "/profile") {
    await renderProfilePage(root);
  } else if (path === "/login") {
    renderAuthPage(root, "login");
  } else if (path === "/register") {
    renderAuthPage(root, "register");
  } else {
    root.innerHTML = `
      <div class="container">
        <div class="empty-state">
          <h3>404 — Page Not Found</h3>
          <p>The cinema reel you're looking for doesn't exist.</p>
          <a href="/" data-nav="/" class="btn btn-primary">Return Home</a>
        </div>
      </div>`;
  }
}

async function handleWatchlistToggle(movieId, btn) {
  if (!state.user) {
    showToast("Please sign in to save movies to your Watchlist.", "error");
    navigate("/login");
    return;
  }
  const isSaved = state.watchlistIds.has(movieId);
  try {
    if (isSaved) {
      await api.removeFromWatchlist(movieId);
      state.watchlistIds.delete(movieId);
      showToast("Removed from your Watchlist.");
    } else {
      await api.addToWatchlist(movieId);
      state.watchlistIds.add(movieId);
      showToast("Added to your Watchlist!");
    }

    // Update all matching watchlist buttons on screen
    document.querySelectorAll(`[data-watchlist-toggle="${movieId}"]`).forEach((el) => {
      const nowSaved = state.watchlistIds.has(movieId);
      if (el.classList.contains("card-watchlist-btn")) {
        el.classList.toggle("saved", nowSaved);
        el.innerHTML = nowSaved ? "&#10003;" : "+";
        el.title = nowSaved ? "Remove from Watchlist" : "Add to Watchlist";
      } else {
        el.innerHTML = nowSaved ? "&#10003; In Watchlist" : "+ Add to Watchlist";
      }
    });

    if (window.location.pathname === "/watchlist" && isSaved) {
      await handleRoute();
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

function setupGlobalDelegation() {
  document.addEventListener("click", (e) => {
    const watchBtn = e.target.closest("[data-watchlist-toggle]");
    if (watchBtn) {
      e.preventDefault();
      e.stopPropagation();
      const movieId = Number(watchBtn.getAttribute("data-watchlist-toggle"));
      handleWatchlistToggle(movieId, watchBtn);
      return;
    }

    const navLink = e.target.closest("[data-nav]");
    if (navLink) {
      e.preventDefault();
      const targetPath = navLink.getAttribute("data-nav");
      document.getElementById("mobile-drawer")?.classList.remove("open");
      navigate(targetPath);
      return;
    }

    const movieCard = e.target.closest("[data-movie-id]");
    if (movieCard) {
      const id = Number(movieCard.getAttribute("data-movie-id"));
      document.getElementById("nav-search-dropdown")?.classList.add("hidden");
      navigate(`/movie/${id}`);
    }
  });

  document.getElementById("close-trailer-btn")?.addEventListener("click", closeTrailerModal);
  document.getElementById("trailer-modal")?.addEventListener("click", (e) => {
    if (e.target.id === "trailer-modal") closeTrailerModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeTrailerModal();
  });

  window.addEventListener("popstate", handleRoute);
  window.addEventListener("cinematch:route", handleRoute);
}

async function init() {
  await refreshAuthSession();
  renderNavbar();
  renderFooter();
  setupGlobalDelegation();
  await handleRoute();
}

init();

import { api, clearSession, getCachedUser, getToken, setSession } from "./api.js";

export const state = {
  user: getCachedUser(),
  watchlistIds: new Set(),
  heroIndex: 0,
  heroTimer: null,
};

export function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const toast = document.createElement("div");
  toast.className = `toast ${type === "error" ? "error" : ""}`;
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => {
    toast.remove();
  }, 3400);
}

export async function refreshAuthSession() {
  if (!getToken()) {
    state.user = null;
    state.watchlistIds = new Set();
    return null;
  }
  try {
    const me = await api.getMe();
    state.user = me.user;
    state.watchlistIds = new Set(me.watchlist_ids || []);
    setSession(getToken(), me.user);
    return me;
  } catch {
    clearSession();
    state.user = null;
    state.watchlistIds = new Set();
    return null;
  }
}

export function navigate(path) {
  if (window.location.pathname + window.location.search === path) {
    window.dispatchEvent(new CustomEvent("cinematch:route"));
    return;
  }
  window.history.pushState({}, "", path);
  window.dispatchEvent(new CustomEvent("cinematch:route"));
}

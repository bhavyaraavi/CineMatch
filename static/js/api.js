const TOKEN_KEY = "cinematch_token";
const USER_KEY = "cinematch_user";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || "";
}

export function setSession(token, user) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  }
  if (user) {
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  }
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getCachedUser() {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = {
    ...(options.body ? { "Content-Type": "application/json" } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  const resp = await fetch(path, { ...options, headers });
  let data = null;
  const contentType = resp.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await resp.json();
  }
  if (!resp.ok) {
    const msg = (data && (data.detail || data.message)) || `Request failed (${resp.status})`;
    const err = new Error(msg);
    err.status = resp.status;
    throw err;
  }
  return data;
}

export const api = {
  health: () => request("/api/health"),
  getHomeFeed: () => request("/api/movies/home"),
  listMovies: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && String(v).trim() !== "") {
        qs.set(k, String(v));
      }
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request(`/api/movies${suffix}`);
  },
  getMovieDetails: (id) => request(`/api/movies/${id}`),
  getRecommendations: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && String(v).trim() !== "") {
        qs.set(k, String(v));
      }
    });
    return request(`/api/recommendations?${qs.toString()}`);
  },
  getMoodRecommendations: (mood, limit = 12) =>
    request(`/api/recommendations/mood/${encodeURIComponent(mood)}?limit=${limit}`),

  register: (payload) =>
    request("/api/auth/register", { method: "POST", body: JSON.stringify(payload) }),
  login: (payload) =>
    request("/api/auth/login", { method: "POST", body: JSON.stringify(payload) }),
  getMe: () => request("/api/auth/me"),
  updateProfile: (payload) =>
    request("/api/profile", { method: "PUT", body: JSON.stringify(payload) }),

  getWatchlist: () => request("/api/watchlist"),
  addToWatchlist: (movieId) =>
    request(`/api/watchlist/${movieId}`, { method: "POST" }),
  removeFromWatchlist: (movieId) =>
    request(`/api/watchlist/${movieId}`, { method: "DELETE" }),

  submitReview: (movieId, payload) =>
    request(`/api/movies/${movieId}/review`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteReview: (movieId) =>
    request(`/api/movies/${movieId}/review`, { method: "DELETE" }),
};

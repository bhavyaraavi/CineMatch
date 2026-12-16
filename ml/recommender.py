"""CineMatch Recommendation Engine: TF-IDF Content-Based, Collaborative Filtering, Hybrid, and Mood."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.config import RATINGS_CSV_PATH


MOOD_PROFILES: Dict[str, Dict[str, Any]] = {
    "happy": {
        "label": "Happy & Feel-Good",
        "query": "uplifting comedy adventure friendship joy music celebration whimsical inspiring heartwarming",
        "genres": {"Comedy", "Animation", "Adventure", "Fantasy"},
        "description": "Uplifting stories, bright adventures, and feel-good laughs.",
    },
    "sad": {
        "label": "Emotional & Deep",
        "query": "emotional grief longing bittersweet tragedy humanity redemption sacrifice tears moving",
        "genres": {"Drama", "Romance"},
        "description": "Poignant, deeply moving cinema that stays with you.",
    },
    "romantic": {
        "label": "Romantic",
        "query": "love romance relationship fate soulmate paris longing heartbreak first love intimacy",
        "genres": {"Romance", "Drama", "Comedy"},
        "description": "Sweeping love stories, slow burns, and unforgettable chemistry.",
    },
    "thriller": {
        "label": "Mind-Bending & Thriller",
        "query": "suspense mystery twist psychological detective dark noir crime tension paranoia",
        "genres": {"Thriller", "Mystery", "Crime", "Horror"},
        "description": "Edge-of-your-seat tension, twists, and psychological intrigue.",
    },
    "action": {
        "label": "High-Octane Action",
        "query": "action epic battle superhero martial arts chase survival adventure spectacle adrenaline",
        "genres": {"Action", "Adventure", "Sci-Fi"},
        "description": "Adrenaline-fueled blockbusters, epic battles, and kinetic stunts.",
    },
}


def _slug_token(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


class CineMatchRecommender:
    """In-memory ML engine powered by Pandas, NumPy, and Scikit-learn."""

    def __init__(self, movies: List[Dict[str, Any]], ratings_csv: Path = RATINGS_CSV_PATH) -> None:
        self.ratings_csv = ratings_csv
        self.movies: List[Dict[str, Any]] = []
        self.movie_by_id: Dict[int, Dict[str, Any]] = {}
        self.idx_by_id: Dict[int, int] = {}
        self.id_by_idx: Dict[int, int] = {}

        self.movies_df = pd.DataFrame()
        self.vectorizer: Optional[TfidfVectorizer] = None
        self.tfidf_matrix = None
        self.content_sim_matrix: Optional[np.ndarray] = None
        self.base_ratings_df = pd.DataFrame(columns=["userId", "movieId", "rating"])

        self.fit(movies)

    def fit(self, movies: List[Dict[str, Any]]) -> None:
        """Build movie index, TF-IDF vectors, cosine similarity matrix, and load MovieLens ratings."""
        self.movies = list(movies)
        self.movie_by_id = {m["id"]: m for m in self.movies}
        self.idx_by_id = {m["id"]: idx for idx, m in enumerate(self.movies)}
        self.id_by_idx = {idx: m["id"] for idx, m in enumerate(self.movies)}

        if not self.movies:
            self.movies_df = pd.DataFrame()
            self.content_sim_matrix = np.zeros((0, 0))
            return

        records = []
        for m in self.movies:
            genres = m.get("genres", [])
            keywords = m.get("keywords", [])
            cast = m.get("cast_members", [])
            director = m.get("director", "")
            moods = m.get("moods", [])

            genre_tokens = " ".join([f"{g} {_slug_token(g)}" for g in genres] * 3)
            director_tokens = f"{director} {_slug_token(director)} " * 2 if director else ""
            cast_tokens = " ".join([f"{c} {_slug_token(c)}" for c in cast[:5]] * 2)
            keyword_tokens = " ".join(keywords * 2)
            mood_tokens = " ".join(moods)
            soup = " ".join(
                [
                    m.get("title", ""),
                    m.get("tagline", ""),
                    m.get("overview", ""),
                    genre_tokens,
                    director_tokens,
                    cast_tokens,
                    keyword_tokens,
                    mood_tokens,
                ]
            )
            records.append(
                {
                    "id": m["id"],
                    "title": m["title"],
                    "imdb_rating": float(m.get("imdb_rating", 7.5)),
                    "popularity": float(m.get("popularity", 50.0)),
                    "soup": soup,
                }
            )

        self.movies_df = pd.DataFrame(records)
        self.vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            max_features=6000,
            sublinear_tf=True,
        )
        self.tfidf_matrix = self.vectorizer.fit_transform(self.movies_df["soup"])
        self.content_sim_matrix = cosine_similarity(self.tfidf_matrix, self.tfidf_matrix)

        if self.ratings_csv.exists():
            df = pd.read_csv(self.ratings_csv)
            df["userId"] = df["userId"].astype(str)
            df["movieId"] = df["movieId"].astype(int)
            df["rating"] = df["rating"].astype(float)
            self.base_ratings_df = df[["userId", "movieId", "rating"]]
        else:
            self.base_ratings_df = pd.DataFrame(columns=["userId", "movieId", "rating"])

    def _quality_prior(self) -> np.ndarray:
        """Normalized IMDb rating + popularity prior in [0, 1]."""
        if self.movies_df.empty:
            return np.array([])
        ratings = self.movies_df["imdb_rating"].to_numpy(dtype=float)
        r_norm = (ratings - 6.0) / 3.5
        r_norm = np.clip(r_norm, 0.0, 1.0)
        pop = self.movies_df["popularity"].to_numpy(dtype=float)
        p_norm = np.clip((pop - 70.0) / 30.0, 0.0, 1.0)
        return 0.75 * r_norm + 0.25 * p_norm

    def get_similar_movies(self, movie_id: int, limit: int = 8) -> List[Dict[str, Any]]:
        """Return content-based similar movies using TF-IDF cosine similarity."""
        if movie_id not in self.idx_by_id or self.content_sim_matrix is None:
            return []
        idx = self.idx_by_id[movie_id]
        source = self.movie_by_id[movie_id]
        sims = self.content_sim_matrix[idx]

        ranked_indices = np.argsort(sims)[::-1]
        results = []
        for target_idx in ranked_indices:
            target_id = self.id_by_idx[int(target_idx)]
            if target_id == movie_id:
                continue
            target = self.movie_by_id[target_id]
            sim_val = float(sims[target_idx])
            reason = self._explain_movie_pair(source, target, sim_val)
            enriched = dict(target)
            enriched["similarity_score"] = round(sim_val, 4)
            enriched["match_percent"] = int(min(99, max(62, round(60 + sim_val * 55))))
            enriched["reason"] = reason
            results.append(enriched)
            if len(results) >= limit:
                break
        return results

    def _explain_movie_pair(self, source: Dict[str, Any], target: Dict[str, Any], sim: float) -> str:
        shared_genres = [g for g in target.get("genres", []) if g in set(source.get("genres", []))]
        shared_cast = [c for c in target.get("cast_members", []) if c in set(source.get("cast_members", []))]
        if source.get("director") and source.get("director") == target.get("director"):
            return f"Same visionary director ({source['director']}) as {source['title']}"
        if shared_cast:
            return f"Features {shared_cast[0]} • Similar vibe to {source['title']}"
        if shared_genres:
            return f"Because you liked {source['title']} ({', '.join(shared_genres[:2])})"
        pct = int(min(99, max(65, round(60 + sim * 55))))
        return f"Because you liked {source['title']} ({pct}% content match)"

    def content_scores_for_user(
        self,
        liked_movie_ids: List[int],
        user_ratings: Dict[int, float],
        favourite_genres: List[str],
        watchlist_ids: List[int],
    ) -> Tuple[np.ndarray, Dict[int, str]]:
        """Compute TF-IDF content similarity vector for a user's profile and return per-movie reasons."""
        n = len(self.movies)
        if n == 0 or self.vectorizer is None or self.tfidf_matrix is None:
            return np.zeros(0), {}

        # Build weighted combination of liked/rated/watchlist movie TF-IDF rows
        weights_by_id: Dict[int, float] = {}
        anchor_movies: Dict[int, float] = {}

        for mid, rating in user_ratings.items():
            if mid in self.idx_by_id and rating >= 3.5:
                w = (rating - 2.5) * 1.2
                weights_by_id[mid] = weights_by_id.get(mid, 0.0) + w
                anchor_movies[mid] = max(anchor_movies.get(mid, 0.0), w)

        for mid in liked_movie_ids:
            if mid in self.idx_by_id:
                weights_by_id[mid] = weights_by_id.get(mid, 0.0) + 2.4
                anchor_movies[mid] = max(anchor_movies.get(mid, 0.0), 2.4)

        for mid in watchlist_ids:
            if mid in self.idx_by_id and mid not in weights_by_id:
                weights_by_id[mid] = 1.0
                anchor_movies[mid] = 1.0

        profile_vec = np.zeros((1, self.tfidf_matrix.shape[1]), dtype=float)
        has_signal = False

        for mid, weight in weights_by_id.items():
            idx = self.idx_by_id[mid]
            profile_vec += weight * self.tfidf_matrix[idx].toarray()
            has_signal = True

        if favourite_genres:
            genre_query = " ".join([f"{g} {_slug_token(g)}" for g in favourite_genres] * 3)
            genre_vec = self.vectorizer.transform([genre_query]).toarray()
            profile_vec += (1.6 if has_signal else 3.0) * genre_vec
            has_signal = True

        if not has_signal:
            scores = self._quality_prior()
            reasons = {
                m["id"]: f"Critically acclaimed ({m['imdb_rating']:.1f} IMDb)"
                for m in self.movies
            }
            return scores, reasons

        raw_sims = cosine_similarity(profile_vec, self.tfidf_matrix).flatten()
        # Normalize to [0, 1]
        max_s = float(raw_sims.max()) if raw_sims.size else 1.0
        min_s = float(raw_sims.min()) if raw_sims.size else 0.0
        if max_s > min_s:
            norm_sims = (raw_sims - min_s) / (max_s - min_s)
        else:
            norm_sims = raw_sims

        reasons: Dict[int, str] = {}
        anchor_list = sorted(anchor_movies.keys(), key=lambda mid: anchor_movies[mid], reverse=True)
        fav_genre_set = set(favourite_genres)

        for idx, m in enumerate(self.movies):
            mid = m["id"]
            best_anchor = None
            best_pair_sim = -1.0
            for a_id in anchor_list:
                if a_id == mid:
                    continue
                pair_sim = float(self.content_sim_matrix[self.idx_by_id[a_id], idx])
                if pair_sim > best_pair_sim:
                    best_pair_sim = pair_sim
                    best_anchor = self.movie_by_id[a_id]

            matched_genres = [g for g in m.get("genres", []) if g in fav_genre_set]
            if best_anchor is not None and best_pair_sim >= 0.09:
                reasons[mid] = self._explain_movie_pair(best_anchor, m, best_pair_sim)
            elif matched_genres:
                reasons[mid] = f"Matches your favourite genre: {', '.join(matched_genres[:2])}"
            else:
                reasons[mid] = f"Tailored to your taste profile ({m['imdb_rating']:.1f} IMDb)"

        return norm_sims, reasons

    def collaborative_scores_for_user(
        self,
        user_id: Optional[int],
        user_ratings: Dict[int, float],
        liked_movie_ids: List[int],
        live_db_ratings: List[Tuple[int, int, float]],
    ) -> Tuple[np.ndarray, Dict[int, Dict[str, Any]]]:
        """
        User-based Collaborative Filtering on MovieLens + SQLite ratings.
        Returns normalized scores in [0, 1] and per-movie collaborative metadata.
        """
        n = len(self.movies)
        if n == 0:
            return np.zeros(0), {}

        # Merge MovieLens base dataset with live SQLite user ratings
        live_rows = [
            {"userId": f"app_{uid}", "movieId": int(mid), "rating": float(r)}
            for uid, mid, r in live_db_ratings
        ]
        target_key = f"app_{user_id}" if user_id is not None else "guest_session"

        # Add implicit 4.75 ratings for user's explicit favourite movies if not rated yet
        effective_ratings = dict(user_ratings)
        for mid in liked_movie_ids:
            effective_ratings.setdefault(mid, 4.75)

        if user_id is None and effective_ratings:
            for mid, r in effective_ratings.items():
                live_rows.append({"userId": target_key, "movieId": int(mid), "rating": float(r)})
        elif user_id is not None:
            existing_target_mids = {mid for uid, mid, _ in live_db_ratings if uid == user_id}
            for mid, r in effective_ratings.items():
                if mid not in existing_target_mids:
                    live_rows.append({"userId": target_key, "movieId": int(mid), "rating": float(r)})

        combined = self.base_ratings_df
        if live_rows:
            combined = pd.concat([combined, pd.DataFrame(live_rows)], ignore_index=True)

        if combined.empty:
            return self._quality_prior(), {}

        # Build user-item matrix
        matrix = combined.pivot_table(index="userId", columns="movieId", values="rating", aggfunc="mean")
        # Ensure all catalog movie IDs exist as columns
        all_movie_ids = [m["id"] for m in self.movies]
        matrix = matrix.reindex(columns=all_movie_ids)

        # Community Bayesian average fallback
        movie_means = matrix.mean(axis=0).fillna(3.8)
        movie_counts = matrix.notna().sum(axis=0)
        global_mean = float(combined["rating"].mean()) if not combined.empty else 4.0
        bayes_scores = ((movie_counts * movie_means + 5.0 * global_mean) / (movie_counts + 5.0)).to_numpy(dtype=float)

        if target_key not in matrix.index or matrix.loc[target_key].notna().sum() < 1:
            norm = np.clip((bayes_scores - 2.5) / 2.5, 0.0, 1.0)
            meta = {
                mid: {
                    "predicted_rating": round(float(bayes_scores[i]), 2),
                    "similar_users_count": 0,
                    "collab_reason": "Popular among MovieLens community raters",
                }
                for i, mid in enumerate(all_movie_ids)
            }
            return norm, meta

        user_means = matrix.mean(axis=1)
        centered = matrix.sub(user_means, axis=0).fillna(0.0)

        target_pos = list(centered.index).index(target_key)
        target_vec = centered.iloc[target_pos].to_numpy().reshape(1, -1)
        all_vecs = centered.to_numpy()
        sims = cosine_similarity(target_vec, all_vecs).flatten()
        sims[target_pos] = -1.0  # exclude self

        # Top-K similar neighbour users
        positive_mask = sims > 0.03
        if not np.any(positive_mask):
            norm = np.clip((bayes_scores - 2.5) / 2.5, 0.0, 1.0)
            meta = {
                mid: {
                    "predicted_rating": round(float(bayes_scores[i]), 2),
                    "similar_users_count": 0,
                    "collab_reason": "Highly rated across MovieLens community",
                }
                for i, mid in enumerate(all_movie_ids)
            }
            return norm, meta

        top_k_idx = np.argsort(sims)[::-1][:10]
        top_k_idx = [i for i in top_k_idx if sims[i] > 0.03]

        target_mean = float(user_means.iloc[target_pos])
        neighbour_sims = sims[top_k_idx]
        neighbour_centered = centered.iloc[top_k_idx].to_numpy()
        neighbour_raw_present = matrix.iloc[top_k_idx].notna().to_numpy()

        predicted = np.zeros(n, dtype=float)
        meta: Dict[int, Dict[str, Any]] = {}

        for col_idx, mid in enumerate(all_movie_ids):
            present_mask = neighbour_raw_present[:, col_idx]
            if np.any(present_mask):
                weights = neighbour_sims[present_mask]
                devs = neighbour_centered[present_mask, col_idx]
                denom = float(np.sum(np.abs(weights)))
                pred_val = target_mean + (float(np.sum(weights * devs)) / denom if denom > 1e-9 else 0.0)
                pred_val = float(np.clip(pred_val, 1.0, 5.0))
                supporters = int(np.sum(present_mask))
                avg_sim_pct = int(min(99, max(60, round(60 + float(np.max(weights)) * 39))))
                collab_reason = f"Predicted {pred_val:.1f}/5 by {supporters} viewers with {avg_sim_pct}% taste overlap"
            else:
                pred_val = float(bayes_scores[col_idx])
                supporters = 0
                collab_reason = "Community top pick from MovieLens benchmark"

            predicted[col_idx] = pred_val
            meta[mid] = {
                "predicted_rating": round(pred_val, 2),
                "similar_users_count": supporters,
                "collab_reason": collab_reason,
            }

        # Normalize predicted ratings in [0, 1]
        min_p, max_p = float(predicted.min()), float(predicted.max())
        if max_p > min_p:
            norm_scores = (predicted - min_p) / (max_p - min_p)
        else:
            norm_scores = np.clip((predicted - 2.5) / 2.5, 0.0, 1.0)

        return norm_scores, meta

    def recommend(
        self,
        mode: str = "hybrid",
        user_id: Optional[int] = None,
        favourite_genres: Optional[List[str]] = None,
        liked_movie_ids: Optional[List[int]] = None,
        watchlist_ids: Optional[List[int]] = None,
        user_ratings: Optional[Dict[int, float]] = None,
        live_db_ratings: Optional[List[Tuple[int, int, float]]] = None,
        mood: Optional[str] = None,
        limit: int = 12,
        exclude_rated: bool = True,
    ) -> List[Dict[str, Any]]:
        """Generate personalized recommendations using content, collaborative, hybrid, or mood mode."""
        if not self.movies:
            return []

        fav_genres = favourite_genres or []
        liked_ids = liked_movie_ids or []
        watch_ids = watchlist_ids or []
        ratings_map = user_ratings or {}
        live_ratings = live_db_ratings or []

        content_scores, content_reasons = self.content_scores_for_user(
            liked_movie_ids=liked_ids,
            user_ratings=ratings_map,
            favourite_genres=fav_genres,
            watchlist_ids=watch_ids,
        )
        collab_scores, collab_meta = self.collaborative_scores_for_user(
            user_id=user_id,
            user_ratings=ratings_map,
            liked_movie_ids=liked_ids,
            live_db_ratings=live_ratings,
        )
        quality_scores = self._quality_prior()

        mood_scores = np.zeros(len(self.movies), dtype=float)
        mood_key = (mood or "").strip().lower()
        if mood_key in MOOD_PROFILES and self.vectorizer is not None and self.tfidf_matrix is not None:
            mp = MOOD_PROFILES[mood_key]
            m_vec = self.vectorizer.transform([mp["query"]]).toarray()
            m_sim = cosine_similarity(m_vec, self.tfidf_matrix).flatten()
            for idx, m in enumerate(self.movies):
                explicit_hit = 1.0 if any(mm.lower() == mood_key for mm in m.get("moods", [])) else 0.0
                genre_hit = 0.5 if any(g in mp["genres"] for g in m.get("genres", [])) else 0.0
                mood_scores[idx] = 0.55 * explicit_hit + 0.20 * genre_hit + 0.25 * float(m_sim[idx])
            if mood_scores.max() > 0:
                mood_scores = mood_scores / mood_scores.max()

        mode_lower = mode.lower()
        has_personal_history = bool(ratings_map or liked_ids or fav_genres or watch_ids)

        if mode_lower == "content":
            final_scores = 0.85 * content_scores + 0.15 * quality_scores
        elif mode_lower == "collaborative":
            final_scores = 0.85 * collab_scores + 0.15 * quality_scores
        elif mode_lower == "mood" and mood_key in MOOD_PROFILES:
            if has_personal_history:
                final_scores = 0.60 * mood_scores + 0.20 * content_scores + 0.20 * quality_scores
            else:
                final_scores = 0.72 * mood_scores + 0.28 * quality_scores
        else:
            # Hybrid
            if has_personal_history:
                final_scores = 0.50 * content_scores + 0.35 * collab_scores + 0.15 * quality_scores
            else:
                final_scores = 0.35 * content_scores + 0.35 * collab_scores + 0.30 * quality_scores
            if mood_key in MOOD_PROFILES:
                final_scores = 0.55 * final_scores + 0.45 * mood_scores

        excluded = set(ratings_map.keys()) if exclude_rated else set()
        if exclude_rated and len(self.movies) - len(excluded) < limit:
            excluded = set()

        ranked = np.argsort(final_scores)[::-1]
        output: List[Dict[str, Any]] = []

        for idx in ranked:
            m = self.movies[int(idx)]
            mid = m["id"]
            if mid in excluded:
                continue

            c_score = float(content_scores[idx])
            cf_score = float(collab_scores[idx])
            h_score = float(final_scores[idx])
            cm = collab_meta.get(mid, {})

            if mode_lower == "mood" and mood_key in MOOD_PROFILES:
                reason = f"Top pick for {MOOD_PROFILES[mood_key]['label']} mood"
                tags = ["Mood Engine", f"{MOOD_PROFILES[mood_key]['label']}"]
            elif mode_lower == "collaborative":
                reason = cm.get("collab_reason", "Loved by viewers with similar taste")
                tags = ["Collaborative Filtering", "MovieLens Matrix"]
            elif mode_lower == "content":
                reason = content_reasons.get(mid, "Matched by TF-IDF Cosine Similarity")
                tags = ["TF-IDF Content", "Cosine Similarity"]
            else:
                if cm.get("similar_users_count", 0) >= 2 and cf_score > c_score:
                    reason = f"{content_reasons.get(mid, '')} • {cm.get('collab_reason', '')}".strip(" •")
                else:
                    reason = content_reasons.get(mid, cm.get("collab_reason", "Personalized Hybrid Pick"))
                tags = ["Hybrid AI", "TF-IDF + Collaborative"]

            item = dict(m)
            item["match_percent"] = int(min(99, max(64, round(62 + h_score * 36))))
            item["scores"] = {
                "hybrid": round(h_score, 4),
                "content": round(c_score, 4),
                "collaborative": round(cf_score, 4),
                "predicted_rating": cm.get("predicted_rating", round(m["imdb_rating"] / 2.0, 2)),
            }
            item["reason"] = reason
            item["method_tags"] = tags
            output.append(item)
            if len(output) >= limit:
                break

        return output

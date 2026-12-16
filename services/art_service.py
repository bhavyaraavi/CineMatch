import hashlib
import html
import textwrap
from typing import List


GENRE_PALETTES = {
    "Sci-Fi": ("#0f172a", "#3b82f6", "#8b5cf6"),
    "Action": ("#111827", "#2563eb", "#7c3aed"),
    "Thriller": ("#090d16", "#6366f1", "#06b6d4"),
    "Drama": ("#121024", "#7c3aed", "#ec4899"),
    "Romance": ("#1a1026", "#a855f7", "#f43f5e"),
    "Comedy": ("#0f172a", "#38bdf8", "#a855f7"),
    "Animation": ("#0f172a", "#06b6d4", "#8b5cf6"),
    "Crime": ("#09090b", "#4f46e5", "#ef4444"),
    "Fantasy": ("#130f26", "#8b5cf6", "#38bdf8"),
    "Horror": ("#09090b", "#7f1d1d", "#6d28d9"),
    "Mystery": ("#0b1120", "#4338ca", "#0ea5e9"),
    "Adventure": ("#0c1628", "#0284c7", "#7c3aed"),
}


def _pick_palette(genres: List[str], title: str) -> tuple[str, str, str]:
    for g in genres:
        if g in GENRE_PALETTES:
            return GENRE_PALETTES[g]
    digest = int(hashlib.md5(title.encode("utf-8")).hexdigest()[:6], 16)
    keys = list(GENRE_PALETTES.keys())
    return GENRE_PALETTES[keys[digest % len(keys)]]


def generate_poster_svg(
    title: str,
    release_year: int,
    genres: List[str],
    imdb_rating: float,
    director: str = "",
) -> str:
    """Generate a high-craft cinematic SVG poster fallback when external art is unavailable."""
    bg, c1, c2 = _pick_palette(genres, title)
    safe_title = html.escape(title)
    wrapped = textwrap.wrap(safe_title, width=16)[:3]
    title_tspans = ""
    start_y = 430 - (len(wrapped) - 1) * 24
    for idx, line in enumerate(wrapped):
        title_tspans += f'<tspan x="36" y="{start_y + idx * 44}">{line}</tspan>'

    genre_label = html.escape(" • ".join(genres[:2])) if genres else "Cinema"
    director_label = html.escape(director) if director else "CineMatch Selection"
    seed = int(hashlib.sha256(title.encode("utf-8")).hexdigest()[:8], 16)
    cx1 = 120 + (seed % 260)
    cy1 = 160 + ((seed >> 4) % 180)
    cx2 = 80 + ((seed >> 8) % 300)
    cy2 = 340 + ((seed >> 12) % 200)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 750" width="500" height="750">
  <defs>
    <linearGradient id="bgGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg}"/>
      <stop offset="55%" stop-color="#0a0f1f"/>
      <stop offset="100%" stop-color="#05070e"/>
    </linearGradient>
    <radialGradient id="glow1" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{c1}" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="{c1}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glow2" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{c2}" stop-opacity="0.48"/>
      <stop offset="100%" stop-color="{c2}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="bottomFade" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#05070e" stop-opacity="0"/>
      <stop offset="60%" stop-color="#05070e" stop-opacity="0.72"/>
      <stop offset="100%" stop-color="#05070e" stop-opacity="0.98"/>
    </linearGradient>
  </defs>
  <rect width="500" height="750" fill="url(#bgGrad)"/>
  <circle cx="{cx1}" cy="{cy1}" r="260" fill="url(#glow1)"/>
  <circle cx="{cx2}" cy="{cy2}" r="240" fill="url(#glow2)"/>
  <g opacity="0.16" stroke="#ffffff" stroke-width="1" fill="none">
    <circle cx="250" cy="240" r="145"/>
    <circle cx="250" cy="240" r="105"/>
    <line x1="40" y1="240" x2="460" y2="240"/>
  </g>
  <rect width="500" height="750" fill="url(#bottomFade)"/>
  <rect x="36" y="34" width="110" height="32" rx="16" fill="rgba(255,255,255,0.08)" stroke="rgba(255,255,255,0.18)"/>
  <text x="91" y="55" text-anchor="middle" fill="#e2e8f0" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="13" font-weight="700" letter-spacing="1.5">{release_year}</text>
  <rect x="376" y="34" width="88" height="32" rx="16" fill="rgba(59,130,246,0.22)" stroke="rgba(96,165,250,0.45)"/>
  <text x="420" y="55" text-anchor="middle" fill="#facc15" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="14" font-weight="800">&#9733; {imdb_rating:.1f}</text>
  <text fill="#ffffff" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="36" font-weight="800" letter-spacing="-0.5">{title_tspans}</text>
  <text x="36" y="595" fill="#93c5fd" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="15" font-weight="600" letter-spacing="1">{genre_label.upper()}</text>
  <line x1="36" y1="620" x2="464" y2="620" stroke="rgba(255,255,255,0.14)"/>
  <text x="36" y="654" fill="#94a3b8" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="14" font-weight="500">DIRECTED BY</text>
  <text x="36" y="680" fill="#f8fafc" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="18" font-weight="700">{director_label}</text>
  <text x="464" y="716" text-anchor="end" fill="rgba(167,139,250,0.75)" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="12" font-weight="700" letter-spacing="2">CINEMATCH</text>
</svg>'''


def generate_backdrop_svg(
    title: str,
    release_year: int,
    genres: List[str],
    tagline: str = "",
) -> str:
    """Generate a widescreen cinematic backdrop SVG fallback."""
    bg, c1, c2 = _pick_palette(genres, title)
    safe_title = html.escape(title)
    safe_tagline = html.escape(tagline[:90])
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg}"/>
      <stop offset="100%" stop-color="#05070e"/>
    </linearGradient>
    <radialGradient id="g1" cx="72%" cy="35%" r="55%">
      <stop offset="0%" stop-color="{c1}" stop-opacity="0.5"/>
      <stop offset="100%" stop-color="{c1}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="g2" cx="28%" cy="70%" r="50%">
      <stop offset="0%" stop-color="{c2}" stop-opacity="0.4"/>
      <stop offset="100%" stop-color="{c2}" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="1280" height="720" fill="url(#bg)"/>
  <rect width="1280" height="720" fill="url(#g1)"/>
  <rect width="1280" height="720" fill="url(#g2)"/>
  <g opacity="0.1" stroke="#e2e8f0" fill="none">
    <circle cx="900" cy="280" r="240"/>
    <circle cx="900" cy="280" r="170"/>
    <line x1="0" y1="520" x2="1280" y2="520"/>
  </g>
  <text x="900" y="300" text-anchor="middle" fill="rgba(255,255,255,0.08)" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="78" font-weight="900" letter-spacing="4">{safe_title.upper()}</text>
  <text x="900" y="346" text-anchor="middle" fill="rgba(147,197,253,0.22)" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="18" font-weight="600" letter-spacing="3">{release_year} • {safe_tagline}</text>
</svg>'''

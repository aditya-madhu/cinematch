"""Small, escaped presentation helpers for the CineMatch interface."""

from __future__ import annotations

import html
import math
import re
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

LANGUAGES = {
    "en": "English", "hi": "Hindi", "ta": "Tamil", "te": "Telugu", "ml": "Malayalam",
    "kn": "Kannada", "bn": "Bengali", "mr": "Marathi", "pa": "Punjabi", "gu": "Gujarati",
    "ur": "Urdu", "fr": "French", "es": "Spanish", "de": "German", "it": "Italian",
    "ja": "Japanese", "ko": "Korean", "zh": "Chinese", "cn": "Cantonese", "ru": "Russian",
    "pt": "Portuguese", "ar": "Arabic", "tr": "Turkish", "sv": "Swedish", "da": "Danish",
    "no": "Norwegian", "nb": "Norwegian Bokmål", "fi": "Finnish", "nl": "Dutch",
    "pl": "Polish", "cs": "Czech", "hu": "Hungarian", "el": "Greek", "ro": "Romanian",
    "fa": "Persian", "he": "Hebrew", "th": "Thai", "id": "Indonesian", "ms": "Malay",
    "vi": "Vietnamese", "tl": "Tagalog", "fil": "Filipino", "uk": "Ukrainian", "sr": "Serbian",
    "hr": "Croatian", "bg": "Bulgarian", "sk": "Slovak", "sl": "Slovenian", "is": "Icelandic",
    "ca": "Catalan", "eu": "Basque", "gl": "Galician", "et": "Estonian", "lv": "Latvian",
    "lt": "Lithuanian", "ka": "Georgian", "hy": "Armenian", "az": "Azerbaijani",
    "af": "Afrikaans", "sw": "Swahili", "zu": "Zulu", "xx": "No spoken language",
    "wo": "Wolof", "am": "Amharic", "ne": "Nepali", "si": "Sinhala", "as": "Assamese",
    "or": "Odia", "bo": "Tibetan", "km": "Khmer", "lo": "Lao", "my": "Burmese",
    "kk": "Kazakh", "uz": "Uzbek", "mk": "Macedonian", "bs": "Bosnian", "sq": "Albanian",
    "mn": "Mongolian", "ps": "Pashto", "ku": "Kurdish", "ga": "Irish", "cy": "Welsh",
}


def text(value: Any, fallback: str = "") -> str:
    if value is None:
        return fallback
    try:
        if pd.isna(value):
            return fallback
    except (TypeError, ValueError):
        return fallback
    return str(value).strip() or fallback


def esc(value: Any, fallback: str = "") -> str:
    return html.escape(text(value, fallback), quote=True)


def number(value: Any, fallback: float = 0.0) -> float:
    try:
        result = float(value)
        return result if math.isfinite(result) else fallback
    except (TypeError, ValueError):
        return fallback


def rating(value: Any) -> str:
    score = number(value)
    return f"{score:.1f}" if score > 0 else "—"


def compact_count(value: Any) -> str:
    count = number(value)
    if count >= 1_000_000:
        return f"{count / 1_000_000:.1f}m"
    if count >= 1_000:
        return f"{count / 1_000:.1f}k"
    return f"{int(count):,}"


def language_name(code: Any) -> str:
    code = text(code)
    return LANGUAGES.get(code, code.upper() or "Unknown")


def split_values(value: Any) -> list[str]:
    return [item.strip() for item in text(value).split(",") if item.strip()]


def image_url(path: Any, size: str = "w342") -> str | None:
    """Only accept a TMDB image path, never a dataset-provided remote URL."""
    path = text(path)
    if not re.fullmatch(r"/[A-Za-z0-9_.-]+\.(?:jpg|jpeg|png|webp)", path, re.IGNORECASE):
        return None
    if size not in {"w185", "w342", "w500", "w780"}:
        size = "w342"
    return f"https://image.tmdb.org/t/p/{size}{path}"


def imdb_url(imdb_id: Any) -> str | None:
    imdb_id = text(imdb_id)
    return f"https://www.imdb.com/title/{imdb_id}/" if re.fullmatch(r"tt\d+", imdb_id) else None


def metric_strip(items: list[tuple[str, str, str | None]]) -> None:
    cards = "".join(
        f'<div class="cm-metric"><strong>{esc(value)}</strong><span>{esc(label)}</span>'
        + (f"<small>{esc(note)}</small>" if note else "") + "</div>"
        for value, label, note in items
    )
    st.markdown(f'<div class="cm-metrics">{cards}</div>', unsafe_allow_html=True)


def empty_state(title: str, description: str) -> None:
    st.markdown(
        f'<div class="cm-empty"><strong>{esc(title)}</strong>{esc(description)}</div>',
        unsafe_allow_html=True,
    )


def movie_card(movie: pd.Series, show_reason: bool = False) -> None:
    poster = image_url(movie.get("poster_path"))
    classes = "cm-poster" + ("" if poster else " cm-poster-fallback")
    poster_style = f' style="background-image:url(\'{esc(poster)}\')"' if poster else ""
    year = int(number(movie.get("year")))
    runtime = int(number(movie.get("runtime")))
    metadata = " · ".join(
        part for part in [str(year) if year else "Year unknown", f"{runtime} min" if runtime else "",
                          language_name(movie.get("language"))] if part
    )
    genres = split_values(movie.get("genres"))
    badge = genres[0] if genres else "Cinema"
    if show_reason:
        badge = f"{number(movie.get('similarity')) * 100:.0f} / 100 similarity"
    reason = f'<div class="cm-reason">{esc(movie.get("reason"), "Similar movie details")}</div>' if show_reason else ""
    st.markdown(
        f'<article class="cm-movie"><div class="{classes}"{poster_style} role="img" '
        f'aria-label="{esc("Poster for " + text(movie.get("title")))}">'
        f'<span class="cm-poster-badge">{esc(badge)}</span></div>'
        f'<div class="cm-movie-body"><div class="cm-movie-title" title="{esc(movie.get("title"))}">{esc(movie.get("title"))}</div>'
        f'<div class="cm-movie-meta">{esc(metadata)}</div><div class="cm-ratings">'
        f'<div class="cm-rating"><span>IMDb</span><b>{rating(movie.get("imdb_rating"))}</b></div>'
        f'<div class="cm-rating tmdb"><span>TMDB</span><b>{rating(movie.get("tmdb_rating"))}</b></div>'
        f'</div>{reason}</div></article>', unsafe_allow_html=True,
    )


def chart_theme(fig: go.Figure, height: int = 340) -> go.Figure:
    fig.update_layout(
        height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, system-ui, sans-serif", "color": "#B8C7D7", "size": 12},
        title={"font": {"size": 16, "color": "#F5F2E9"}},
        margin={"l": 15, "r": 20, "t": 35, "b": 20},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.01, "x": 0},
        hoverlabel={"bgcolor": "#18283C", "font_color": "#F5F2E9", "bordercolor": "#3E586B"},
    )
    fig.update_xaxes(gridcolor="#223247", zerolinecolor="#3B4E63", title_font_size=12)
    fig.update_yaxes(gridcolor="#223247", zerolinecolor="#3B4E63", title_font_size=12)
    return fig

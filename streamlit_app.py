"""CineMatch — a movie discovery and comparison application."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from cinematch_core.ui import (
    chart_theme, compact_count, empty_state, esc, image_url, imdb_url,
    language_name, metric_strip, movie_card, number, rating, split_values, text,
)

ROOT = Path(__file__).resolve().parent
CATALOGUE = ROOT / "data" / "movies.parquet"
STATS = ROOT / "data" / "stats.json"
PAGES = ["Discover", "Similar Movies", "Ratings Comparison", "Insights"]
TEAL, GOLD = "#5CE0C3", "#F2C76E"

st.set_page_config(page_title="CineMatch · Find your next great film", page_icon="🎬", layout="wide")
css_path = ROOT / "assets" / "styles.css"
if css_path.is_file():
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def load_catalogue(stamp: int) -> pd.DataFrame:
    del stamp
    movies = pd.read_parquet(CATALOGUE, use_threads=False)
    numeric = ["id", "year", "runtime", "tmdb_rating", "tmdb_votes", "imdb_rating", "imdb_votes",
               "popularity", "budget", "revenue", "weighted_rating", "rating_gap"]
    for col in numeric:
        if col in movies:
            movies[col] = pd.to_numeric(movies[col], errors="coerce")
    for col in ["year", "runtime", "tmdb_votes", "imdb_votes", "budget", "revenue"]:
        movies[col] = movies[col].fillna(0)
    for col in ["title", "original_title", "overview", "genres", "keywords", "cast", "directors",
                "writers", "language", "release_date", "imdb_id", "poster_path", "backdrop_path"]:
        movies[col] = movies[col].fillna("").astype(str)
    movies["_search"] = (movies["title"] + " " + movies["original_title"] + " " + movies["directors"] + " " + movies["cast"]).str.casefold()
    movies["_genres"] = movies["genres"].map(lambda x: tuple(split_values(x)))
    movies["_primary_rating"] = movies["imdb_rating"].where(movies["imdb_rating"].gt(0), movies["tmdb_rating"])
    movies["_primary_votes"] = movies["imdb_votes"].where(movies["imdb_rating"].gt(0), movies["tmdb_votes"])
    return movies


@st.cache_data(show_spinner=False)
def load_stats(stamp: int) -> dict:
    del stamp
    try:
        return json.loads(STATS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


@st.cache_resource(show_spinner=False)
def load_engine(stamp: int):
    from cinematch_core.recommender import RecommendationEngine
    data = load_catalogue(stamp)
    return RecommendationEngine.from_artifacts(
        data.drop(columns=[c for c in data if c.startswith("_")]),
        ROOT / "data" / "index",
        CATALOGUE,
    )


def stats_value(stats: dict, keys: list[str], default=None):
    """Read audit fields without coupling the interface to incidental report nesting."""
    for key in keys:
        current = stats
        for piece in key.split("."):
            if not isinstance(current, dict) or piece not in current:
                current = None
                break
            current = current[piece]
        if current is not None:
            return current
    return default


def navigate(movie_id: int, page: str = "Similar Movies") -> None:
    st.session_state["page"] = page
    st.session_state["seed_movie_id"] = int(movie_id)
    st.session_state["seed_search"] = ""
    st.session_state.pop("seed_choice", None)


def choose_detail(movie_id: int) -> None:
    st.session_state["detail_id"] = int(movie_id)


def change_page(delta: int) -> None:
    st.session_state["discover_page"] = max(1, st.session_state.get("discover_page", 1) + delta)


def hero(movies: pd.DataFrame, page: str) -> None:
    content = {
        "Discover": ("A WORLD OF STORIES", "Your next great film<br>is <em>waiting.</em>", "Follow your curiosity. Explore a curated collection, find a new favourite, and see how two movie communities rate it."),
        "Similar Movies": ("FOLLOW THE FEELING", "Loved that movie?<br><em>Keep the story going.</em>", "Start with a film you love. Discover connections in its story, genres, and the people who brought it to life."),
        "Ratings Comparison": ("TWO COMMUNITIES. ONE FILM.", "Where movie<br><em>opinions meet.</em>", "Explore the films that bring IMDb and TMDB audiences together—and the ones whose scores tell different stories."),
        "Insights": ("THE BIGGER PICTURE", "Explore the patterns<br><em>behind the pictures.</em>", "Travel through decades, languages, and genres. Every chart reflects the curated catalogue you can explore here."),
    }
    eyebrow, headline, description = content[page]
    preferred = [157336, 27205, 496243]
    posters = movies[movies["id"].isin(preferred)].head(3)
    if len(posters) < 3:
        posters = movies[movies["poster_path"].ne("")].sort_values("imdb_votes", ascending=False).head(3)
    strips = "".join(
        f'<div style="background-image:url(\'{esc(url)}\')" role="img" aria-label="{esc(row["title"])}"></div>'
        for _, row in posters.iterrows() if (url := image_url(row["poster_path"]))
    )
    st.markdown(
        '<div class="cm-topline"><div class="cm-brand"><div class="cm-mark">▶</div>Cine<span>Match</span></div>'
        '<div class="cm-edition">For the love of cinema</div></div>'
        f'<section class="cm-hero"><div class="cm-hero-copy"><div class="cm-eyebrow">{eyebrow}</div>'
        f'<h1>{headline}</h1><p>{description}</p><div class="cm-hero-foot">'
        f'<span>{len(movies):,} curated movies</span><span>{movies["language"].nunique():,} language codes</span>'
        '<span>IMDb + TMDB</span></div></div>'
        f'<div class="cm-filmstrip" aria-hidden="true">{strips}</div></section>', unsafe_allow_html=True,
    )


def filters(movies: pd.DataFrame, prefix: str, comparison: bool = False) -> dict:
    all_genres = sorted({genre for row in movies["_genres"] for genre in row})
    all_languages = sorted(movies["language"].unique(), key=language_name)
    valid_years = movies.loc[movies["year"].gt(0), "year"]
    min_year = int(valid_years.min()) if not valid_years.empty else 1900
    max_year = int(valid_years.max()) if not valid_years.empty else 2026
    st.sidebar.markdown("### Make it your kind of movie")
    genres = st.sidebar.multiselect("Genres", all_genres, key=f"{prefix}_genres", placeholder="All genres")
    languages = st.sidebar.multiselect("Original languages", all_languages, format_func=language_name,
                                       key=f"{prefix}_languages", placeholder="All languages")
    years = st.sidebar.slider("Release years", min_year, max_year, (min_year, max_year), key=f"{prefix}_years") if max_year > min_year else (min_year, max_year)
    duration = st.sidebar.selectbox("Maximum runtime", ["Any length", "90 minutes", "120 minutes", "150 minutes", "180 minutes", "240 minutes"], key=f"{prefix}_runtime")
    runtime = None if duration == "Any length" else int(duration.split()[0])
    if comparison:
        min_votes = st.sidebar.select_slider("Minimum votes on each platform", [10, 25, 50, 100, 250, 500, 1000, 5000], value=50, key=f"{prefix}_votes")
        min_rating = 0.0
        st.sidebar.caption("Only movies with a rating and enough votes on both platforms appear in comparisons.")
    else:
        min_rating = st.sidebar.slider("Minimum rating", 0.0, 9.0, 0.0, 0.5, key=f"{prefix}_rating")
        min_votes = st.sidebar.selectbox("Minimum votes", [0, 50, 100, 500, 1000, 5000, 10000], format_func=lambda n: "Any number" if n == 0 else f"{n:,}", key=f"{prefix}_votes")
        st.sidebar.caption("Rating and vote filters use IMDb when available, with TMDB as a fallback. Selected genres match any of your choices.")
    return {"genres": genres, "languages": languages, "years": years, "runtime": runtime,
            "min_rating": min_rating, "min_votes": min_votes}


def filtered(movies: pd.DataFrame, options: dict, comparison: bool = False) -> pd.DataFrame:
    mask = pd.Series(True, index=movies.index)
    if options["genres"]:
        wanted = set(options["genres"])
        mask &= movies["_genres"].map(lambda genres: bool(wanted.intersection(genres)))
    if options["languages"]:
        mask &= movies["language"].isin(options["languages"])
    low, high = options["years"]
    # Unknown years stay visible with the full range, but are excluded from a restricted range.
    valid_years = movies.loc[movies["year"].gt(0), "year"]
    if not valid_years.empty and (low > valid_years.min() or high < valid_years.max()):
        mask &= movies["year"].between(low, high)
    if options["runtime"]:
        mask &= movies["runtime"].between(1, options["runtime"])
    if comparison:
        mask &= movies["imdb_rating"].gt(0) & movies["tmdb_rating"].gt(0)
        mask &= movies["imdb_votes"].ge(options["min_votes"]) & movies["tmdb_votes"].ge(options["min_votes"])
    else:
        if options["min_rating"]:
            mask &= movies["_primary_rating"].ge(options["min_rating"])
        if options["min_votes"]:
            mask &= movies["_primary_votes"].ge(options["min_votes"])
    return movies.loc[mask]


def detail_panel(movie: pd.Series, allow_recommend: bool = True) -> None:
    left, right = st.columns([1, 4], gap="large")
    with left:
        url = image_url(movie.get("poster_path"), "w500")
        if url:
            st.image(url, width="stretch")
        else:
            st.markdown('<div class="cm-poster cm-poster-fallback" aria-label="Poster unavailable"></div>', unsafe_allow_html=True)
    with right:
        year = int(number(movie.get("year")))
        tags = "".join(f'<span class="cm-tag">{esc(g)}</span>' for g in split_values(movie.get("genres")))
        st.markdown(
            f'<div class="cm-detail"><div class="cm-eyebrow">{esc(language_name(movie.get("language")))} · {year if year else "YEAR UNKNOWN"}</div>'
            f'<h2>{esc(movie.get("title"))}</h2>{tags}<p>{esc(movie.get("overview"), "A plot description is not available.")}</p></div>', unsafe_allow_html=True,
        )
        one, two, three = st.columns(3)
        one.metric("IMDb", rating(movie.get("imdb_rating")), help=f"{int(number(movie.get('imdb_votes'))):,} votes in this dataset snapshot")
        two.metric("TMDB", rating(movie.get("tmdb_rating")), help=f"{int(number(movie.get('tmdb_votes'))):,} votes in this dataset snapshot")
        runtime = int(number(movie.get("runtime")))
        three.metric("Runtime", f"{runtime} min" if runtime else "Unknown")
        st.caption(f"IMDb: {int(number(movie.get('imdb_votes'))):,} votes · TMDB: {int(number(movie.get('tmdb_votes'))):,} votes")
        if text(movie.get("directors")):
            st.write("**Director:** " + text(movie.get("directors")))
        if text(movie.get("cast")):
            st.write("**Cast:** " + ", ".join(split_values(movie.get("cast"))[:8]))
        buttons = st.columns([1.6, 1, 1])
        if allow_recommend:
            buttons[0].button("Find similar movies →", key=f"detail_recommend_{int(movie['id'])}", type="primary", width="stretch", on_click=navigate, args=(int(movie["id"]),))
        else:
            buttons[0].caption("The starting point for your next watch.")
        buttons[1].link_button("TMDB ↗", f"https://www.themoviedb.org/movie/{int(movie['id'])}", width="stretch")
        if url := imdb_url(movie.get("imdb_id")):
            buttons[2].link_button("IMDb ↗", url, width="stretch")


def selected_detail(movies: pd.DataFrame, key: str) -> None:
    selected = st.session_state.get("detail_id")
    if selected is None:
        return
    match = movies.loc[movies["id"].eq(selected)]
    if match.empty:
        return
    with st.expander("A closer look · " + text(match.iloc[0]["title"]), expanded=True):
        detail_panel(match.iloc[0])
        st.button("Close details", key=f"close_{key}", on_click=lambda: st.session_state.pop("detail_id", None))


def card_grid(movies: pd.DataFrame, key: str, recommendations: bool = False) -> None:
    for start in range(0, len(movies), 4):
        columns = st.columns(4, gap="medium")
        for column, (_, movie) in zip(columns, movies.iloc[start:start + 4].iterrows()):
            with column:
                movie_card(movie, recommendations)
                st.button("Explore movie ↗", key=f"{key}_detail_{int(movie['id'])}", width="stretch", on_click=choose_detail, args=(int(movie["id"]),))


def discover_page(movies: pd.DataFrame) -> None:
    options = filters(movies, "discover")
    search_col, sort_col = st.columns([3, 1.25])
    query = search_col.text_input("Search the collection", placeholder="Search a title, actor, or director…", key="discover_search")
    sort = sort_col.selectbox("Sort by", ["Audience favourites", "Most voted", "Newest releases", "Highest IMDb rating", "Shortest runtime"], key="discover_sort")
    results = filtered(movies, options)
    if query.strip():
        results = results.loc[results["_search"].str.contains(query.casefold().strip(), regex=False, na=False)]
    sort_columns = {
        "Audience favourites": (["weighted_rating", "imdb_votes"], [False, False]),
        "Most voted": (["imdb_votes", "tmdb_votes"], [False, False]),
        "Newest releases": (["year", "imdb_votes"], [False, False]),
        "Highest IMDb rating": (["imdb_rating", "imdb_votes"], [False, False]),
        "Shortest runtime": (["runtime", "imdb_votes"], [True, False]),
    }
    if sort == "Shortest runtime":
        results = results.loc[results["runtime"].gt(0)]
    cols, asc = sort_columns[sort]
    results = results.sort_values(cols, ascending=asc, na_position="last", kind="stable")
    signature = (query, sort, tuple(options["genres"]), tuple(options["languages"]), options["years"], options["runtime"], options["min_rating"], options["min_votes"])
    if st.session_state.get("discover_signature") != signature:
        st.session_state["discover_page"] = 1
        st.session_state["discover_signature"] = signature
    selected_detail(movies, "discover")
    st.markdown('<div class="cm-section-label">THE COLLECTION</div>', unsafe_allow_html=True)
    st.subheader(f"{len(results):,} movies to explore")
    if sort == "Audience favourites":
        st.caption("A vote-adjusted ranking balances audience scores with the number of ratings behind them.")
    if results.empty:
        empty_state("No films found this time", "Try a shorter search or broaden your filters in the sidebar.")
        return
    total_pages = max(1, math.ceil(len(results) / 12))
    st.session_state["discover_page"] = min(st.session_state.get("discover_page", 1), total_pages)
    current = st.session_state["discover_page"]
    previous, page_input, following, _ = st.columns([1, 1.2, 1, 4])
    previous.button("← Previous", disabled=current == 1, on_click=change_page, args=(-1,), width="stretch")
    page_input.number_input("Page", min_value=1, max_value=total_pages, step=1, key="discover_page", label_visibility="collapsed")
    following.button("Next →", disabled=current == total_pages, on_click=change_page, args=(1,), width="stretch")
    current = st.session_state["discover_page"]
    st.caption(f"Page {current:,} of {total_pages:,} · {min((current - 1) * 12 + 1, len(results)):,}–{min(current * 12, len(results)):,} of {len(results):,} results")
    card_grid(results.iloc[(current - 1) * 12:current * 12], "discover")


def recommendations_page(movies: pd.DataFrame, stamp: int) -> None:
    options = filters(movies, "similar")
    st.markdown('<div class="cm-section-label">START WITH SOMETHING YOU LOVE</div>', unsafe_allow_html=True)
    search_col, choice_col = st.columns([1.3, 2])
    query = search_col.text_input("Find your starting movie", placeholder="Try Spirited Away, a director, or an actor…", key="seed_search")
    pool = movies
    if query.strip():
        pool = pool.loc[pool["_search"].str.contains(query.casefold().strip(), regex=False, na=False)]
    pool = pool.sort_values("imdb_votes", ascending=False).head(100)
    seed_id = st.session_state.get("seed_movie_id", 129)
    if not query.strip() and seed_id not in pool["id"].values:
        seed_row = movies.loc[movies["id"].eq(seed_id)]
        pool = pd.concat([seed_row, pool]).drop_duplicates("id").head(100)
    if pool.empty:
        empty_state("We couldn't find that starting movie", "Try a shorter title or another actor or director.")
        return
    choices = pool["id"].astype(int).tolist()
    labels = {int(row["id"]): f"{text(row['title'])} ({int(number(row['year'])) or 'year unknown'}) · {language_name(row['language'])}" for _, row in pool.iterrows()}
    initial = choices.index(seed_id) if seed_id in choices else 0
    selected = choice_col.selectbox("Choose a movie", choices, index=initial, format_func=lambda movie_id: labels[movie_id], key="seed_choice")
    st.session_state["seed_movie_id"] = selected
    movie = movies.loc[movies["id"].eq(selected)].iloc[0]
    with st.expander("Your starting movie · " + text(movie["title"]), expanded=True):
        detail_panel(movie, allow_recommend=False)
    with st.spinner("Finding the next chapter…"):
        engine = load_engine(stamp)
        low, high = options["years"]
        known_years = movies.loc[movies["year"].gt(0), "year"]
        year_min = low if not known_years.empty and low > known_years.min() else None
        year_max = high if not known_years.empty and high < known_years.max() else None
        results = engine.recommend(
            int(selected), top_n=8, language=options["languages"] or None, genres=options["genres"] or None,
            max_runtime=options["runtime"], year_min=year_min, year_max=year_max,
            min_rating=options["min_rating"], min_votes=options["min_votes"],
        )
    st.markdown('<div class="cm-section-label">FOLLOW THE CONNECTIONS</div>', unsafe_allow_html=True)
    st.subheader("Your next watch")
    st.caption("Stories, genres, and shared creators shape these matches. Similarity measures movie information; it does not predict how much you will like a film.")
    selected_detail(movies, "similar")
    if results.empty:
        empty_state("No matches with these filters", "Broaden your language, genre, year, or rating filters and try again.")
        return
    card_grid(results, f"similar_{selected}", recommendations=True)
    with st.expander("How these recommendations work"):
        st.write("CineMatch compares plot descriptions and available keywords, then adds shared genres and creators. Complete names are kept together so different people with the same first name are not treated as the same person.")
        st.write("Each explanation points to shared information in the catalogue. Your starting movie and records sharing its IMDb ID are excluded. The app uses movie details and your selected filters; it does not have individual users’ viewing histories.")


def comparison_page(movies: pd.DataFrame) -> None:
    options = filters(movies, "compare", comparison=True)
    results = filtered(movies, options, comparison=True).copy()
    if results.empty:
        empty_state("No movies meet both platforms’ thresholds", "Lower the minimum votes or broaden the other filters to explore more films.")
        return
    results["rating_gap"] = results["imdb_rating"] - results["tmdb_rating"]
    results["absolute_gap"] = results["rating_gap"].abs()
    metric_strip([
        (f"{len(results):,}", "Movies in this comparison", f"≥ {options['min_votes']:,} votes on each platform"),
        (f"{results['imdb_rating'].mean():.2f}", "Mean IMDb score", "Across the selected movies"),
        (f"{results['tmdb_rating'].mean():.2f}", "Mean TMDB score", "Across the selected movies"),
        (f"{results['absolute_gap'].median():.2f}", "Median score difference", "Absolute gap, out of 10"),
    ])
    st.subheader("Two perspectives, side by side")
    left, right = st.columns([1.2, 1])
    with left:
        sample = results.sort_values("imdb_votes", ascending=False).head(5000)
        scatter = px.scatter(sample, x="tmdb_rating", y="imdb_rating", color="rating_gap", render_mode="svg",
                             color_continuous_scale=["#8BA7F2", "#B6D0C8", TEAL], color_continuous_midpoint=0,
                             hover_name="title", hover_data={"year": True, "imdb_votes": ":,", "tmdb_votes": ":,", "rating_gap": ":.2f"},
                             labels={"tmdb_rating": "TMDB score", "imdb_rating": "IMDb score", "rating_gap": "IMDb − TMDB"})
        scatter.add_shape(type="line", x0=0, y0=0, x1=10, y1=10, line={"color": "#738798", "dash": "dot", "width": 1})
        scatter.update_traces(marker={"size": 6, "opacity": .6, "line": {"width": 0}})
        scatter.update_xaxes(range=[0, 10]); scatter.update_yaxes(range=[0, 10])
        scatter.update_layout(coloraxis_showscale=False)
        st.plotly_chart(chart_theme(scatter, 390), width="stretch", config={"displayModeBar": False})
        st.caption("The dotted line marks equal scores. Above it, IMDb is higher; below it, TMDB is higher." + (" Chart shows the 5,000 most-voted eligible movies." if len(results) > 5000 else ""))
    with right:
        view = st.selectbox("Explore the difference", ["Biggest difference", "Higher on IMDb", "Higher on TMDB", "Closest agreement"], key="comparison_view")
        if view == "Higher on IMDb":
            ranked = results.loc[results["rating_gap"].gt(0)].sort_values(["rating_gap", "imdb_votes"], ascending=[False, False])
        elif view == "Higher on TMDB":
            ranked = results.loc[results["rating_gap"].lt(0)].sort_values(["rating_gap", "tmdb_votes"], ascending=[True, False])
        elif view == "Closest agreement":
            ranked = results.sort_values(["absolute_gap", "imdb_votes"], ascending=[True, False])
        else:
            ranked = results.sort_values(["absolute_gap", "imdb_votes"], ascending=[False, False])
        top = ranked.head(10).copy()
        top["label"] = top["title"].str.slice(0, 36) + " (" + top["year"].astype(int).astype(str) + ")"
        top["higher"] = np.where(top["rating_gap"].ge(0), "IMDb higher", "TMDB higher")
        bars = px.bar(top.iloc[::-1], x="rating_gap", y="label", orientation="h", color="higher",
                      color_discrete_map={"IMDb higher": TEAL, "TMDB higher": "#8BA7F2"},
                      labels={"rating_gap": "IMDb score − TMDB score", "label": "", "higher": ""}, hover_name="title")
        bars.update_layout(showlegend=False)
        st.plotly_chart(chart_theme(bars, 338), width="stretch", config={"displayModeBar": False})
    st.markdown('<div class="cm-note">Different audiences and collection times can produce different scores. Vote thresholds reduce very small samples; they do not establish which rating is more accurate.</div>', unsafe_allow_html=True)
    table = ranked.head(200)[["title", "year", "imdb_rating", "tmdb_rating", "rating_gap", "imdb_votes", "tmdb_votes", "language"]].rename(columns={
        "title": "Movie", "year": "Year", "imdb_rating": "IMDb", "tmdb_rating": "TMDB", "rating_gap": "IMDb − TMDB",
        "imdb_votes": "IMDb votes", "tmdb_votes": "TMDB votes", "language": "Language",
    })
    table["Language"] = table["Language"].map(language_name)
    st.dataframe(table, hide_index=True, width="stretch", column_config={
        "IMDb": st.column_config.NumberColumn(format="%.1f"), "TMDB": st.column_config.NumberColumn(format="%.1f"),
        "IMDb − TMDB": st.column_config.NumberColumn(format="%+.2f"), "Year": st.column_config.NumberColumn(format="%d"),
    })
    st.caption(f"Showing the first {len(table):,} movies in this ranking. Both vote counts belong to the dataset snapshot.")


def insights_page(movies: pd.DataFrame) -> None:
    options = filters(movies, "insights")
    results = filtered(movies, options)
    if results.empty:
        empty_state("Nothing to chart with these filters", "Broaden your filters to explore a larger selection.")
        return
    years = results.loc[results["year"].gt(0), "year"]
    runtime = results.loc[results["runtime"].gt(0), "runtime"]
    metric_strip([
        (f"{len(results):,}", "Movies selected", "From the curated catalogue"),
        (f"{results['language'].nunique():,}", "Language codes", "Including source language labels"),
        (f"{runtime.median():.0f} min" if len(runtime) else "—", "Median runtime", "Known runtimes only"),
        (f"{int(years.min())}–{int(years.max())}" if len(years) else "—", "Release years", "Known dates only"),
    ])
    first, second = st.columns(2)
    with first:
        st.subheader("Cinema through the years")
        counts = years.astype(int).value_counts().sort_index().rename_axis("Year").reset_index(name="Movies")
        fig = px.area(counts, x="Year", y="Movies", color_discrete_sequence=[TEAL])
        fig.update_traces(line_width=2, fillcolor="rgba(92,224,195,.14)")
        st.plotly_chart(chart_theme(fig), width="stretch", config={"displayModeBar": False})
        st.caption("Release counts reflect the catalogue’s coverage, not every film produced worldwide.")
    with second:
        st.subheader("A world of genres")
        genres = results["_genres"].explode().value_counts().head(12).sort_values().rename_axis("Genre").reset_index(name="Movies")
        fig = px.bar(genres, x="Movies", y="Genre", orientation="h", color_discrete_sequence=[GOLD])
        st.plotly_chart(chart_theme(fig), width="stretch", config={"displayModeBar": False})
        st.caption("A movie can belong to more than one genre, so genre counts overlap.")
    third, fourth = st.columns(2)
    with third:
        st.subheader("Many languages, many stories")
        languages = results["language"].value_counts().head(12).rename_axis("Language").reset_index(name="Movies")
        languages["Language"] = languages["Language"].map(language_name)
        fig = px.bar(languages, x="Language", y="Movies", color_discrete_sequence=["#8BA7F2"])
        st.plotly_chart(chart_theme(fig), width="stretch", config={"displayModeBar": False})
    with fourth:
        st.subheader("Time for a movie")
        runtime_plot = runtime.loc[runtime.le(360)]
        fig = px.histogram(runtime_plot.to_frame("Runtime (minutes)"), x="Runtime (minutes)", nbins=45, color_discrete_sequence=[TEAL], labels={"count": "Movies"})
        fig.update_traces(marker_line_width=0, opacity=.85)
        st.plotly_chart(chart_theme(fig), width="stretch", config={"displayModeBar": False})
        st.caption("Chart shows known runtimes up to 360 minutes; longer titles remain in the catalogue.")
    with st.expander("Reported budgets and revenue"):
        financial = results.loc[results["budget"].gt(0) & results["revenue"].gt(0)]
        st.write(f"**{len(financial):,} of {len(results):,} selected movies** have positive reported values for both budget and revenue.")
        st.caption("This smaller subset may not represent the whole catalogue. Revenue minus production budget is not a complete measure of profit; these figures are not adjusted for inflation.")
        if financial.empty:
            st.info("No usable budget and revenue pairs in this selection.")
        else:
            sample = financial.sort_values("imdb_votes", ascending=False).head(5000)
            fig = px.scatter(sample, x="budget", y="revenue", log_x=True, log_y=True, hover_name="title", hover_data=["year"], render_mode="svg",
                             color_discrete_sequence=[GOLD], labels={"budget": "Reported budget (log scale)", "revenue": "Reported revenue (log scale)"})
            fig.update_traces(marker={"opacity": .6, "size": 6})
            st.plotly_chart(chart_theme(fig, 380), width="stretch", config={"displayModeBar": False})
            if len(financial) > 5000:
                st.caption("For clarity, the chart shows the 5,000 most-voted movies in this financial subset.")


def about(movies: pd.DataFrame, stats: dict) -> None:
    with st.expander("About the collection · data, methods, and credits"):
        raw_rows = stats_value(stats, ["source.raw_rows", "source.rows", "raw_rows", "original_rows", "input_rows", "raw.rows", "source_rows", "rows"], 443897)
        unique = stats_value(stats, ["raw.unique_tmdb_ids", "cleaned.unique_tmdb_ids", "audit.unique_tmdb_ids", "unique_tmdb_ids", "cleaned_unique_tmdb_ids"], 429764)
        st.write(f"CineMatch presents **{len(movies):,} curated movies** from a source containing **{int(raw_rows):,} rows** and **{int(unique):,} distinct TMDB IDs**. The deployed collection is a selection, not the complete source dataset.")
        st.write("The collection favours well-documented, widely rated movies while reserving space for language coverage. Only released records not flagged adult, with usable titles, plots and genres, are included. Language counts retain source codes, including records marked as having no spoken language.")
        st.write("Repeated TMDB records are resolved deterministically. Ambiguous IMDb-to-TMDB mappings are excluded from the deployed catalogue. Missing optional information stays missing, rather than becoming an invented value.")
        st.write("Recommendations compare movie information. Audience favourites use a vote-adjusted ranking. The ratings-comparison page requires valid scores and your chosen vote threshold on both platforms.")
        st.markdown("**Sources:** [Tejas Garg’s TMDB + IMDb Merged Movies Dataset on Kaggle](https://www.kaggle.com/datasets/ggtejas/tmdb-imdb-merged-movies-dataset) · [TMDB](https://www.themoviedb.org/) · [IMDb datasets](https://developer.imdb.com/non-commercial-datasets/)")
        st.caption("Source snapshot: Kaggle version 608, 6 December 2026. Metadata and ratings are a snapshot and can change. Poster images are served by TMDB; movie records do not establish current streaming availability. Source data is provided for non-commercial use under its applicable terms; see the repository’s data documentation for attribution and preparation details.")
    st.markdown(
        '<footer class="cm-footer"><div><strong>CineMatch</strong> · A little curiosity. A great next watch.</div>'
        '<div>Movie data & imagery: <a href="https://www.themoviedb.org/" target="_blank" rel="noopener noreferrer">TMDB</a> · '
        '<a href="https://www.imdb.com/" target="_blank" rel="noopener noreferrer">IMDb</a> · '
        '<a href="https://www.kaggle.com/datasets/ggtejas/tmdb-imdb-merged-movies-dataset" target="_blank" rel="noopener noreferrer">Kaggle</a></div></footer>', unsafe_allow_html=True,
    )


def main() -> None:
    if not CATALOGUE.is_file():
        st.title("CineMatch")
        empty_state("The collection is getting ready", "The movie catalogue is being prepared. Please refresh in a moment.")
        st.stop()
    stamp = CATALOGUE.stat().st_mtime_ns
    with st.spinner("Opening the movie collection…"):
        movies = load_catalogue(stamp)
        stats = load_stats(STATS.stat().st_mtime_ns if STATS.is_file() else 0)
    if movies.empty:
        empty_state("The collection is empty", "Please try again after the catalogue is updated.")
        st.stop()
    if "page" not in st.session_state:
        st.session_state["page"] = "Discover"
    page = st.session_state["page"]
    hero(movies, page)
    with st.container(key="primary_navigation"):
        page = st.radio("Explore CineMatch", PAGES, horizontal=True, key="page", label_visibility="collapsed")
    with st.sidebar:
        st.markdown('<div class="cm-brand"><div class="cm-mark">▶</div>Cine<span>Match</span></div>', unsafe_allow_html=True)
        st.caption(f"{len(movies):,} curated movies. One great next watch.")
        st.divider()
    if page == "Discover":
        discover_page(movies)
    elif page == "Similar Movies":
        recommendations_page(movies, stamp)
    elif page == "Ratings Comparison":
        comparison_page(movies)
    else:
        insights_page(movies)
    about(movies, stats)


if __name__ == "__main__":
    main()

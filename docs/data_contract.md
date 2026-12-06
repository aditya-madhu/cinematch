# CineMatch data and integration contract

The first release has Discover, Similar Movies, Ratings Comparison and Insights pages.
Source: the TMDB/IMDb CSV (or a ZIP containing that CSV), corresponding to Kaggle `ggtejas/tmdb-imdb-merged-movies-dataset`, version 608.

## Prepared catalogue

`data/movies.parquet` contains a deterministic, diverse catalogue of at most 50,000 released movies not flagged adult, with usable title, overview and genres. Exclude ambiguous IMDb-to-TMDB mappings from the deployed catalogue. Resolve repeated TMDB IDs with a documented deterministic rule. Preserve an audit of the full input in `data/stats.json` and `docs/data_report.md`. No raw dataset is committed.

Column contract:

| Column | Type / meaning |
| --- | --- |
| id | int64, unique TMDB ID |
| imdb_id | string, original tconst |
| title, original_title | string |
| overview, genres, keywords | string; genres is comma-separated; missing optional text is empty |
| cast, directors, writers | comma-separated names, missing optional text is empty |
| language | ISO language code from original_language |
| release_date | ISO date string, empty if unknown |
| year | integer, 0 if unknown |
| runtime | integer minutes, 0 if unknown |
| tmdb_rating, imdb_rating | float, NaN if unscored |
| tmdb_votes, imdb_votes | integer, 0 if unavailable |
| popularity | float |
| poster_path, backdrop_path | image paths, empty when absent |
| budget, revenue | integer reported values, 0 if unavailable |
| weighted_rating | float, vote-adjusted score for discovery sorting |
| rating_gap | imdb_rating - tmdb_rating, NaN if either absent |

Selection should retain the most-voted movies while reserving meaningful language coverage, then fill to the cap. All selection rules, source SHA-256, audit counts, and final coverage must be recorded. Distinguish raw rows, unique IDs and deployed catalogue size.

## Shared interfaces

Dependencies and deployment settings are pinned at the repository root.

- `cinematch_core/recommender.py`: `RecommendationEngine(movies)` builds sparse features offline. Production uses `RecommendationEngine.from_artifacts(movies, index_dir, catalogue_path)` to load the verified numeric/JSON index. `recommend(movie_id, top_n=8, language=None, genres=None, max_runtime=None, year_min=None, year_max=None, min_rating=0, min_votes=0)` returns a DataFrame of base movie columns plus `similarity` and `reason`. `baseline(movie_id, top_n=8)` returns the same shape. Candidate IDs must be unique; omit the seed and shared IMDb ID. Plot/keyword TF-IDF and structured genres/people use a sparse index with one-query scoring. `search_story(query, top_n=8)` is also available programmatically.
- `streamlit_app.py`: owns cached catalogue/stats loading and cached engine, UI and calls into recommender. Uses root-relative paths, no network metadata API requirement or secrets.
- `scripts/prepare_data.py`: command `python scripts/prepare_data.py --input PATH --output-dir data --max-movies 50000`; handles CSV or ZIP; outputs parquet, stats JSON and documented audit.
- `scripts/evaluate.py`: creates an evaluation report with query timings, automatic invariants, comparison to baseline and explicit limitations. Manual relevance judgement must not be fabricated.

The UI must label the displayed catalogue clearly and avoid claiming full-source coverage. It should offer missing-image fallbacks, HTML escaping, empty-state handling, accessible contrast, rating vote counts, external TMDB/IMDb links, and data/source attribution. Filters do not silently apply ratings-comparison thresholds to discovery. Financial charts describe only movies with reported positive financial values.

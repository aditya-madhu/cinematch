# Dataset and image attribution

## Source

The prepared movie catalogue is derived from **TMDB + IMDB Merged Movies Dataset** by **Tejas Garg (ggtejas)** on Kaggle:

- Dataset: https://www.kaggle.com/datasets/ggtejas/tmdb-imdb-merged-movies-dataset
- Source version: 608, downloaded 6 December 2026.
- Source file: `TMDB  IMDB Movies Dataset.csv`.
- Dataset listing's declared license: **Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International** — https://creativecommons.org/licenses/by-nc-sa/4.0/

`data/movies.parquet` is a cleaned, curated derivative of that dataset and is distributed under the same declared CC BY-NC-SA 4.0 terms. The original raw CSV is not included. Changes include identifier checks, canonical record selection, missing-value normalization, invalid-score handling, release/adult filtering, a deterministic language-aware selection, and vote-adjusted ranking fields. The source checksum and all selection rules are in `data/stats.json` and `docs/data_report.md`.

The source combines TMDB metadata (via asaniczka's TMDB Kaggle dataset) with IMDb's non-commercial datasets. The upstream providers' applicable rights and terms are not replaced by the repository's MIT code license:

- TMDB: https://www.themoviedb.org/terms-of-use
- IMDb non-commercial datasets: https://developer.imdb.com/non-commercial-datasets/
- Upstream TMDB dataset: https://www.kaggle.com/datasets/asaniczka/tmdb-movies-dataset-2023-930k-movies

This is a non-commercial educational/portfolio application. Source listing permissions should not be treated as a commercial data license.

## Images and scores

Movie posters and backdrops are served from TMDB's image service using the supplied paths. They are not covered by the application's MIT license. Movie artwork belongs to its respective rights holders. This product uses TMDB data and imagery but is not endorsed or certified by TMDB. IMDb ratings are credited to IMDb; this app is not affiliated with IMDb.

## Coverage and freshness

The catalogue is a selected snapshot, not a complete live movie database. A recent source version does not imply every metadata field was refreshed at that time. Both ratings and vote counts describe the source snapshot. Missing poster paths and unavailable remote images use a local fallback.

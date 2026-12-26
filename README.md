# 🎬 CineMatch

### Find your next great film—and see how two audiences rate it.

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Built_with-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Catalogue](https://img.shields.io/badge/Curated_catalogue-50%2C000-5CE0C3)](docs/data_report.md)
[![CI](https://github.com/aditya-madhu/cinematch/actions/workflows/ci.yml/badge.svg)](https://github.com/aditya-madhu/cinematch/actions/workflows/ci.yml)
[![Code license: MIT](https://img.shields.io/badge/Code_license-MIT-F2C76E)](LICENSE)

**[Open the live app](https://cinematch-aditya.streamlit.app/)** · [Source code](https://github.com/aditya-madhu/cinematch)

CineMatch turns a large, messy movie dataset into an interactive collection you can explore. Find a title, follow connections in its story and creators, compare IMDb and TMDB scores, and investigate the patterns across the catalogue.

The app combines **explainable content recommendations**, **two-platform rating comparisons**, and a **documented data preparation pipeline**. It runs without a movie-metadata API key or a user account; posters load from TMDB when an internet connection is available.

## Live app screenshots

Captured from the deployed Streamlit application.

![Discover page with catalogue filters](docs/images/discover.jpg)

![Spirited Away recommendations with metadata explanations](docs/images/similar_movies.jpg)

See the [deployment report](docs/deployment.md) for all four live views and the verified hosting configuration.

## Explore the app

| Page | What you can do |
| --- | --- |
| **Discover** | Search titles, actors, or directors. Filter by genre, original language, release year, runtime, rating, and votes. Browse paginated poster cards and open movie details. |
| **Similar Movies** | Choose a starting movie and explore eight recommendations, with explanations based on shared movie information. Apply your own language, genre, year, runtime, and rating preferences. |
| **Ratings Comparison** | Compare IMDb and TMDB scores, set minimum votes on both platforms, and explore agreement or disagreement through charts and a ranked table. |
| **Insights** | Explore release years, genres, language codes, and runtimes. An optional financial view shows only records with reported positive budget and revenue. |

Movie detail panels show the overview, cast, director, runtime, both ratings and vote counts, and links to the original TMDB and IMDb records. Missing posters and empty results have dedicated fallback states.

### When no films appear

| What you see | What to try |
| --- | --- |
| Discover finds no films | Try a shorter search and widen the release year range. Add filters back one at a time. |
| Similar Movies cannot find the starting movie | Search for part of the title or a cast member. Select the starting film before adjusting recommendation filters. |
| The starting movie appears but has no matches | Broaden the language or genre selection and lower the minimum rating. The starting movie itself is excluded. |
| Ratings Comparison has no rows | Lower **Minimum votes on each platform**. A film with many IMDb votes can still fall below the TMDB threshold. |

## A curated collection, with its preparation documented

The source is [TMDB + IMDb Merged Movies Dataset](https://www.kaggle.com/datasets/ggtejas/tmdb-imdb-merged-movies-dataset) by **Tejas Garg / ggtejas**, recorded as **Kaggle version 608**. The preparation cutoff is **6 December 2026**.

| Preparation stage | Records |
| --- | ---: |
| Raw source | 443,897 rows across 29 columns |
| Distinct TMDB IDs after repeated-record resolution | 429,764 |
| Eligible records before ambiguous mappings are excluded | 315,293 |
| Eligible records with unambiguous identifiers | 313,328 |
| Curated application catalogue | **50,000** |
| Curated movies with scores and at least 50 votes on both platforms | **26,786** |

The deployed catalogue retains **155 source language codes**, including legacy labels and records with no spoken language. This is a count of source codes, not a claim of 155 independently verified languages.

### How records are selected

- Repeated TMDB IDs are resolved with a deterministic rule that prefers eligible, more complete records. Titles alone are never used as identifiers.
- Ambiguous IMDb–TMDB mappings are excluded from the application catalogue. The pipeline records the affected identifiers and counts instead of claiming to repair them.
- Eligible records are released, explicitly not flagged adult, and have a usable title, overview, and genre. Known release dates after the cutoff are excluded.
- Up to 100 eligible records per language are reserved, then the remaining places are filled by vote activity. This keeps a broad language selection while favouring well-documented movies.
- Invalid or unscored ratings remain missing. Optional keywords, cast, images, and financial information are handled separately from catalogue eligibility.

Keywords are absent in **61.33%** of the raw source, so they are optional. Only **2.35%** of raw rows have positive reported values for both budget and revenue, which is why financial charts describe a smaller subset.

The raw CSV is not tracked in this repository. The prepared Parquet catalogue is approximately **14.7 MB**. See the [data preparation report](docs/data_report.md) for cleaning rules, missingness, identifier checks, coverage, and source checksums; [data/stats.json](data/stats.json) contains the machine-readable audit.

## How recommendations work

CineMatch is a **content-based recommender**: it compares movie information rather than learning from individual viewers’ watch histories.

| Feature group | Nominal contribution | Representation |
| --- | ---: | --- |
| Plot overview | 55% | TF-IDF text features |
| Available keywords | 10% | Separately normalized TF-IDF features |
| Genres | 25% | Structured genre features |
| Cast and directors | 10% | Complete names kept as structured features |

The available feature groups are normalized and combined in a sparse index. A query compares the selected movie with catalogue candidates, filters the results, and returns the strongest matches. The selected title and other records sharing its IMDb ID are excluded.

Explanations identify shared genres, creators, or other supported metadata. A similarity score describes resemblance between movie records; it is not a predicted audience rating or a probability that someone will enjoy a film.

The engine also includes a **genre baseline** that ranks shared-genre candidates by a vote-adjusted score. It provides a transparent reference point for evaluating the more detailed method.

### Designed for a large catalogue

- The index contains movie features, not a dense table of every movie pair.
- Prepared features are saved as numeric arrays, a sparse matrix, and JSON. **No pickle model is required.**
- Loading verifies the catalogue checksum, ordered movie IDs, and index asset checksums.
- Streamlit caches the catalogue and recommendation engine so normal interactions reuse prepared work.

## Architecture

```mermaid
flowchart TD
    A["Source CSV or ZIP"] --> B["Validate, clean, and curate"]
    B --> C["Catalogue · Parquet"]
    B --> D["Audit · JSON and report"]
    C --> E["Build sparse features"]
    E --> F["Index · arrays and JSON"]
    C --> G["Streamlit application"]
    F --> G
    C --> H["Evaluation and review"]
    F --> H
    D --> H
```

## Run locally

Use **Python 3.12** and Git. The prepared catalogue and index are included, so a normal app launch does not require downloading or processing the original dataset.

Clone the repository:

```bash
git clone https://github.com/aditya-madhu/cinematch.git
cd cinematch
```

### Windows · PowerShell

These commands use the virtual environment directly, so activating a PowerShell script is unnecessary:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

### macOS or Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

Open the local URL printed by Streamlit, normally `http://localhost:8501`.

## Reproduce the data and index

Download the source CSV or ZIP from the [Kaggle dataset page](https://www.kaggle.com/datasets/ggtejas/tmdb-imdb-merged-movies-dataset). For exact reproduction, use the recorded source version and verify the CSV SHA-256 in [data/stats.json](data/stats.json). A newer source version can produce different counts and recommendations.

With your virtual environment active, run:

```bash
python scripts/prepare_data.py --input "/path/to/dataset.zip" --output-dir data --max-movies 50000 --language-quota 100 --as-of 2026-12-06
python scripts/build_index.py
python scripts/evaluate.py
```

On Windows, replace `python` with `.\.venv\Scripts\python.exe` if you are using the direct-environment setup above. `prepare_data.py` also accepts the extracted CSV. Choose a different input path rather than committing the raw dataset.

The preparation step writes the catalogue, audit, aggregate summaries, and [data report](docs/data_report.md). The index step writes `data/index/`, including `features.npz`, numeric ID/IDF arrays, `terms.json`, and a checksum manifest. **Rebuild the index whenever the prepared catalogue changes.**

## Test and evaluate

Install development dependencies and run the checks:

**Windows PowerShell**

If you followed the Windows setup above, run these commands from the repository root. This keeps the evaluation script and pytest in the same environment as the app.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/evaluate.py
```

**macOS or Linux with the virtual environment activated**

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python scripts/evaluate.py
```

Tests exercise data preparation, recommendation invariants, missing information, candidate filters, and real Streamlit user journeys. App tests cover finding a known title, empty searches, opening details, generating recommendations, changing rating thresholds, and rendering the insights charts.

The evaluation script uses a diverse set of 20 catalogue titles and records query timings, result coverage, filter/self-match/duplicate checks, and the top-five results from both the content method and genre baseline. It writes:

- [docs/evaluation.md](docs/evaluation.md): readable methods, measurements, and review examples.
- [data/evaluation.json](data/evaluation.json): structured results for inspection or further analysis.

Use `python scripts/evaluate.py --fit` to benchmark rebuilding the index instead of loading the prepared artifacts. Measurements describe the evaluation environment; deployed performance can differ.

**Recommendation relevance is not the same as passing software checks.** The source has no independent relevance labels or individual user histories, so the project does not report recommendation accuracy, Precision@5, or NDCG.

A separate [exploratory metadata review](docs/relevance_review.md) inspected all 100 content-model results from the recorded 20-query evaluation. An automated reviewer classified **34 as strong, 47 as partial, and 19 as weak** connections using the stored movie metadata. These are qualitative judgments from a deliberately selected sample, not measurements of viewer satisfaction or general recommendation accuracy. The baseline was not comprehensively labeled, so this review does not establish that the content model outperforms it. The report includes concrete failure cases and identifies the exact evaluation snapshot it reviews.

The original evaluation JSON is preserved unchanged. Its `not_yet_judged` fields record the benchmark export state and do not include the later automated annotations, which are maintained in the separate review. Human preference judgments remain unavailable; a future comparison can collect blinded relevance judgments for both methods.

## Deploy on Streamlit Community Cloud

1. Push the application, pinned dependencies, prepared catalogue, and matching index to GitHub.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create an app from the repository.
3. Select the `main` branch and `streamlit_app.py` as the entry point.
4. Use **Python 3.12** in the deployment settings and deploy.

The app does not require secrets or a TMDB API key. If the catalogue is changed, regenerate its index and rerun tests before publishing the update.

## Project guide

| Path | Responsibility |
| --- | --- |
| [streamlit_app.py](streamlit_app.py) | Four-page application, filters, charts, and caching |
| [cinematch_core/](cinematch_core/) | Recommendation logic and presentation helpers |
| [scripts/prepare_data.py](scripts/prepare_data.py) | Reproducible cleaning, identifier checks, curation, and audit |
| [scripts/build_index.py](scripts/build_index.py) | Sparse index and checksum-manifest generation |
| [scripts/evaluate.py](scripts/evaluate.py) | Evaluation measurements and review examples |
| [data/](data/) | Curated catalogue, index, audit, and evaluation outputs |
| [tests/](tests/) | Data, recommender, and application checks |
| [docs/](docs/) | Data contract, preparation report, measured evaluation, and exploratory relevance review |
| [.github/workflows/ci.yml](.github/workflows/ci.yml) | Continuous integration |

## Scope and limitations

- The 50,000-record collection is curated from the source, with a preference for well-documented and widely rated titles. Language reservations improve coverage but do not eliminate selection bias.
- Source records can include shorts, TV movies, specials, and other titles beyond theatrical feature films. The supplied fields do not independently verify every title’s format.
- Metadata and ratings are a snapshot. A source version dated 2026 does not mean every underlying value was refreshed in 2026; the prepared catalogue’s known release dates currently extend through 2024.
- Lexical text similarity can miss paraphrases and descriptions in other languages. Genre and creator features add context but do not make the model understand a viewer’s personal taste.
- IMDb and TMDB scores reflect different audiences and possibly different collection times. A score gap does not establish which platform is correct.
- Financial records are incomplete and not adjusted for inflation. Revenue minus production budget is not actual profit.
- Poster availability depends on TMDB’s image service. The catalogue does not establish current streaming availability.

## Credits and licenses

**Application code and original documentation:** [MIT License](LICENSE), © 2026 Aditya Kumar Madhu.

**Movie data:** derived from Tejas Garg’s [TMDB + IMDb Merged Movies Dataset](https://www.kaggle.com/datasets/ggtejas/tmdb-imdb-merged-movies-dataset), whose listing declares **CC BY-NC-SA 4.0**. The prepared data retains those declared terms; the code’s MIT license does not relicense movie metadata or artwork.

Metadata and ratings are credited to **TMDB** and **IMDb**. Poster artwork belongs to its respective rights holders. This is a non-commercial educational/portfolio project and is not endorsed by either provider.

See [DATA_LICENSE.md](DATA_LICENSE.md) for the source, changes made, upstream terms, image attribution, and coverage notes.

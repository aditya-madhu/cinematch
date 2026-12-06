# Deployment and verification

Verified on **6 December 2026**.

- **Live application:** https://cinematch-aditya.streamlit.app/
- **Repository:** https://github.com/aditya-madhu/cinematch
- **Host:** Streamlit Community Cloud, workspace `aditya-madhu`
- **Branch and entry point:** `main` → `streamlit_app.py`
- **Runtime:** Python 3.12 (the deployment log reported 3.12.16)
- **Secrets:** none required
- **Functional code verified:** commit `86363e9b90a38ae93128bdbc72121de3ae9653a1`
- **Passing CI run for that code:** [Tests](https://github.com/aditya-madhu/cinematch/actions/runs/47656337183)

## Live browser checks

| Area | Observed result |
| --- | --- |
| Discover | The 50,000-record collection loaded with poster cards and sidebar filters. Searching for `Inception` returned the 2010 title, its runtime, and both ratings. |
| Similar Movies | The default *Spirited Away* query returned eight recommendations with titles, ratings, and explanations grounded in shared metadata. The seed itself was excluded. |
| Ratings Comparison | Both charts and the ranked table rendered. Raising the minimum votes on each platform from 50 to 100 changed the eligible count from 26,786 to 17,989. |
| Insights | Release-year, genre, language, and runtime charts rendered. The optional financial view displayed its positive-budget-and-revenue coverage of 8,661 out of 50,000 records and its scatter plot. |
| Public address | The deployment opened at the live URL above, without a viewer sign-in wall in the observed session. |

These checks describe the deployed snapshot, not a service-level or cross-device guarantee. Automated AppTest checks also cover empty searches, movie details, navigation into recommendations, and stricter vote thresholds.

## Compatibility fixes made during deployment

The first live ratings scatter exposed an unavailable WebGL context in the browser. Both scatter plots now explicitly render through SVG, while retaining interactivity and the 5,000-record chart caps. The AppTest suite inspects the emitted Plotly trace types to prevent accidental reintroduction of WebGL-only scatter plots.

Streamlit's initial deployment replaced PyArrow 26.0.1 with 24.0.0 as part of its compatibility handling. The repository now pins **PyArrow 24.0.0** directly, and the full test suite was rerun successfully against it. The prepared Parquet catalogue and checksum-verified index did not need to change.

## Automated verification

`python -m pytest -q` passed **27 tests** after the deployment fixes. GitHub Actions also passed dependency installation, the test suite, and Python syntax compilation. The suite covers the preparation pipeline, recommendation invariants and filters, safe artifact loading, and the actual Streamlit application against the shipped catalogue.

The separate [measured evaluation](evaluation.md) records 20 recommendation queries, with no seed, duplicate, or filter violations in that evaluation. The [exploratory relevance review](relevance_review.md) inspects 100 results and records semantic strengths and weaknesses. Software checks and these automated qualitative judgments do not establish human preference accuracy.

## Screenshots

The images below were captured from the running Community Cloud deployment. They are screenshots of observed application states, not design mockups.

### Discover

![Discover catalogue](images/discover.jpg)

### Similar Movies

![Spirited Away recommendations](images/similar_movies.jpg)

### Ratings Comparison

![Ratings comparison with a 100-vote minimum on each platform](images/ratings_comparison.jpg)

### Insights

![Catalogue insights](images/insights.jpg)

## Maintaining the deployment

Changes pushed to `main` are connected to this Community Cloud app. Check the GitHub Actions result and the live app after updates. If the catalogue changes, rebuild the matching index with `python scripts/build_index.py` and run the tests before publishing; the loader verifies that the catalogue and index belong together.

The source CSV and ZIP are intentionally absent from the repository. Use the source version and checksum documented in the [data report](data_report.md) when reproducing the prepared catalogue. Movie metadata, ratings, and posters retain the terms explained in [DATA_LICENSE.md](../DATA_LICENSE.md).

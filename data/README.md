# Prepared movie catalogue

`movies.parquet` contains **50,000 curated movies** from a source CSV of 443,897 records. It is the data served by the app, not a complete live movie database.

The preparation script selects one canonical record per TMDB ID, excludes ambiguous IMDb mappings, requires released titles not flagged adult with usable plot/genre metadata, reserves up to 100 records per eligible language code, and fills remaining places by a documented vote-activity heuristic.

- `stats.json`: source provenance, SHA-256 checksums, complete missing-value and identifier audit, curation rules, and prepared-schema information.
- `aggregates.json`: aggregate source/catalogue comparisons.
- `index/`: safe, precomputed sparse recommendation features and their verification manifest.
- `evaluation.json`: measured evaluation results and query examples.

The raw CSV/ZIP is not distributed here. See [the preparation report](../docs/data_report.md), [reproduction instructions](../README.md), and [dataset attribution and terms](../DATA_LICENSE.md).

Source: [TMDB + IMDb Merged Movies Dataset by Tejas Garg](https://www.kaggle.com/datasets/ggtejas/tmdb-imdb-merged-movies-dataset), version 608. The prepared data follows the source listing's declared **CC BY-NC-SA 4.0** terms; the separate MIT software license does not apply to movie data or imagery.

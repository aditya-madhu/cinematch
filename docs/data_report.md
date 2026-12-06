# CineMatch data preparation report

Source: [TMDB + IMDb Merged Movies Dataset](https://www.kaggle.com/datasets/ggtejas/tmdb-imdb-merged-movies-dataset), recorded Kaggle version **608**.
Eligibility cutoff: **2026-12-06**. Counts below describe this fixed source snapshot.

## Scope and coverage

| Stage | Records |
| --- | ---: |
| Raw source rows | 443,897 |
| Distinct TMDB IDs | 429,764 |
| Canonical records after repeated-ID resolution | 429,764 |
| Eligible records before mapping quarantine | 315,293 |
| Eligible records excluded for ambiguous identifiers | 1,965 |
| Eligible, unambiguous catalogue before curation | 313,328 |
| Deployed catalogue | 50,000 |

The deployed app is a curated catalogue, not a claim of complete film coverage. The raw input is not included in the repository.

## Cleaning rules

1. Parse the CSV strictly. Missing optional text becomes an empty string; whitespace and control characters are normalized.
2. Require positive integer TMDB identifiers and IMDb identifiers matching `tt` followed by digits. For repeated TMDB IDs, prefer a record meeting eligibility rules, then the most nonempty descriptive fields, then longer combined cast/crew/keyword metadata, then higher combined vote activity, then the earliest source row. This retains a richer source variant without merging unrelated records.
3. Quarantine all identifiers whose TMDB-to-IMDb or IMDb-to-TMDB mapping is not one-to-one. This excludes questionable mappings rather than claiming to repair them.
4. Keep records marked `Released` and explicitly `adult=False`, with a nonempty title, a non-placeholder overview of at least 30 characters, and at least one genre. The adult flag is not an age suitability certification.
5. Parse release dates with an explicit year-month-day format. Unknown or invalid dates become empty with year 0; known dates after the cutoff are excluded.
6. Ratings are usable only if greater than 0, no greater than 10, and accompanied by positive votes. Missing scores remain missing, not zero-star ratings. Negative, invalid or absent nonnegative numeric values become 0, representing unavailable values for runtime and finances.
7. Preserve both rating sources separately. The rating gap is IMDb minus TMDB; it does not establish which audience is correct.

## Identifier audit

- Repeated TMDB-ID occurrences: **14,133**.
- Repeated IMDb-ID occurrences: **17,265**.
- Duplicate whole-row hashes: **0** (pandas row hashes across every source column; a diagnostic, not the canonical selection rule).
- TMDB IDs linked to multiple IMDb IDs: **0**.
- IMDb IDs linked to multiple TMDB IDs: **1,435**.

## Curation and ranking

The cap is **50,000** records. Reserve up to **100** eligible records per known language, ordered by vote activity, then fill the remaining places from the global ranking. This reserved **7,661** records and filled **42,339** additional places. The deployed catalogue contains **155** language codes.

Activity is `imdb_votes + 10 * tmdb_votes`; ties use the smaller TMDB ID. This is a reproducible curation heuristic, not a claim that one IMDb vote equals a fraction of a TMDB vote. Curation still favors well-documented and widely rated films; the language reservation only reduces that effect.

Discovery's weighted score shrinks each available rating toward its eligible-catalogue mean, using 50 prior TMDB votes and 500 prior IMDb votes, then averages the available adjusted scores. A movie with neither usable score receives sorting score 0, but its public scores remain missing.

## Missingness in the full source

| Field | Missing rows | Share |
| --- | ---: | ---: |
| overview | 45,067 | 10.15% |
| genres | 83,945 | 18.91% |
| keywords | 272,221 | 61.33% |
| cast | 69,671 | 15.70% |
| directors | 9,995 | 2.25% |
| writers | 64,864 | 14.61% |
| poster_path | 79,492 | 17.91% |
| release_date | 25,493 | 5.74% |

Keywords are optional: requiring them would remove most of the source. Recommendation eligibility differs from two-platform rating-comparison eligibility.

## Ratings and finances

The deployed catalogue contains **26,786** movies with usable scores and at least 50 votes on each platform, and **17,989** with at least 100 on each. Vote thresholds are heuristics, not guarantees of statistical reliability.

Only **10,432** raw rows (2.35%) report positive budget and revenue. Financial charts concern that selected subset; revenue minus budget is not actual profit. Currency, collection timing and costs are not independently verified.

## Leading languages in the deployed catalogue

| Language code | Movies |
| --- | ---: |
| en | 29,124 |
| fr | 2,759 |
| hi | 1,493 |
| ja | 1,481 |
| it | 1,386 |
| es | 1,206 |
| de | 883 |
| ru | 596 |
| tr | 594 |
| ko | 593 |
| ta | 527 |
| zh | 510 |
| sv | 438 |
| te | 435 |
| ml | 380 |
| cn | 378 |
| pt | 321 |
| pl | 278 |
| nl | 267 |
| da | 245 |

## Reproduction

```bash
python scripts/prepare_data.py --input /path/to/dataset.zip --output-dir data --max-movies 50000 --language-quota 100 --as-of 2026-12-06
```

The command also accepts the extracted CSV. It audits the full file, selects a bounded candidate pool, writes compressed Parquet, validates the schema and unique identifiers, and writes `data/stats.json` plus this report.

- CSV byte count: `282141209`
- CSV SHA-256: `c298aa5d4be9aee507e24b1569e063de7a50005976b1aee389e5addd63f1376a`
- Input SHA-256: `9d399f2c74fefa79a2845d73313f9941c9f3fc3b95bec5c96952aa769511d187`

## Source terms and limitations

Kaggle lists the merged dataset as CC BY-NC-SA 4.0. Underlying metadata is credited to TMDB and IMDb; their respective usage terms continue to apply. This is a noncommercial portfolio demonstration. The source snapshot has no individual users' watch histories or review-text field. Its ratings and popularity values need not all have been collected at the same time. No movie-level recommendation relevance labels are supplied.

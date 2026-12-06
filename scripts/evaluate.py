#!/usr/bin/env python3
"""Evaluate retrieval behavior without inventing user-preference ground truth.

Run from the repository root: python scripts/evaluate.py
Writes measured timings, invariants, and top-five examples for relevance review.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import resource
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cinematch_core.recommender import RecommendationEngine  # noqa: E402


def choose_queries(movies: pd.DataFrame, count: int = 20) -> pd.DataFrame:
    """Deterministic anchors plus language, era and voting-volume coverage."""
    chosen: list[int] = []
    anchors = ["Inception", "Spirited Away", "3 Idiots", "Parasite", "Amélie", "City of God", "Seven Samurai", "The Godfather"]
    title = movies["title"].fillna("").str.casefold()
    ranked = movies.sort_values(["imdb_votes", "tmdb_votes", "id"], ascending=[False, False, True])
    for anchor in anchors:
        matches = ranked.loc[title.reindex(ranked.index).eq(anchor.casefold())]
        if len(matches):
            chosen.append(int(matches.iloc[0]["id"]))
    represented = set(movies.loc[movies["id"].isin(chosen), "language"])
    for language in movies["language"].value_counts().index:
        if language in represented:
            continue
        group = ranked[ranked["language"].eq(language)]
        if len(group) < 40:
            continue
        # A mid-ranked title adds cases beyond internationally famous films.
        row = group.iloc[min(len(group) - 1, max(0, len(group) // 3))]
        chosen.append(int(row["id"]))
        represented.add(language)
        if len(chosen) >= min(count, 14):
            break
    for lower, upper in [(1900, 1949), (1950, 1969), (1970, 1989), (1990, 2009), (2010, 2029)]:
        group = ranked[ranked["year"].between(lower, upper) & ~ranked["id"].isin(chosen)]
        if len(group):
            row = group.iloc[min(len(group) - 1, len(group) // 2)]
            chosen.append(int(row["id"]))
        if len(chosen) >= count:
            break
    remaining = ranked[~ranked["id"].isin(chosen)]
    if len(chosen) < count and len(remaining):
        sampled = remaining.sample(n=min(count - len(chosen), len(remaining)), random_state=42)
        chosen.extend(int(x) for x in sampled["id"])
    return movies.set_index("id", drop=False).loc[list(dict.fromkeys(chosen))[:count]].reset_index(drop=True)


def record(row: pd.Series) -> dict:
    result = {
        "id": int(row["id"]),
        "title": str(row["title"]),
        "year": int(row.get("year", 0)),
        "language": str(row.get("language", "")),
        "genres": str(row.get("genres", "")),
        "overview_excerpt": str(row.get("overview", ""))[:300],
    }
    if "similarity" in row:
        result["similarity"] = round(float(row["similarity"]), 6)
        result["reason"] = str(row["reason"])
    return result


def validate(seed: pd.Series, result: pd.DataFrame) -> list[str]:
    problems = []
    if int(seed["id"]) in result["id"].tolist():
        problems.append("seed_returned")
    if result["id"].duplicated().any():
        problems.append("duplicate_tmdb_id")
    if "imdb_id" in result:
        nonempty = result[result["imdb_id"].fillna("").ne("")]
        if nonempty["imdb_id"].duplicated().any():
            problems.append("duplicate_imdb_id")
        if seed.get("imdb_id") and result["imdb_id"].eq(seed["imdb_id"]).any():
            problems.append("seed_imdb_returned")
    if not result["similarity"].between(0, 1).all():
        problems.append("invalid_similarity")
    if result["reason"].fillna("").eq("").any():
        problems.append("missing_explanation")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data/movies.parquet")
    parser.add_argument("--output", type=Path, default=ROOT / "data/evaluation.json")
    parser.add_argument("--report", type=Path, default=ROOT / "docs/evaluation.md")
    parser.add_argument("--index-dir", type=Path, default=ROOT / "data/index")
    parser.add_argument("--fit", action="store_true", help="Benchmark offline feature fitting instead of loading shipped assets.")
    parser.add_argument("--queries", type=int, default=20)
    args = parser.parse_args()

    # Serial column decoding limits temporary Arrow allocations on small hosts.
    movies = pd.read_parquet(args.data, use_threads=False)
    started = time.perf_counter()
    engine = RecommendationEngine(movies) if args.fit else RecommendationEngine.from_artifacts(movies, args.index_dir, args.data)
    initialization_elapsed = time.perf_counter() - started
    seeds = choose_queries(movies, args.queries)
    results = []
    times, baseline_times = [], []
    unique_recommendations = set()
    violations: list[dict] = []
    for _, seed in seeds.iterrows():
        before = time.perf_counter()
        recommendations = engine.recommend(int(seed["id"]), top_n=5)
        elapsed = 1000 * (time.perf_counter() - before)
        before = time.perf_counter()
        baseline = engine.baseline(int(seed["id"]), top_n=5)
        baseline_elapsed = 1000 * (time.perf_counter() - before)
        times.append(elapsed)
        baseline_times.append(baseline_elapsed)
        unique_recommendations.update(int(x) for x in recommendations["id"])
        for method, frame in [("model", recommendations), ("baseline", baseline)]:
            issues = validate(seed, frame)
            if issues:
                violations.append({"seed_id": int(seed["id"]), "method": method, "issues": issues})

        filtered = engine.recommend(int(seed["id"]), top_n=5, language=str(seed["language"]),
                                    max_runtime=150, year_min=1950, year_max=2026, min_rating=6, min_votes=50)
        issues = validate(seed, filtered)
        if len(filtered):
            effective_rating = filtered["imdb_rating"].where(filtered["imdb_rating"].gt(0), filtered["tmdb_rating"])
            effective_votes = filtered["imdb_votes"].where(filtered["imdb_rating"].gt(0), filtered["tmdb_votes"])
            if not filtered["language"].eq(seed["language"]).all():
                issues.append("language_filter")
            if not filtered["runtime"].between(1, 150).all():
                issues.append("runtime_filter")
            if not filtered["year"].between(1950, 2026).all():
                issues.append("year_filter")
            if not effective_rating.ge(6).all() or not effective_votes.ge(50).all():
                issues.append("rating_or_vote_filter")
        if issues:
            violations.append({"seed_id": int(seed["id"]), "method": "filtered", "issues": issues})
        shared = len(set(recommendations["id"]) & set(baseline["id"]))
        results.append({
            "query": record(seed),
            "content_model_ms": round(elapsed, 2),
            "baseline_ms": round(baseline_elapsed, 2),
            "top5_overlap_with_baseline": shared,
            "filtered_result_count": len(filtered),
            "recommendations": [record(row) for _, row in recommendations.iterrows()],
            "baseline": [record(row) for _, row in baseline.iterrows()],
            "relevance_review": {"status": "not_yet_judged", "note": "Examples are available for review; no human preference labels are assumed."},
        })

    payload = {
        "schema_version": 1,
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "catalogue_rows": len(movies),
        "index_mode": "offline_fit" if args.fit else "verified_precomputed_assets",
        "selection": "Eight recognizable anchors where available, additional languages, different eras and a seeded fill; not a random test split.",
        "method": {"name": "Sparse content similarity", "overview_weight": 0.55, "keyword_weight": 0.10, "genre_weight": 0.25, "people_weight": 0.10,
                   "overview_max_features": 20000, "keyword_max_features": 8000, "text_ngram_range": [1, 1], "baseline": "Shared genres, then vote-adjusted rating"},
        "metrics": {
            "query_count": len(seeds),
            "queries_with_five_results": sum(len(r["recommendations"]) == 5 for r in results),
            "unique_recommended_movies": len(unique_recommendations),
            "invariant_violations": len(violations),
            "index_build_seconds": round(engine.fit_seconds, 3),
            "initialization_seconds": round(initialization_elapsed, 3),
            "index_load_seconds": round(engine.load_seconds, 3) if engine.was_loaded else None,
            "median_query_ms": round(float(np.median(times)), 2) if times else None,
            "p95_query_ms": round(float(np.percentile(times, 95)), 2) if times else None,
            "median_baseline_ms": round(float(np.median(baseline_times)), 2) if times else None,
            "mean_top5_overlap_with_baseline": round(float(np.mean([r["top5_overlap_with_baseline"] for r in results])), 3) if results else None,
            "sparse_index_mib": round(engine.index_bytes / (1024 ** 2), 2),
            "feature_count": int(engine.feature_shape[1]),
            "peak_process_rss_mib_linux": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 2),
        },
        "limitations": [
            "This catalogue has no user-level preferences or interaction history. Retrieval accuracy and user satisfaction are not measured.",
            "Overlap with the genre baseline is a descriptive comparison, not a relevance score.",
            "Sparse index size excludes the dataframe, fitting intermediates, Python runtime and application overhead.",
            "Timings describe this evaluation environment and do not guarantee deployed-host performance.",
            "English stop words and lexical matching can miss paraphrases and descriptions in other languages.",
        ],
        "versions": {name: importlib.metadata.version(name) for name in ["numpy", "pandas", "scipy", "scikit-learn"]},
        "violations": violations,
        "examples": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    m = payload["metrics"]
    lines = [
        "# Recommendation evaluation", "",
        "This report is generated by `python scripts/evaluate.py`. It records measured behavior and prepares examples for relevance review; it does not invent user-preference labels.", "",
        "## Measured results", "",
        "| Measurement | Result |", "| --- | ---: |",
        f"| Catalogue size | {len(movies):,} |",
        f"| Diverse seed queries | {m['query_count']} |",
        f"| Queries returning five results | {m['queries_with_five_results']} |",
        f"| Duplicate, self-match or filter violations | {m['invariant_violations']} |",
        f"| Offline index build (recorded by builder) | {m['index_build_seconds']} seconds |",
        f"| Index initialization in this run | {m['initialization_seconds']} seconds |",
        f"| Median content query | {m['median_query_ms']} ms |",
        f"| 95th-percentile content query | {m['p95_query_ms']} ms |",
        f"| Median genre-baseline query | {m['median_baseline_ms']} ms |",
        f"| Sparse feature storage | {m['sparse_index_mib']} MiB |",
        f"| Peak evaluation process RSS (Linux) | {m['peak_process_rss_mib_linux']} MiB |", "",
        "The default evaluation loads the exact shipped index after catalogue, row-order and artifact-integrity checks. It does not fit a vocabulary. The index stores movie features, not all pairwise similarities. Peak RSS includes input data, imports and loading/verification overhead; hosted performance can differ. Use `--fit` to benchmark offline fitting separately.", "",
        "## Method and interpretation", "",
        "The content model combines separately normalized word-unigram plot TF-IDF (55%) and keyword TF-IDF (10%), structured genres (25%), and complete cast/director names (10%). Separate plot and keyword blocks prevent long keyword lists from overwhelming the story. Unigrams limit temporary vocabulary memory during offline fitting; person names remain complete structured features. The baseline selects shared-genre movies and orders them by vote-adjusted rating. Missing feature blocks are handled by normalization.", "",
        f"Mean top-five overlap with the baseline: **{m['mean_top5_overlap_with_baseline']} movies**. This describes how results differ; it is not evidence that either ranking is better.", "",
        "Checks cover self matches, repeated movie/IMDb identifiers, score bounds, explanations, and language/runtime/year/rating/vote filters. The seed set intentionally covers languages, eras and different voting volumes.", "",
        "## Relevance review", "",
        "No Precision@5, NDCG or recommendation accuracy is reported because the catalogue supplies no independent relevance labels. The JSON contains seed descriptions, both methods' top-five results, and their explanations.", "",
        "A separate [exploratory automated metadata review](relevance_review.md) records qualitative annotations for its own specified evaluation snapshot. It applies only to the catalogue and evaluation checksums recorded there; regenerated reports may contain different examples. That review is not a blind human assessment or a user-preference evaluation, and it does not establish superiority over the baseline.", "",
        "The JSON's per-example `relevance_review.status = \"not_yet_judged\"` values record the benchmark export state and do not embed annotations from a separate review. Human preference judgments remain unavailable; a future evaluation can collect blinded relevance judgments for both methods.", "",
        "| Seed | Language | Content model top five | Genre baseline top five |",
        "| --- | --- | --- | --- |",
    ]
    def safe(value: object) -> str:
        return str(value).replace("|", "\\|").replace("\n", " ")
    for example in results:
        query = example["query"]
        model_titles = "; ".join(f"{r['title']} ({r['year'] or '?'})" for r in example["recommendations"])
        baseline_titles = "; ".join(f"{r['title']} ({r['year'] or '?'})" for r in example["baseline"])
        lines.append(f"| {safe(query['title'])} ({query['year']}) | {safe(query['language'])} | {safe(model_titles)} | {safe(baseline_titles)} |")
    lines += ["", "## Limits", ""] + ["- " + limit for limit in payload["limitations"]] + ["", "Full structured results: [`data/evaluation.json`](../data/evaluation.json).", ""]
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"metrics": m, "outputs": [str(args.output), str(args.report)]}, indent=2))
    if violations:
        raise SystemExit("Evaluation found invariant failures; see the generated report.")


if __name__ == "__main__":
    main()

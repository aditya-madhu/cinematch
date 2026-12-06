#!/usr/bin/env python3
"""Reproduce CineMatch's curated catalogue from the supplied Kaggle CSV or ZIP.

The original CSV is never copied into the repository. A two-pass process audits
the entire input, chooses canonical identifiers, then keeps only a bounded pool
of candidates for the deployed catalogue.
"""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import date
import hashlib
import json
from pathlib import Path
import time
import zipfile

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
SOURCE_URL = "https://www.kaggle.com/datasets/ggtejas/tmdb-imdb-merged-movies-dataset"
SOURCE_VERSION = 608
DEFAULT_AS_OF = "2026-12-06"
CHUNK_SIZE = 25000
REQUIRED = {
    "id", "title", "tconst", "status", "adult", "overview", "genres",
    "original_title", "original_language", "release_date", "runtime",
    "vote_average", "vote_count", "averageRating", "numVotes", "budget",
    "revenue", "popularity", "cast", "directors", "writers", "keywords",
    "poster_path", "backdrop_path",
}
TEXT_RENAME = {
    "title": "title", "original_title": "original_title", "overview": "overview",
    "genres": "genres", "keywords": "keywords", "cast": "cast",
    "directors": "directors", "writers": "writers", "poster_path": "poster_path",
    "backdrop_path": "backdrop_path", "tconst": "imdb_id",
    "original_language": "language",
}
FINAL_COLUMNS = [
    "id", "imdb_id", "title", "original_title", "overview", "genres", "keywords",
    "cast", "directors", "writers", "language", "release_date", "year", "runtime",
    "tmdb_rating", "tmdb_votes", "imdb_rating", "imdb_votes", "popularity",
    "poster_path", "backdrop_path", "budget", "revenue", "weighted_rating", "rating_gap",
]
PLOT_PLACEHOLDERS = {
    "no overview found", "no overview found.", "no overview available",
    "no overview available.", "plot unknown", "plot unknown.", "n/a", "unknown",
}


@contextmanager
def open_csv(path: Path):
    """Read one CSV without extracting an archive's member paths."""
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            members = [m for m in archive.infolist()
                       if not m.is_dir() and m.filename.lower().endswith(".csv")]
            if len(members) != 1:
                raise ValueError(f"Expected one CSV in the ZIP; found {len(members)}.")
            with archive.open(members[0]) as stream:
                yield stream, members[0].filename, members[0].file_size
    elif path.suffix.lower() == ".csv":
        with path.open("rb") as stream:
            yield stream, path.name, path.stat().st_size
    else:
        raise ValueError("Input must be a CSV or a ZIP containing exactly one CSV.")


def source_hashes(path: Path) -> dict:
    def digest(stream) -> str:
        result = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
        return result.hexdigest()

    with path.open("rb") as stream:
        container_sha = digest(stream)
    with open_csv(path) as (stream, name, size):
        csv_sha = digest(stream)
    return {
        "filename": name, "csv_bytes": size, "csv_sha256": csv_sha,
        "input_filename": path.name, "input_bytes": path.stat().st_size,
        "input_sha256": container_sha,
    }


def chunks(path: Path):
    with open_csv(path) as (stream, _, __):
        yield from pd.read_csv(stream, dtype="string", chunksize=CHUNK_SIZE)


def text(series: pd.Series) -> pd.Series:
    return (series.fillna("").str.replace(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", regex=True)
            .str.replace(r"\s+", " ", regex=True).str.strip())


def numbers(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").astype("float64").replace([np.inf, -np.inf], np.nan)


def integer_values(series: pd.Series) -> pd.Series:
    values = numbers(series).fillna(0).clip(lower=0, upper=np.iinfo(np.int64).max // 2)
    return values.astype("int64")


def clean_chunk(raw: pd.DataFrame, start: int, as_of: pd.Timestamp) -> pd.DataFrame:
    missing = REQUIRED.difference(raw.columns)
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(sorted(missing)))
    data = pd.DataFrame(index=raw.index)
    for old, new in TEXT_RENAME.items():
        data[new] = text(raw[old])
    data["id"] = integer_values(raw["id"])
    data["language"] = data["language"].str.lower().replace("", "und")
    data["genres"] = data["genres"].map(
        lambda value: ", ".join(dict.fromkeys(x.strip() for x in value.split(",") if x.strip()))
    ).astype("string")
    parsed_dates = pd.to_datetime(raw["release_date"], format="%Y-%m-%d", errors="coerce")
    data["release_date"] = parsed_dates.dt.strftime("%Y-%m-%d").fillna("").astype("string")
    data["year"] = parsed_dates.dt.year.fillna(0).astype("int16")
    data["runtime"] = integer_values(raw["runtime"]).clip(upper=np.iinfo(np.int32).max).astype("int32")
    for old, new in [("vote_count", "tmdb_votes"), ("numVotes", "imdb_votes")]:
        data[new] = integer_values(raw[old])
    for old, new, votes in [("vote_average", "tmdb_rating", "tmdb_votes"),
                            ("averageRating", "imdb_rating", "imdb_votes")]:
        rating = numbers(raw[old])
        data[new] = rating.where(rating.gt(0) & rating.le(10) & data[votes].gt(0)).astype("float32")
    data["budget"] = integer_values(raw["budget"])
    data["revenue"] = integer_values(raw["revenue"])
    data["popularity"] = numbers(raw["popularity"]).fillna(0).clip(lower=0).astype("float32")
    data["_row"] = np.arange(start, start + len(raw), dtype=np.int64)
    data["_engagement"] = data["imdb_votes"].astype("float64") + 10.0 * data["tmdb_votes"]
    data["_released"] = text(raw["status"]).str.casefold().eq("released")
    data["_not_adult"] = text(raw["adult"]).str.casefold().eq("false")
    data["_usable_plot"] = data["overview"].str.len().ge(30) & ~data["overview"].str.casefold().isin(PLOT_PLACEHOLDERS)
    data["_usable_genres"] = data["genres"].ne("")
    data["_date_allowed"] = parsed_dates.isna() | parsed_dates.le(as_of)
    original_id = numbers(raw["id"])
    data["_valid_keys"] = (data["id"].gt(0) & original_id.mod(1).eq(0)
                           & data["imdb_id"].str.fullmatch(r"tt\d+"))
    data["_eligible"] = (data["_valid_keys"] & data["_released"] & data["_not_adult"]
                         & data["title"].ne("") & data["_usable_plot"]
                         & data["_usable_genres"] & data["_date_allowed"])
    completeness = ["overview", "genres", "keywords", "cast", "directors", "writers", "poster_path", "release_date"]
    data["_completeness"] = data[completeness].ne("").sum(axis=1).astype("uint8")
    data["_metadata_size"] = sum(data[name].str.len() for name in ["cast", "directors", "writers", "keywords"]).astype("int32")
    return data


def audit_source(path: Path, as_of: pd.Timestamp) -> tuple[dict, pd.DataFrame]:
    missing, languages, statuses, numeric_invalid = Counter(), Counter(), Counter(), Counter()
    metadata, row_hashes = [], []
    total = 0
    columns = []
    positive_budget = positive_revenue = positive_both = 0
    invalid_dates = 0
    keep = ["id", "imdb_id", "language", "year", "runtime", "genres", "budget", "revenue",
            "tmdb_rating", "imdb_rating", "tmdb_votes", "imdb_votes", "_row", "_engagement",
            "_completeness", "_metadata_size", "_eligible", "_valid_keys", "_released", "_not_adult",
            "_usable_plot", "_usable_genres", "_date_allowed"]
    for raw in chunks(path):
        if not columns:
            columns = list(raw.columns)
        cleaned = clean_chunk(raw, total, as_of)
        total += len(raw)
        missing.update({name: int(n) for name, n in raw.isna().sum().items()})
        languages.update(text(raw["original_language"]).replace("", "und").tolist())
        statuses.update(text(raw["status"]).tolist())
        for name in ["id", "runtime", "vote_average", "vote_count", "averageRating", "numVotes", "budget", "revenue"]:
            numeric_invalid[name] += int((raw[name].notna() & numbers(raw[name]).isna()).sum())
        invalid_dates += int((raw["release_date"].notna() & cleaned["release_date"].eq("")).sum())
        positive_budget += int(cleaned["budget"].gt(0).sum())
        positive_revenue += int(cleaned["revenue"].gt(0).sum())
        positive_both += int((cleaned["budget"].gt(0) & cleaned["revenue"].gt(0)).sum())
        row_hashes.append(pd.util.hash_pandas_object(raw, index=False).to_numpy())
        metadata.append(cleaned[keep])
    if not total:
        raise ValueError("The input has no movie records.")
    records = pd.concat(metadata, ignore_index=True)
    hashes = np.concatenate(row_hashes)
    audit = {
        "rows": total, "column_count": len(columns), "columns": columns,
        "unique_tmdb_ids": int(records.loc[records["id"].gt(0), "id"].nunique()),
        "unique_imdb_ids": int(records.loc[records["imdb_id"].ne(""), "imdb_id"].nunique()),
        "repeated_tmdb_id_rows": int(records.duplicated("id").sum()),
        "repeated_imdb_id_rows": int(records.duplicated("imdb_id").sum()),
        "repeated_identifier_pair_rows": int(records.duplicated(["id", "imdb_id"]).sum()),
        "exact_duplicate_row_hash_count": int(total - np.unique(hashes).size),
        "missing_counts": dict(missing),
        "missing_percent": {key: round(value / total * 100, 4) for key, value in missing.items()},
        "invalid_numeric_counts": dict(numeric_invalid),
        "invalid_nonempty_dates": invalid_dates,
        "language_counts": dict(languages.most_common()), "status_counts": dict(statuses),
        "positive_budget_rows": positive_budget, "positive_revenue_rows": positive_revenue,
        "positive_budget_and_revenue_rows": positive_both,
    }
    return audit, records


def canonical_records(records: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    valid = records[records["_valid_keys"]].copy()
    id_links = valid.groupby("id", sort=False)["imdb_id"].nunique()
    imdb_links = valid.groupby("imdb_id", sort=False)["id"].nunique()
    ambiguous_tmdb = set(id_links[id_links.gt(1)].index)
    ambiguous_imdb = set(imdb_links[imdb_links.gt(1)].index)
    ordered = valid.sort_values(
        ["id", "_eligible", "_completeness", "_metadata_size", "_engagement", "_row"],
        ascending=[True, False, False, False, False, True], kind="stable",
    ).drop_duplicates("id", keep="first")
    ordered["_ambiguous"] = ordered["id"].isin(ambiguous_tmdb) | ordered["imdb_id"].isin(ambiguous_imdb)
    funnel = {"canonical_unique_tmdb_records": len(ordered)}
    current = ordered
    for key, label in [("_released", "released"), ("_not_adult", "not_flagged_adult"),
                        ("_usable_plot", "usable_overview"), ("_usable_genres", "has_genres"),
                        ("_date_allowed", "not_future_dated")]:
        current = current[current[key]]
        funnel[label] = len(current)
    eligible_before = ordered[ordered["_eligible"]]
    eligible = eligible_before[~eligible_before["_ambiguous"]].copy()
    funnel["unambiguous_eligible_records"] = len(eligible)
    summary = {
        "invalid_identifier_rows": int((~records["_valid_keys"]).sum()),
        "canonical_unique_tmdb_records": len(ordered),
        "repeated_tmdb_records_removed": int(len(valid) - len(ordered)),
        "ambiguous_tmdb_ids": len(ambiguous_tmdb), "ambiguous_imdb_ids": len(ambiguous_imdb),
        "canonical_records_with_ambiguous_mapping": int(ordered["_ambiguous"].sum()),
        "eligible_before_mapping_check": len(eligible_before),
        "eligible_ambiguous_records_excluded": int(eligible_before["_ambiguous"].sum()),
        "eligible_records": len(eligible), "filter_funnel": funnel,
    }
    return eligible, summary


def ranked(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.sort_values(["_engagement", "id"], ascending=[False, True], kind="stable")


def bounded_pool(frame: pd.DataFrame, cap: int, quota: int) -> pd.DataFrame:
    ordered = ranked(frame)
    global_top = ordered.head(cap)
    language_top = ordered[ordered["language"].ne("und")].groupby("language", sort=False).head(quota)
    return pd.concat([global_top, language_top], ignore_index=True).drop_duplicates("id")


def select_catalogue(path: Path, eligible: pd.DataFrame, cap: int, quota: int,
                     as_of: pd.Timestamp) -> tuple[pd.DataFrame, dict]:
    chosen_rows = set(eligible["_row"].tolist())
    pool = None
    start = 0
    for raw in chunks(path):
        indices = np.arange(start, start + len(raw))
        mask = np.fromiter((int(i) in chosen_rows for i in indices), dtype=bool, count=len(raw))
        if mask.any():
            cleaned = clean_chunk(raw, start, as_of).loc[mask]
            pool = cleaned if pool is None else pd.concat([pool, cleaned], ignore_index=True)
            pool = bounded_pool(pool, cap, quota)
        start += len(raw)
    if pool is None or pool.empty:
        raise ValueError("No records remain after the documented eligibility filters.")
    pool = ranked(pool)
    represented = int(eligible.loc[eligible["language"].ne("und"), "language"].nunique())
    effective_quota = min(quota, max(1, cap // max(1, represented)))
    reserved = pool[pool["language"].ne("und")].groupby("language", sort=False).head(effective_quota)
    if len(reserved) > cap:
        reserved = ranked(reserved).head(cap)
    fill = pool[~pool["id"].isin(reserved["id"])].head(max(0, cap - len(reserved)))
    selected = pd.concat([reserved, fill], ignore_index=True)
    priors = {}
    adjusted = []
    for prefix, strength in [("tmdb", 50), ("imdb", 500)]:
        mean = float(eligible[f"{prefix}_rating"].mean())
        if not np.isfinite(mean):
            mean = 5.0
        priors[prefix] = {"mean_rating": round(mean, 8), "prior_votes": strength}
        rating, votes = selected[f"{prefix}_rating"], selected[f"{prefix}_votes"]
        adjusted.append(((votes * rating + strength * mean) / (votes + strength)).where(rating.notna()))
    selected["weighted_rating"] = pd.concat(adjusted, axis=1).mean(axis=1).fillna(0).astype("float32")
    selected["rating_gap"] = (selected["imdb_rating"] - selected["tmdb_rating"]).astype("float32")
    selected = selected.sort_values(["_engagement", "id"], ascending=[False, True], kind="stable")
    selection = {
        "max_movies": cap, "language_quota_requested": quota,
        "language_quota_effective": effective_quota,
        "language_reserved_records": len(reserved),
        "engagement_fill_records": len(fill), "eligible_language_count": represented,
        "ranking": "imdb_votes + 10 * tmdb_votes, descending; ties by ascending TMDB ID",
        "weighted_rating_priors": priors,
    }
    return selected[FINAL_COLUMNS].reset_index(drop=True), selection


def distribution(data: pd.DataFrame) -> dict:
    genres = data["genres"].str.split(", ").explode()
    rated = data["tmdb_rating"].notna() & data["imdb_rating"].notna()
    return {
        "records": len(data), "language_count": int(data["language"].nunique()),
        "language_counts": {str(k): int(v) for k, v in data["language"].value_counts().items()},
        "genre_counts": {str(k): int(v) for k, v in genres[genres.ne("")].value_counts().items()},
        "year_counts": {str(int(k)): int(v) for k, v in data.loc[data["year"].gt(0), "year"].value_counts().sort_index().items()},
        "poster_available": int(data["poster_path"].ne("").sum()) if "poster_path" in data else None,
        "both_ratings": int(rated.sum()),
        "both_ratings_min_50_votes": int((rated & data["tmdb_votes"].ge(50) & data["imdb_votes"].ge(50)).sum()),
        "both_ratings_min_100_votes": int((rated & data["tmdb_votes"].ge(100) & data["imdb_votes"].ge(100)).sum()),
        "positive_budget_and_revenue": int((data["budget"].gt(0) & data["revenue"].gt(0)).sum()),
    }


def validate_catalogue(data: pd.DataFrame, as_of: pd.Timestamp, cap: int):
    if list(data.columns) != FINAL_COLUMNS:
        raise AssertionError("Prepared catalogue does not match the documented schema.")
    assert 0 < len(data) <= cap, "Catalogue must respect its requested cap."
    assert data["id"].is_unique and data["imdb_id"].is_unique, "Identifiers must be unambiguous."
    assert data["title"].str.len().gt(0).all()
    assert data["overview"].str.len().ge(30).all()
    assert data["genres"].str.len().gt(0).all()
    dates = pd.to_datetime(data["release_date"], errors="coerce")
    assert (dates.isna() | dates.le(as_of)).all(), "Future-dated records must be excluded."
    for prefix in ["tmdb", "imdb"]:
        ratings = data[f"{prefix}_rating"].dropna()
        assert (ratings.gt(0) & ratings.le(10)).all()
        assert data[f"{prefix}_votes"].ge(0).all()
    assert np.isfinite(data["weighted_rating"]).all()
    assert data["weighted_rating"].between(0, 10).all()


def write_json(path: Path, value: dict):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(path)


def report_markdown(stats: dict) -> str:
    raw, clean, catalogue, selection = (stats[k] for k in ["raw", "cleaning", "catalogue", "selection"])
    lines = [
        "# CineMatch data preparation report", "",
        f"Source: [TMDB + IMDb Merged Movies Dataset]({SOURCE_URL}), recorded Kaggle version **{SOURCE_VERSION}**.",
        f"Eligibility cutoff: **{stats['as_of']}**. Counts below describe this fixed source snapshot.", "",
        "## Scope and coverage", "", "| Stage | Records |", "| --- | ---: |",
        f"| Raw source rows | {raw['rows']:,} |",
        f"| Distinct TMDB IDs | {raw['unique_tmdb_ids']:,} |",
        f"| Canonical records after repeated-ID resolution | {clean['canonical_unique_tmdb_records']:,} |",
        f"| Eligible records before mapping quarantine | {clean['eligible_before_mapping_check']:,} |",
        f"| Eligible records excluded for ambiguous identifiers | {clean['eligible_ambiguous_records_excluded']:,} |",
        f"| Eligible, unambiguous catalogue before curation | {clean['eligible_records']:,} |",
        f"| Deployed catalogue | {catalogue['records']:,} |", "",
        "The deployed app is a curated catalogue, not a claim of complete film coverage. The raw input is not included in the repository.", "",
        "## Cleaning rules", "",
        "1. Parse the CSV strictly. Missing optional text becomes an empty string; whitespace and control characters are normalized.",
        "2. Require positive integer TMDB identifiers and IMDb identifiers matching `tt` followed by digits. For repeated TMDB IDs, prefer a record meeting eligibility rules, then the most nonempty descriptive fields, then longer combined cast/crew/keyword metadata, then higher combined vote activity, then the earliest source row. This retains a richer source variant without merging unrelated records.",
        "3. Quarantine all identifiers whose TMDB-to-IMDb or IMDb-to-TMDB mapping is not one-to-one. This excludes questionable mappings rather than claiming to repair them.",
        "4. Keep records marked `Released` and explicitly `adult=False`, with a nonempty title, a non-placeholder overview of at least 30 characters, and at least one genre. The adult flag is not an age suitability certification.",
        "5. Parse release dates with an explicit year-month-day format. Unknown or invalid dates become empty with year 0; known dates after the cutoff are excluded.",
        "6. Ratings are usable only if greater than 0, no greater than 10, and accompanied by positive votes. Missing scores remain missing, not zero-star ratings. Negative, invalid or absent nonnegative numeric values become 0, representing unavailable values for runtime and finances.",
        "7. Preserve both rating sources separately. The rating gap is IMDb minus TMDB; it does not establish which audience is correct.", "",
        "## Identifier audit", "",
        f"- Repeated TMDB-ID occurrences: **{raw['repeated_tmdb_id_rows']:,}**.",
        f"- Repeated IMDb-ID occurrences: **{raw['repeated_imdb_id_rows']:,}**.",
        f"- Duplicate whole-row hashes: **{raw['exact_duplicate_row_hash_count']:,}** (pandas row hashes across every source column; a diagnostic, not the canonical selection rule).",
        f"- TMDB IDs linked to multiple IMDb IDs: **{clean['ambiguous_tmdb_ids']:,}**.",
        f"- IMDb IDs linked to multiple TMDB IDs: **{clean['ambiguous_imdb_ids']:,}**.", "",
        "## Curation and ranking", "",
        f"The cap is **{selection['max_movies']:,}** records. Reserve up to **{selection['language_quota_effective']}** eligible records per known language, ordered by vote activity, then fill the remaining places from the global ranking. This reserved **{selection['language_reserved_records']:,}** records and filled **{selection['engagement_fill_records']:,}** additional places. The deployed catalogue contains **{catalogue['language_count']}** language codes.", "",
        "Activity is `imdb_votes + 10 * tmdb_votes`; ties use the smaller TMDB ID. This is a reproducible curation heuristic, not a claim that one IMDb vote equals a fraction of a TMDB vote. Curation still favors well-documented and widely rated films; the language reservation only reduces that effect.", "",
        "Discovery's weighted score shrinks each available rating toward its eligible-catalogue mean, using 50 prior TMDB votes and 500 prior IMDb votes, then averages the available adjusted scores. A movie with neither usable score receives sorting score 0, but its public scores remain missing.", "",
        "## Missingness in the full source", "", "| Field | Missing rows | Share |", "| --- | ---: | ---: |",
    ]
    for field in ["overview", "genres", "keywords", "cast", "directors", "writers", "poster_path", "release_date"]:
        lines.append(f"| {field} | {raw['missing_counts'][field]:,} | {raw['missing_percent'][field]:.2f}% |")
    lines += ["", "Keywords are optional: requiring them would remove most of the source. Recommendation eligibility differs from two-platform rating-comparison eligibility.", "",
              "## Ratings and finances", "",
              f"The deployed catalogue contains **{catalogue['both_ratings_min_50_votes']:,}** movies with usable scores and at least 50 votes on each platform, and **{catalogue['both_ratings_min_100_votes']:,}** with at least 100 on each. Vote thresholds are heuristics, not guarantees of statistical reliability.", "",
              f"Only **{raw['positive_budget_and_revenue_rows']:,}** raw rows ({raw['positive_budget_and_revenue_rows']/raw['rows']*100:.2f}%) report positive budget and revenue. Financial charts concern that selected subset; revenue minus budget is not actual profit. Currency, collection timing and costs are not independently verified.", "",
              "## Leading languages in the deployed catalogue", "", "| Language code | Movies |", "| --- | ---: |"]
    for language, count in list(catalogue["language_counts"].items())[:20]:
        lines.append(f"| {language} | {count:,} |")
    lines += ["", "## Reproduction", "", "```bash",
              "python scripts/prepare_data.py --input /path/to/dataset.zip --output-dir data --max-movies 50000 --language-quota 100 --as-of 2026-12-06",
              "```", "", "The command also accepts the extracted CSV. It audits the full file, selects a bounded candidate pool, writes compressed Parquet, validates the schema and unique identifiers, and writes `data/stats.json` plus this report.", "",
              f"- CSV byte count: `{stats['source']['csv_bytes']}`",
              f"- CSV SHA-256: `{stats['source']['csv_sha256']}`",
              f"- Input SHA-256: `{stats['source']['input_sha256']}`", "",
              "## Source terms and limitations", "",
              "Kaggle lists the merged dataset as CC BY-NC-SA 4.0. Underlying metadata is credited to TMDB and IMDb; their respective usage terms continue to apply. This is a noncommercial portfolio demonstration. The source snapshot has no individual users' watch histories or review-text field. Its ratings and popularity values need not all have been collected at the same time. No movie-level recommendation relevance labels are supplied.", ""]
    return "\n".join(lines)


def prepare(input_path: Path, output_dir: Path, max_movies: int = 50000,
            language_quota: int = 100, as_of: str = DEFAULT_AS_OF,
            report_path: Path | None = None) -> dict:
    if max_movies < 1 or language_quota < 1:
        raise ValueError("Movie cap and language quota must be positive integers.")
    cutoff = pd.Timestamp(date.fromisoformat(as_of))
    started = time.perf_counter()
    print("Hashing source and auditing all records…", flush=True)
    source = source_hashes(input_path)
    source.update({"url": SOURCE_URL, "kaggle_version": SOURCE_VERSION,
                   "declared_license": "CC BY-NC-SA 4.0"})
    raw, records = audit_source(input_path, cutoff)
    eligible, cleaning = canonical_records(records)
    del records
    print(f"Audited {raw['rows']:,} rows; {len(eligible):,} unambiguous records are eligible.", flush=True)
    catalogue, selection = select_catalogue(input_path, eligible, max_movies, language_quota, cutoff)
    validate_catalogue(catalogue, cutoff, max_movies)
    stats = {
        "schema_version": 1, "as_of": as_of, "source": source, "raw": raw,
        "cleaning": cleaning, "selection": selection, "catalogue": distribution(catalogue),
        "prepared_schema": {col: str(catalogue[col].dtype) for col in catalogue.columns},
        "curation_rules": ["Canonical unique TMDB ID", "One-to-one IMDb mapping",
                           "Released and explicitly not flagged adult", "Usable title, overview and genres",
                           f"No known release date after {as_of}",
                           "Per-language reservation followed by highest vote activity"],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    temp = output_dir / "movies.tmp.parquet"
    catalogue.to_parquet(temp, index=False, engine="pyarrow", compression="zstd", compression_level=10)
    temp.replace(output_dir / "movies.parquet")
    stats["catalogue"]["parquet_bytes"] = (output_dir / "movies.parquet").stat().st_size
    stats["build_seconds"] = round(time.perf_counter() - started, 3)
    write_json(output_dir / "stats.json", stats)
    write_json(output_dir / "aggregates.json", {
        "schema_version": 1, "eligible_before_curation": distribution(eligible),
        "deployed_catalogue": stats["catalogue"],
    })
    report = report_path or ROOT / "docs" / "data_report.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(report_markdown(stats), encoding="utf-8")
    loaded = pd.read_parquet(output_dir / "movies.parquet")
    validate_catalogue(loaded, cutoff, max_movies)
    print(f"Wrote {len(catalogue):,} movies in {stats['catalogue']['parquet_bytes']/1_000_000:.2f} MB; {stats['catalogue']['language_count']} language codes.", flush=True)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--max-movies", type=int, default=50000)
    parser.add_argument("--language-quota", type=int, default=100)
    parser.add_argument("--as-of", default=DEFAULT_AS_OF, help="Eligibility date, YYYY-MM-DD; recorded for reproduction.")
    parser.add_argument("--report", type=Path, default=ROOT / "docs" / "data_report.md")
    args = parser.parse_args()
    prepare(args.input, args.output_dir, args.max_movies, args.language_quota, args.as_of, args.report)


if __name__ == "__main__":
    main()

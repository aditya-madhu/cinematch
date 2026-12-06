"""Behavioural checks for catalogue preparation using a small adversarial source."""

import zipfile

import pandas as pd
import pytest

from scripts import prepare_data as pipeline


def movie(movie_id=10, language="en", **changes):
    row = {name: "" for name in pipeline.REQUIRED}
    row.update(
        id=str(movie_id), title="A Test Movie", tconst=f"tt{int(movie_id):07d}",
        status="Released", adult="False",
        overview="A thoughtful explorer searches a distant world for a missing family member.",
        genres="Science Fiction, Drama", original_title="A Test Movie",
        original_language=language, release_date="2020-01-01", runtime="100",
        vote_average="7.5", vote_count="100", averageRating="8.0", numVotes="1000",
        budget="100", revenue="200", popularity="20",
        cast="First Actor", directors="A Director",
    )
    row.update(changes)
    return row


@pytest.fixture(scope="module")
def sources(tmp_path_factory):
    folder = tmp_path_factory.mktemp("movie_source")
    richer_cast = "First Actor, Second Actor, Third Actor"
    rows = [
        movie(10, overview=""), movie(10), movie(10, cast=richer_cast),
        movie(20, tconst="tt0000020"), movie(21, tconst="tt0000020"),
        movie(30, adult="True"), movie(40, status="Planned"),
        movie(50, release_date="2027-01-01"), movie(60, overview="Too short"),
        movie(70, "hi", runtime="bad", budget="-1", revenue="0", vote_average="11",
              averageRating="0", vote_count="-1", numVotes="0", release_date="not a date"),
        movie(80, "ta", vote_count="1", numVotes="1"),
        movie(10.5, tconst="tt0001005"),
    ] + [movie(i, numVotes=str(i * 100)) for i in range(90, 96)]
    csv_path = folder / "fixture.csv"
    pd.DataFrame(rows).to_csv(csv_path, index=False)
    zip_path = folder / "fixture.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(csv_path, arcname="fixture.csv")
    return {"csv": csv_path, "zip": zip_path, "richer_cast": richer_cast}


@pytest.fixture(scope="module")
def prepared(sources, tmp_path_factory):
    folder = tmp_path_factory.mktemp("prepared_catalogues")
    results = {}
    for kind in ["csv", "zip"]:
        out = folder / kind
        stats = pipeline.prepare(sources[kind], out, 50, 1, "2026-12-06", out / "report.md")
        results[kind] = {"stats": stats, "movies": pd.read_parquet(out / "movies.parquet")}
    return results


def test_csv_and_zip_produce_identical_catalogues(prepared):
    pd.testing.assert_frame_equal(prepared["csv"]["movies"], prepared["zip"]["movies"])
    assert prepared["csv"]["stats"]["source"]["csv_sha256"] == prepared["zip"]["stats"]["source"]["csv_sha256"]


def test_duplicate_movie_keeps_richer_eligible_cast(prepared, sources):
    movies = prepared["csv"]["movies"]
    selected = movies.set_index("id").loc[10]
    assert selected["cast"] == sources["richer_cast"]
    assert len(selected["overview"]) >= 30
    assert movies["id"].is_unique and movies["imdb_id"].is_unique
    assert prepared["csv"]["stats"]["cleaning"]["repeated_tmdb_records_removed"] == 2


def test_ambiguous_mappings_are_quarantined_not_arbitrarily_merged(prepared):
    movies = prepared["csv"]["movies"]
    assert not movies["id"].isin([20, 21]).any()
    cleaning = prepared["csv"]["stats"]["cleaning"]
    assert cleaning["ambiguous_imdb_ids"] == 1
    assert cleaning["eligible_ambiguous_records_excluded"] == 2


def test_future_adult_unreleased_and_insufficient_plot_are_excluded(prepared):
    assert not prepared["csv"]["movies"]["id"].isin([30, 40, 50, 60]).any()


def test_fractional_identifiers_do_not_alias_a_valid_movie(prepared):
    assert prepared["csv"]["stats"]["cleaning"]["invalid_identifier_rows"] == 1
    assert "tt0001005" not in set(prepared["csv"]["movies"]["imdb_id"])


def test_invalid_values_remain_unknown_instead_of_false_ratings(prepared):
    record = prepared["csv"]["movies"].set_index("id").loc[70]
    assert record["runtime"] == 0 and record["budget"] == 0
    assert record["release_date"] == "" and record["year"] == 0
    assert pd.isna(record["tmdb_rating"]) and pd.isna(record["imdb_rating"])
    assert record["tmdb_votes"] == 0 and record["imdb_votes"] == 0
    assert pd.isna(record["rating_gap"])


def test_language_reservation_survives_strict_catalogue_cap(sources, tmp_path):
    stats = pipeline.prepare(sources["csv"], tmp_path, 4, 1, "2026-12-06", tmp_path / "report.md")
    movies = pd.read_parquet(tmp_path / "movies.parquet")
    assert len(movies) == 4
    assert set(movies["language"]) == {"en", "hi", "ta"}
    assert stats["selection"]["language_reserved_records"] == 3
    assert stats["selection"]["engagement_fill_records"] == 1


def test_ambiguous_archive_is_rejected_before_processing(sources, tmp_path):
    path = tmp_path / "two_csvs.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.write(sources["csv"], arcname="first.csv")
        archive.write(sources["csv"], arcname="second.csv")
    with pytest.raises(ValueError, match="Expected one CSV"):
        with pipeline.open_csv(path):
            pass

import numpy as np
import pandas as pd
import pytest
from scipy import sparse

from cinematch_core.recommender import RecommendationEngine


@pytest.fixture
def catalogue():
    common = dict(language="en", year=2014, runtime=120, imdb_rating=8.0, tmdb_rating=7.8,
                  imdb_votes=1000, tmdb_votes=100, weighted_rating=7.5, keywords="", cast="", directors="")
    records = [
        dict(id=1, imdb_id="tt1", title="Wormhole Expedition", overview="An astronaut travels through a wormhole across space and time to save humanity.", genres="Science Fiction, Adventure", directors="Alex Smith", cast="Casey Moore"),
        dict(id=2, imdb_id="tt2", title="Beyond the Wormhole", overview="An astronaut crosses a wormhole in space to save humanity from extinction.", genres="Science Fiction, Adventure", directors="Alex Smith", cast="Casey Moore", runtime=110),
        dict(id=3, imdb_id="tt3", title="Summer Romance", overview="A baker falls in love on a sunny beach during a summer wedding.", genres="Romance, Comedy", directors="Alex Jones", cast="Casey Moore", weighted_rating=9.9),
        dict(id=4, imdb_id="tt4", title="The Detective", overview="A detective investigates a missing witness and a criminal conspiracy.", genres="Mystery, Crime", language="hi"),
        dict(id=5, imdb_id="tt5", title="Space Rebels", overview="Rebels fight an empire with spaceships in a distant galaxy.", genres="Science Fiction, Adventure", directors="Morgan Lee", year=1977, runtime=115, weighted_rating=8.9),
        dict(id=6, imdb_id="tt1", title="Seed alternate record", overview="An astronaut travels through a wormhole across space and time to save humanity.", genres="Science Fiction, Adventure"),
        dict(id=7, imdb_id="tt2", title="Candidate alternate record", overview="Astronauts in space.", genres="Science Fiction"),
        dict(id=8, imdb_id="tt8", title="Hindi Space Story", overview="An astronaut travels in space through a mysterious wormhole.", genres="Science Fiction", language="hi", runtime=95, year=2020, imdb_rating=7.1, imdb_votes=500),
        dict(id=9, imdb_id="tt9", title="Unknown Metadata", overview=None, genres=None, directors=None, cast=None, keywords=None),
        dict(id=10, imdb_id="tt10", title="Unknown Runtime", overview="An astronaut crosses a wormhole to save the world.", genres="Science Fiction", runtime=0, year=0),
        dict(id=11, imdb_id="tt11", title="TMDB Only", overview="An astronaut in space travels through a wormhole.", genres="Science Fiction", imdb_rating=np.nan, imdb_votes=0, tmdb_rating=8.4, tmdb_votes=800, runtime=90),
    ]
    return pd.DataFrame([{**common, **record} for record in records])


@pytest.fixture
def engine(catalogue):
    return RecommendationEngine(catalogue)


def test_story_and_metadata_match_beats_unrelated_high_rating(engine):
    result = engine.recommend(1, top_n=8)
    assert result.iloc[0]["id"] == 2
    assert 3 not in result.head(5)["id"].tolist()
    assert "Same director: Alex Smith" in result.iloc[0]["reason"]


def test_never_returns_seed_alternate_or_repeated_imdb(engine):
    result = engine.recommend(1, top_n=100)
    assert not set(result["id"]) & {1, 6}
    assert not result["id"].duplicated().any()
    assert not result[result["imdb_id"].ne("")]["imdb_id"].duplicated().any()
    assert result["similarity"].between(0, 1).all()


def test_all_active_filters_hold(engine):
    result = engine.recommend(1, language="hi", genres=["Science Fiction"], max_runtime=100,
                              year_min=2019, year_max=2021, min_rating=7, min_votes=100)
    assert result["id"].tolist() == [8]
    assert engine.recommend(1, language="does-not-exist").empty
    assert engine.recommend(1, year_min=2025, year_max=2020).empty


def test_unknown_year_and_runtime_do_not_pass_active_limits(engine):
    assert 10 not in engine.recommend(1, top_n=100, max_runtime=200)["id"].tolist()
    assert 10 not in engine.recommend(1, top_n=100, year_max=2025)["id"].tolist()


def test_minimum_rating_and_votes_have_documented_tmdb_fallback(engine):
    result = engine.recommend(1, top_n=100, min_rating=8.3, min_votes=700)
    assert result["id"].tolist() == [11]


def test_missing_metadata_and_empty_requests_are_safe(engine):
    assert engine.recommend(9).empty
    assert engine.baseline(9).empty
    assert engine.recommend(1, top_n=0).empty
    assert engine.search_story("").empty
    assert engine.search_story("zxqwrtyplmn").empty
    with pytest.raises(KeyError):
        engine.recommend(999999)


def test_person_first_names_are_not_treated_as_shared_people(engine):
    romance = engine.movies.index[engine.movies["id"].eq(3)][0]
    seed = engine.movies.index[engine.movies["id"].eq(1)][0]
    assert "Same director" not in engine._reason(seed, romance)


def test_sparse_index_and_only_single_request_score_vector(engine):
    assert sparse.isspmatrix_csr(engine.features)
    assert engine.features.shape[0] == len(engine.movies)
    assert engine.index_bytes < engine.features.shape[0] * engine.features.shape[1] * 8
    result = engine.search_story("astronaut wormhole save humanity", top_n=3)
    assert 2 in result["id"].tolist()
    assert result["reason"].str.contains("Shared description terms").all()


def test_baseline_uses_shared_genre_and_rating(engine):
    result = engine.baseline(1, top_n=3)
    assert result.iloc[0]["id"] == 5
    assert 3 not in result["id"].tolist()
    assert not set(result["id"]) & {1, 6}


def test_bad_identifiers_fail_at_index_boundary(catalogue):
    with pytest.raises(ValueError, match="unique"):
        RecommendationEngine(pd.concat([catalogue, catalogue.iloc[[0]]], ignore_index=True))
    invalid = catalogue.copy()
    invalid.loc[0, "id"] = np.nan
    with pytest.raises(ValueError, match="present"):
        RecommendationEngine(invalid)


def test_building_index_does_not_modify_callers_catalogue(catalogue):
    original = catalogue.copy(deep=True)
    RecommendationEngine(catalogue)
    pd.testing.assert_frame_equal(catalogue, original)


def test_empty_catalogue_is_supported():
    engine = RecommendationEngine(pd.DataFrame({"id": pd.Series(dtype=int), "title": pd.Series(dtype=str)}))
    assert engine.search_story("space").empty
    assert engine.feature_shape == (0, 0)


def test_safe_artifact_roundtrip_preserves_recommendations(catalogue, tmp_path):
    path = tmp_path / "movies.parquet"
    catalogue.to_parquet(path, index=False)
    engine = RecommendationEngine(catalogue)
    engine.save_artifacts(tmp_path / "index", path)
    loaded = RecommendationEngine.from_artifacts(catalogue, tmp_path / "index", path)
    assert loaded.was_loaded
    assert loaded.recommend(1)["id"].tolist() == engine.recommend(1)["id"].tolist()
    np.testing.assert_allclose(loaded.recommend(1)["similarity"], engine.recommend(1)["similarity"], rtol=1e-6)
    assert loaded.search_story("astronaut wormhole")["id"].tolist() == engine.search_story("astronaut wormhole")["id"].tolist()


def test_artifact_loader_rejects_reordered_catalogue(catalogue, tmp_path):
    path = tmp_path / "movies.parquet"
    catalogue.to_parquet(path, index=False)
    RecommendationEngine(catalogue).save_artifacts(tmp_path / "index", path)
    with pytest.raises(ValueError, match="row order"):
        RecommendationEngine.from_artifacts(catalogue.iloc[::-1], tmp_path / "index", path)


def test_artifact_loader_rejects_corruption_and_wrong_file(catalogue, tmp_path):
    path = tmp_path / "movies.parquet"
    catalogue.to_parquet(path, index=False)
    target = tmp_path / "index"
    RecommendationEngine(catalogue).save_artifacts(target, path)
    wrong = tmp_path / "different.parquet"
    catalogue.iloc[:-1].to_parquet(wrong, index=False)
    with pytest.raises(ValueError, match="catalogue file"):
        RecommendationEngine.from_artifacts(catalogue, target, wrong)
    with (target / "features.npz").open("ab") as handle:
        handle.write(b"corrupt")
    with pytest.raises(ValueError, match="integrity"):
        RecommendationEngine.from_artifacts(catalogue, target, path)

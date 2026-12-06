"""Sparse, explainable movie recommendations for CineMatch.

This is a content-retrieval model, not a prediction of an individual's rating.
It fits once per catalogue and compares one request with that catalogue. It never
materializes an all-movie-by-all-movie similarity matrix.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import MultiLabelBinarizer, normalize


OVERVIEW_WEIGHT = 0.55
KEYWORD_WEIGHT = 0.10
TEXT_WEIGHT = OVERVIEW_WEIGHT + KEYWORD_WEIGHT
MODEL_VERSION = "sparse-content-v2"
GENRE_WEIGHT = 0.25
PEOPLE_WEIGHT = 0.10


def _text(value: object) -> str:
    """Normalize absent metadata without turning it into a feature named nan."""
    if isinstance(value, str):
        return value.strip()
    if value is None or value is pd.NA:
        return ""
    try:
        if bool(pd.isna(value)):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def _parts(value: object, limit: int | None = None) -> tuple[str, ...]:
    """Retain complete person names and genre labels as individual features."""
    found = tuple(dict.fromkeys(x.strip() for x in _text(value).split(",") if x.strip()))
    return found if limit is None else found[:limit]


def _numbers(frame: pd.DataFrame, column: str, default: float = 0) -> np.ndarray:
    if column not in frame:
        return np.full(len(frame), default, dtype=np.float64)
    return pd.to_numeric(frame[column], errors="coerce").fillna(default).to_numpy(dtype=float)


class RecommendationEngine:
    """Content similarity from plots (55%), keywords (10%), genres (25%) and people (10%).

    Each component is independently L2-normalized. The concatenated components
    are weighted by the square root of their contribution and normalized again.
    Missing components are handled naturally by this normalization. Directors
    have twice the within-people feature weight of an individual cast member;
    only the first five credited cast names are included.

    ``min_rating`` and ``min_votes`` use IMDb when a valid IMDb rating exists,
    otherwise TMDB. ``genres`` matches any selected genre. Runtime/year filters
    exclude unknown values when the corresponding filter is active.
    """

    def __init__(self, movies: pd.DataFrame):
        started = time.perf_counter()
        self._prepare_catalogue(movies)
        count = len(self.movies)
        overview_matrix, self.text_vectorizer = self._fit_text(self.movies["overview"], 20_000)
        keyword_matrix, self.keyword_vectorizer = self._fit_text(self.movies["keywords"], 8_000)
        self._overview_features = overview_matrix.shape[1]
        self._keyword_features = keyword_matrix.shape[1]
        self._text_features = self._overview_features + self._keyword_features
        self._terms = np.concatenate((
            self.text_vectorizer.get_feature_names_out() if self.text_vectorizer is not None else np.array([], dtype=str),
            self.keyword_vectorizer.get_feature_names_out() if self.keyword_vectorizer is not None else np.array([], dtype=str),
        ))
        if count and any(self._genres):
            genre_matrix = MultiLabelBinarizer(sparse_output=True).fit_transform(self._genres).astype(np.float32)
            genre_matrix = normalize(genre_matrix, copy=False).tocsr()
        else:
            genre_matrix = sparse.csr_matrix((count, 0), dtype=np.float32)

        def people_rows():
            # Stream dictionaries rather than retaining all split person names.
            for raw_directors, raw_cast in zip(self.movies["directors"], self.movies["cast"]):
                values = {"director:" + name.casefold(): 2.0 for name in _parts(raw_directors)}
                values.update({"cast:" + name.casefold(): 1.0 for name in _parts(raw_cast, limit=5)})
                yield values

        if count and (self.movies["directors"].ne("").any() or self.movies["cast"].ne("").any()):
            people_matrix = DictVectorizer(dtype=np.float32).fit_transform(people_rows())
            people_matrix = normalize(people_matrix, copy=False).tocsr()
        else:
            people_matrix = sparse.csr_matrix((count, 0), dtype=np.float32)
        self.features = sparse.hstack((
            overview_matrix * math.sqrt(OVERVIEW_WEIGHT),
            keyword_matrix * math.sqrt(KEYWORD_WEIGHT),
            genre_matrix * math.sqrt(GENRE_WEIGHT),
            people_matrix * math.sqrt(PEOPLE_WEIGHT),
        ), format="csr", dtype=np.float32)
        if self.features.shape[1]:
            self.features = normalize(self.features, copy=False).tocsr()
        self._finish_index()
        self.fit_seconds = time.perf_counter() - started
        self.load_seconds = 0.0
        self.was_loaded = False

    def _prepare_catalogue(self, movies: pd.DataFrame) -> None:
        if "id" not in movies or "title" not in movies:
            raise ValueError("The catalogue needs id and title columns.")
        ids = pd.to_numeric(movies["id"], errors="coerce")
        if ids.isna().any() or ids.duplicated().any():
            raise ValueError("Movie IDs must be present and unique before building the index.")
        # Whole-column assignments leave the caller's frame unchanged while
        # sharing untouched blocks avoids duplicating the catalogue.
        self.movies = movies.copy(deep=False)
        self.movies.index = pd.RangeIndex(len(self.movies))
        self.movies["id"] = ids.to_numpy(dtype=np.int64)
        self._ids = self.movies["id"].to_numpy()
        self._positions = {int(movie_id): i for i, movie_id in enumerate(self._ids)}
        for name in ("overview", "keywords", "genres", "directors", "cast", "imdb_id", "language"):
            if name not in self.movies:
                self.movies[name] = ""
            self.movies[name] = self.movies[name].map(_text)
        # Most films reuse a small set of genre combinations. Reuse those
        # immutable tuples/sets rather than allocating 50,000 copies of them.
        genre_cache = {}
        for raw in self.movies["genres"].unique():
            display = _parts(raw)
            genre_cache[raw] = (display, frozenset(x.casefold() for x in display))
        self._genres_display = [genre_cache[raw][0] for raw in self.movies["genres"]]
        self._genres = [genre_cache[raw][1] for raw in self.movies["genres"]]
        self._imdb_ids = self.movies["imdb_id"].to_numpy()
        self._languages = self.movies["language"].str.casefold().to_numpy()
        self._weighted = _numbers(self.movies, "weighted_rating")
        self._years = _numbers(self.movies, "year")
        self._runtimes = _numbers(self.movies, "runtime")
        imdb_rating = _numbers(self.movies, "imdb_rating", default=np.nan)
        tmdb_rating = _numbers(self.movies, "tmdb_rating", default=np.nan)
        has_imdb = np.isfinite(imdb_rating) & (imdb_rating > 0) & (imdb_rating <= 10)
        self._ratings = np.where(has_imdb, imdb_rating, tmdb_rating)
        self._votes = np.where(has_imdb, _numbers(self.movies, "imdb_votes"), _numbers(self.movies, "tmdb_votes"))

    @staticmethod
    def _new_vectorizer(count: int, max_features: int, vocabulary=None) -> TfidfVectorizer:
        return TfidfVectorizer(
            max_features=max_features,
            min_df=2 if count >= 100 else 1,
            max_df=0.98 if count >= 100 else 1.0,
            ngram_range=(1, 1),
            stop_words="english",
            strip_accents="unicode",
            sublinear_tf=True,
            dtype=np.float32,
            vocabulary=vocabulary,
        )

    def _fit_text(self, texts: pd.Series, max_features: int):
        empty = sparse.csr_matrix((len(texts), 0), dtype=np.float32)
        if not len(texts):
            return empty, None
        vectorizer = self._new_vectorizer(len(texts), max_features)
        try:
            return vectorizer.fit_transform(texts).tocsr(), vectorizer
        except ValueError as exc:
            if not any(term in str(exc).lower() for term in ("empty vocabulary", "no terms remain", "max_df corresponds")):
                raise
            return empty, None

    def _finish_index(self) -> None:
        self.feature_shape = self.features.shape
        self.index_bytes = int(self.features.data.nbytes + self.features.indices.nbytes + self.features.indptr.nbytes)

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    @staticmethod
    def _weights() -> dict[str, float]:
        return {"overview": OVERVIEW_WEIGHT, "keywords": KEYWORD_WEIGHT, "genres": GENRE_WEIGHT, "people": PEOPLE_WEIGHT}

    def save_artifacts(self, index_dir: str | Path, catalogue_path: str | Path) -> dict:
        """Write checksummed sparse/JSON/NPY assets; no executable serialization."""
        target, catalogue_path = Path(index_dir), Path(catalogue_path)
        target.mkdir(parents=True, exist_ok=True)
        sparse.save_npz(target / "features.npz", self.features, compressed=True)
        np.save(target / "ids.npy", self._ids, allow_pickle=False)
        terms = {}
        for label, vectorizer in [("overview", self.text_vectorizer), ("keywords", self.keyword_vectorizer)]:
            terms[label] = vectorizer.get_feature_names_out().tolist() if vectorizer is not None else []
            idf = np.asarray(vectorizer.idf_, dtype=np.float32) if vectorizer is not None else np.array([], dtype=np.float32)
            np.save(target / (label + "_idf.npy"), idf, allow_pickle=False)
        (target / "terms.json").write_text(json.dumps(terms, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        names = ["features.npz", "ids.npy", "overview_idf.npy", "keywords_idf.npy", "terms.json"]
        files = {name: {"sha256": self._sha256(target / name), "bytes": (target / name).stat().st_size} for name in names}
        if any(item["bytes"] > 25 * 1024 * 1024 for item in files.values()):
            raise ValueError("An index artifact exceeds the deployment file-size budget.")
        manifest = {
            "schema_version": 1, "model_version": MODEL_VERSION,
            "catalogue_sha256": self._sha256(catalogue_path),
            "row_count": len(self.movies), "feature_count": self.feature_shape[1],
            "overview_features": self._overview_features, "keyword_features": self._keyword_features,
            "weights": self._weights(), "text_ngram_range": [1, 1],
            "index_build_seconds": round(self.fit_seconds, 6),
            "sparse_index_bytes": self.index_bytes, "files": files,
        }
        (target / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        return manifest

    @classmethod
    def from_artifacts(cls, movies: pd.DataFrame, index_dir: str | Path, catalogue_path: str | Path):
        """Load a verified feature index without fitting a vocabulary at startup.

        The manifest must match the exact catalogue bytes and ordered IDs. Every
        artifact is checksummed. Only numeric arrays and validated JSON text are
        loaded; pickle and joblib are never used.
        """
        started = time.perf_counter()
        target, catalogue_path = Path(index_dir), Path(catalogue_path)
        manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
        if manifest.get("schema_version") != 1 or manifest.get("model_version") != MODEL_VERSION:
            raise ValueError("Unsupported recommendation index version; rebuild the index.")
        if manifest.get("weights") != cls._weights() or manifest.get("text_ngram_range") != [1, 1]:
            raise ValueError("The recommendation method changed; rebuild the index.")
        if manifest.get("catalogue_sha256") != cls._sha256(catalogue_path):
            raise ValueError("The recommendation index does not match the catalogue file.")
        expected_names = {"features.npz", "ids.npy", "overview_idf.npy", "keywords_idf.npy", "terms.json"}
        if set(manifest.get("files", {})) != expected_names:
            raise ValueError("The recommendation index manifest is incomplete.")
        for name in expected_names:
            metadata = manifest["files"][name]
            path = target / name
            if path.stat().st_size != metadata["bytes"] or cls._sha256(path) != metadata["sha256"]:
                raise ValueError("Recommendation index integrity check failed for " + name)
        obj = cls.__new__(cls)
        obj._prepare_catalogue(movies)
        ordered_ids = np.load(target / "ids.npy", allow_pickle=False)
        if ordered_ids.dtype.kind not in "iu" or not np.array_equal(ordered_ids, obj._ids):
            raise ValueError("The recommendation index has different movie IDs or row order.")
        obj.features = sparse.load_npz(target / "features.npz").tocsr()
        obj.features.check_format(full_check=True)
        if obj.features.shape != (len(obj.movies), manifest["feature_count"]) or len(obj.movies) != manifest["row_count"]:
            raise ValueError("The recommendation index has an incompatible shape.")
        if obj.features.dtype != np.float32 or not np.isfinite(obj.features.data).all() or (obj.features.data < 0).any():
            raise ValueError("The recommendation index has invalid numeric features.")
        norms = np.asarray(obj.features.multiply(obj.features).sum(axis=1)).ravel()
        if not np.all((norms == 0) | np.isclose(norms, 1, atol=2e-4)):
            raise ValueError("The recommendation index is not normalized.")
        terms = json.loads((target / "terms.json").read_text(encoding="utf-8"))
        vectors = {}
        for label, max_features in [("overview", 20_000), ("keywords", 8_000)]:
            names = terms.get(label)
            if not isinstance(names, list) or not all(isinstance(x, str) for x in names) or len(set(names)) != len(names) or len(names) > max_features:
                raise ValueError("The recommendation vocabulary is invalid.")
            idf = np.load(target / (label + "_idf.npy"), allow_pickle=False)
            if idf.shape != (len(names),) or not np.isfinite(idf).all() or (idf <= 0).any():
                raise ValueError("The recommendation term weights are invalid.")
            vectorizer = None
            if names:
                vectorizer = cls._new_vectorizer(len(movies), max_features, vocabulary={name: i for i, name in enumerate(names)})
                vectorizer.idf_ = idf
            vectors[label] = vectorizer
        obj.text_vectorizer, obj.keyword_vectorizer = vectors["overview"], vectors["keywords"]
        obj._overview_features, obj._keyword_features = len(terms["overview"]), len(terms["keywords"])
        obj._text_features = obj._overview_features + obj._keyword_features
        if obj._overview_features != manifest["overview_features"] or obj._keyword_features != manifest["keyword_features"] or obj._text_features > obj.features.shape[1]:
            raise ValueError("The recommendation vocabulary does not match its features.")
        obj._terms = np.array(terms["overview"] + terms["keywords"], dtype=str)
        obj._finish_index()
        obj.fit_seconds = float(manifest["index_build_seconds"])
        obj.load_seconds = time.perf_counter() - started
        obj.was_loaded = True
        return obj

    def _empty(self) -> pd.DataFrame:
        result = self.movies.iloc[:0].copy()
        result["similarity"] = pd.Series(dtype=float)
        result["reason"] = pd.Series(dtype=str)
        return result

    def _position(self, movie_id: int) -> int:
        try:
            return self._positions[int(movie_id)]
        except (ValueError, TypeError, KeyError) as exc:
            raise KeyError(f"Movie ID {movie_id!r} is not in this catalogue.") from exc

    def _filter_mask(
        self,
        seed: int | None = None,
        language: str | Iterable[str] | None = None,
        genres: str | Iterable[str] | None = None,
        max_runtime: int | None = None,
        year_min: int | None = None,
        year_max: int | None = None,
        min_rating: float = 0,
        min_votes: int = 0,
    ) -> np.ndarray:
        mask = np.ones(len(self.movies), dtype=bool)
        if seed is not None:
            mask[seed] = False
            if self._imdb_ids[seed]:
                mask &= self._imdb_ids != self._imdb_ids[seed]
        if language:
            values = [language] if isinstance(language, str) else list(language)
            if values:
                mask &= np.isin(self._languages, [str(x).casefold() for x in values])
        if genres:
            values = [genres] if isinstance(genres, str) else list(genres)
            wanted = {str(x).casefold() for x in values}
            if wanted:
                mask &= np.fromiter((bool(wanted & row) for row in self._genres), dtype=bool, count=len(mask))
        if max_runtime is not None:
            mask &= (self._runtimes > 0) & (self._runtimes <= max_runtime)
        if year_min is not None:
            mask &= (self._years > 0) & (self._years >= year_min)
        if year_max is not None:
            mask &= (self._years > 0) & (self._years <= year_max)
        if min_rating > 0:
            mask &= np.isfinite(self._ratings) & (self._ratings >= min_rating)
        if min_votes > 0:
            mask &= self._votes >= min_votes
        return mask

    def _shared_text(self, left: sparse.csr_matrix, right: sparse.csr_matrix) -> str:
        if not self._text_features:
            return ""
        a = {int(i): float(v) for i, v in zip(left.indices, left.data) if i < self._text_features}
        b = {int(i): float(v) for i, v in zip(right.indices, right.data) if i < self._text_features}
        common = sorted(a.keys() & b.keys(), key=lambda i: (-a[i] * b[i], str(self._terms[i])))
        terms: list[str] = []
        for index in common:
            term = str(self._terms[index])
            if len(term) < 3 or any(term in chosen or chosen in term for chosen in terms):
                continue
            terms.append(term)
            if len(terms) == 3:
                break
        return "Shared description terms: " + ", ".join(terms) if terms else ""

    def _reason(self, seed: int, candidate: int) -> str:
        reasons: list[str] = []
        common_genres = [name for name in self._genres_display[candidate] if name.casefold() in self._genres[seed]]
        if common_genres:
            reasons.append("Shares " + " / ".join(common_genres[:2]))
        seed_directors = {x.casefold() for x in _parts(self.movies["directors"].iat[seed])}
        common_directors = [x for x in _parts(self.movies["directors"].iat[candidate]) if x.casefold() in seed_directors]
        if common_directors:
            reasons.append("Same director: " + ", ".join(common_directors[:2]))
        if len(reasons) < 2:
            shared = self._shared_text(self.features[seed], self.features[candidate])
            if shared:
                reasons.append(shared)
        if len(reasons) < 2:
            seed_cast = {x.casefold() for x in _parts(self.movies["cast"].iat[seed], limit=5)}
            common_cast = [x for x in _parts(self.movies["cast"].iat[candidate], limit=5) if x.casefold() in seed_cast]
            if common_cast:
                reasons.append("Shared cast: " + ", ".join(common_cast[:2]))
        return "; ".join(reasons) or "Similar available movie metadata"

    def _rank(self, scores: np.ndarray, mask: np.ndarray, top_n: int, seed: int | None, baseline: bool = False, query: sparse.csr_matrix | None = None) -> pd.DataFrame:
        if top_n <= 0:
            return self._empty()
        eligible = np.flatnonzero(mask & np.isfinite(scores) & (scores > 1e-7))
        if not len(eligible):
            return self._empty()
        if baseline:
            order = np.lexsort((self._ids[eligible], -scores[eligible], -self._weighted[eligible]))
        else:
            order = np.lexsort((self._ids[eligible], -self._weighted[eligible], -scores[eligible]))
        chosen: list[int] = []
        seen_imdb: set[str] = set()
        for candidate in eligible[order]:
            imdb_id = self._imdb_ids[candidate]
            if imdb_id and imdb_id in seen_imdb:
                continue
            if imdb_id:
                seen_imdb.add(imdb_id)
            chosen.append(int(candidate))
            if len(chosen) >= min(int(top_n), 100):
                break
        result = self.movies.iloc[chosen].copy()
        result["similarity"] = np.clip(scores[chosen], 0, 1)
        if query is not None:
            result["reason"] = [self._shared_text(query, self.features[i]) or "Description matches your search terms" for i in chosen]
        elif seed is not None:
            result["reason"] = [self._reason(seed, i) for i in chosen]
            if baseline:
                result["reason"] = "Genre baseline: " + result["reason"]
        else:
            result["reason"] = "Similar available movie metadata"
        return result.reset_index(drop=True)

    def recommend(
        self,
        movie_id: int,
        top_n: int = 8,
        language: str | Iterable[str] | None = None,
        genres: str | Iterable[str] | None = None,
        max_runtime: int | None = None,
        year_min: int | None = None,
        year_max: int | None = None,
        min_rating: float = 0,
        min_votes: int = 0,
    ) -> pd.DataFrame:
        """Return the strongest content matches satisfying the requested filters."""
        seed = self._position(movie_id)
        if not self.features.shape[1] or not self.features[seed].nnz:
            return self._empty()
        # A single N-by-1 result is the only dense similarity object.
        scores = (self.features @ self.features[seed].T).toarray().ravel()
        mask = self._filter_mask(seed, language, genres, max_runtime, year_min, year_max, min_rating, min_votes)
        return self._rank(scores, mask, top_n, seed)

    def baseline(self, movie_id: int, top_n: int = 8) -> pd.DataFrame:
        """Shared-genre candidates ranked by the catalogue's vote-adjusted rating."""
        seed = self._position(movie_id)
        genre = self._genres[seed]
        if not genre:
            return self._empty()
        scores = np.fromiter(
            (len(genre & other) / len(genre | other) if other else 0 for other in self._genres),
            dtype=np.float32,
            count=len(self.movies),
        )
        return self._rank(scores, self._filter_mask(seed), top_n, seed, baseline=True)

    def search_story(self, query: str, top_n: int = 8) -> pd.DataFrame:
        """Lexical story search; this method does not claim semantic understanding."""
        if not _text(query):
            return self._empty()
        components = []
        for vectorizer, weight in [(self.text_vectorizer, OVERVIEW_WEIGHT), (self.keyword_vectorizer, KEYWORD_WEIGHT)]:
            components.append(vectorizer.transform([query]).astype(np.float32) * math.sqrt(weight)
                              if vectorizer is not None else sparse.csr_matrix((1, 0), dtype=np.float32))
        text_query = sparse.hstack(components, format="csr")
        if not text_query.nnz:
            return self._empty()
        full_query = sparse.hstack(
            (text_query, sparse.csr_matrix((1, self.features.shape[1] - self._text_features), dtype=np.float32)),
            format="csr",
        )
        full_query = normalize(full_query, copy=False)
        scores = (self.features @ full_query.T).toarray().ravel()
        return self._rank(scores, self._filter_mask(), top_n, None, query=full_query)

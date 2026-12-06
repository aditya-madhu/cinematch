#!/usr/bin/env python3
"""Build safe, compact recommendation assets before deployment.

Usage: python scripts/build_index.py --data data/movies.parquet --output-dir data/index
The app loads these assets rather than fitting a text vocabulary at startup.
"""

from __future__ import annotations

import argparse
import json
import resource
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cinematch_core.recommender import RecommendationEngine  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data/movies.parquet")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data/index")
    args = parser.parse_args()
    catalogue = pd.read_parquet(args.data, use_threads=False)
    engine = RecommendationEngine(catalogue)
    manifest = engine.save_artifacts(args.output_dir, args.data)
    print(json.dumps({
        "rows": len(catalogue), "feature_count": engine.feature_shape[1],
        "index_build_seconds": round(engine.fit_seconds, 3),
        "sparse_index_mib": round(engine.index_bytes / (1024 ** 2), 2),
        "peak_build_process_rss_mib_linux": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 2),
        "catalogue_sha256": manifest["catalogue_sha256"],
        "artifact_bytes": {name: item["bytes"] for name, item in manifest["files"].items()},
        "output_dir": str(args.output_dir),
    }, indent=2))


if __name__ == "__main__":
    main()

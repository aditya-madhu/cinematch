# Verified recommendation index

This directory contains the prepared sparse content-similarity index used by the application. It is generated from `data/movies.parquet` with:

```bash
python scripts/build_index.py --data data/movies.parquet --output-dir data/index
```

The deployed loader verifies the catalogue checksum, ordered movie identifiers, and each artifact's checksum before use. Files are numeric NPZ/NPY and JSON, without pickle or joblib. Rebuild the complete index whenever the catalogue or feature configuration changes; do not mix artifacts from different builds.

The data and derived index follow the attribution and terms described in [DATA_LICENSE.md](../../DATA_LICENSE.md). Application source code is separately MIT licensed.

# Reproducible Core Benchmarks (`GalleryEdge`)

Run locally with zero external accounts or network access:

```bash
python3 tools/bench_core.py   # or: make bench
```

## Measured Baseline (`Python 3.13.16 · Linux x86_64`)

| Subsystem | Workload | Measured Result |
| --- | --- | --- |
| Synthetic Generator (`galleryedge_demo`) | Generate 2,000 deterministic works | **28.91 ms** |
| SQLite Batch Ingest (`galleryedge_db.schema.ingest`) | Insert 2,000 works (`batch_size=200`) | **206.12 ms** (**9,703.2 works/s**) |
| FTS5 Index Rebuild (`rebuild_fts`) | Index 2,000 works into `works_fts` | **54.18 ms** |
| FTS5 + BM25 Search (`Fts5Dialect.search_sql`) | 500 ranked top-20 queries | **p50 0.573 ms** / **p95 0.854 ms** / **1,608 QPS** |
| Encrypted Vault (`AES-256-GCM` + `scrypt`) | KDF init / 50 `set` / 50 `get` | **46.15 ms** init / **2,387 ops/s** set / **161,582 ops/s** get |

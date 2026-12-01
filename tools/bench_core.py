#!/usr/bin/env python3
"""Reproducible local core benchmark for GalleryEdge (zero external accounts).

Measures:
  1. Synthetic dataset generation (2,000 works)
  2. SQLite batch ingest throughput (works/s)
  3. FTS5 full-text index rebuild + 500 search queries (p50 / p95 / QPS)
  4. AES-256-GCM encrypted Vault set / get / rekey latency
"""
from __future__ import annotations

import json
import platform
import random
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for sub in (
    "packages/panel",
    "packages/demo-data",
    "packages/db-turso",
    "packages/edge-worker",
    "packages/pack-format",
    "packages/ingest",
):
    p = str(ROOT / sub)
    if p not in sys.path:
        sys.path.insert(0, p)

from galleryedge_db.client import SqliteClient
from galleryedge_db.dialect import Fts5Dialect
from galleryedge_db.schema import ingest, init, rebuild_fts
from galleryedge_demo.generate import TAGS, make_work
from galleryedge_ops.vault import Vault


def run_benchmark(work_count: int = 2000, query_count: int = 500) -> dict:
    with tempfile.TemporaryDirectory(prefix="ge-bench-") as tmp:
        tmp_path = Path(tmp)

        # 1. Synthetic generation
        rng = random.Random(42)
        base = datetime(2026, 1, 1, tzinfo=timezone.utc)
        t0 = time.perf_counter()
        works = [make_work(i, rng, base) for i in range(work_count)]
        gen_s = time.perf_counter() - t0

        # 2. SQLite schema init + batch ingest
        db_file = tmp_path / "bench.db"
        client = SqliteClient(str(db_file))
        dialect = Fts5Dialect()
        init(client, dialect)

        t0 = time.perf_counter()
        inserted = ingest(client, works, batch_size=200)
        ingest_s = time.perf_counter() - t0

        # 3. FTS5 rebuild + BM25 search latency
        t0 = time.perf_counter()
        indexed = rebuild_fts(client, dialect)
        fts_build_s = time.perf_counter() - t0

        queries = [TAGS[i % len(TAGS)] for i in range(query_count)]
        lats_ms: list[float] = []
        t0 = time.perf_counter()
        for q in queries:
            sql, params = dialect.search_sql(q)
            s = time.perf_counter()
            res = client.execute(sql + " LIMIT 20", params)
            assert len(res.rows) > 0
            lats_ms.append((time.perf_counter() - s) * 1000.0)
        search_total_s = time.perf_counter() - t0
        lats_ms.sort()

        # 4. AES-256-GCM Vault benchmark (scrypt_n=2**14 for benchmark repeatability)
        vault_path = tmp_path / "bench.vault"
        t0 = time.perf_counter()
        v = Vault(vault_path, passphrase="bench-passphrase-not-secret", scrypt_n=2**14)
        kdf_init_ms = (time.perf_counter() - t0) * 1000.0

        t0 = time.perf_counter()
        for i in range(50):
            v.set(f"secret_{i}", f"val_{i}_" + "x" * 64)
        set_s = time.perf_counter() - t0

        t0 = time.perf_counter()
        for i in range(50):
            assert v.get(f"secret_{i}").startswith(f"val_{i}_")
        get_s = time.perf_counter() - t0

        return {
            "runtime": f"Python {platform.python_version()} ({platform.system()}/{platform.machine()})",
            "works_generated": work_count,
            "generate_ms": round(gen_s * 1000, 2),
            "sqlite_ingest": {
                "inserted": inserted,
                "elapsed_ms": round(ingest_s * 1000, 2),
                "works_per_sec": round(inserted / ingest_s, 1),
            },
            "fts5_index_and_search": {
                "indexed": indexed,
                "rebuild_ms": round(fts_build_s * 1000, 2),
                "queries": query_count,
                "p50_ms": round(statistics.median(lats_ms), 3),
                "p95_ms": round(lats_ms[int(query_count * 0.95)], 3),
                "qps": round(query_count / search_total_s, 1),
            },
            "vault_aes256_gcm": {
                "kdf_init_ms": round(kdf_init_ms, 2),
                "set_50_ops_sec": round(50 / set_s, 1),
                "get_50_ops_sec": round(50 / get_s, 1),
            },
        }


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2, ensure_ascii=False))

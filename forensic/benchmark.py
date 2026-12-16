import argparse
import json
import os
from datetime import date
from statistics import median

from sqlalchemy import text

from forensic.admin import prepare
from forensic.db import execute_script, make_engine
from forensic.reporting import sql_report


QUERIES = {
    "03_evidence_queue": {"as_of": date(2024, 8, 15), "kind": "визуальная"},
    "05_matches": {
        "episode": 1, "district": None, "category": None, "occurred_from": None, "occurred_to": None,
        "min_shared": 1,
    },
    "07_monthly_district_activity": {
        "from_month": date(2024, 8, 1), "until_month": date(2024, 9, 1), "district": None,
    },
}
TABLES = ("cases", "scenes", "indicators", "episodes", "episode_indicators",
          "evidence", "examinations", "examination_conclusions")


def measure(conn, repetitions):
    reports = {}
    snapshots = {}
    for stem, filters in QUERIES.items():
        query = sql_report(stem)
        params = filters | {"limit": 25, "offset": 0}
        snapshots[stem] = conn.execute(text(query), params).all()
        plan_query = text("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + query)
        # Discard one warm-up EXPLAIN, then record the measured runs.
        conn.execute(plan_query, params).scalar_one()
        trials = [conn.execute(plan_query, params).scalar_one()[0] for _ in range(repetitions)]
        timings = [trial["Execution Time"] for trial in trials]
        representative = min(trials, key=lambda trial: abs(trial["Execution Time"] - median(timings)))
        reports[stem] = {"execution_ms": timings, "median_ms": median(timings), "plan": representative}
    return reports, snapshots


def benchmark(episodes, repetitions):
    prepare()
    engine = make_engine()
    try:
        with engine.begin() as conn:
            conn.execute(text("SELECT set_config('forensic.benchmark_episodes', :scale, true)"),
                         {"scale": str(episodes)})
            execute_script(conn, "data/benchmark.sql")
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            for table in TABLES:
                conn.exec_driver_sql(f"VACUUM (ANALYZE) forensic.{table}")
        with engine.connect() as conn, conn.begin():
            conn.exec_driver_sql("SET LOCAL jit = off")
            conn.exec_driver_sql("SET LOCAL max_parallel_workers_per_gather = 0")
            version = conn.exec_driver_sql("SHOW server_version").scalar_one()
            counts = {table: conn.exec_driver_sql(f"SELECT count(*) FROM forensic.{table}").scalar_one()
                      for table in TABLES}
            conn.exec_driver_sql("SET LOCAL lock_timeout = '4s'")
            with conn.begin_nested() as savepoint:
                execute_script(conn, "schema/drop_report_indexes.sql")
                before, baseline = measure(conn, repetitions)
                savepoint.rollback()
            after, optimized = measure(conn, repetitions)
            if baseline != optimized or any(not outputs for outputs in baseline.values()):
                raise RuntimeError("Baseline and optimized queries must return identical nonempty results")
        return {"postgres": version, "rows": counts, "before": before, "after": after}
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=int, default=120_000)
    parser.add_argument("--repetitions", type=int, default=5)
    args = parser.parse_args()
    if args.episodes < 100_000 or args.repetitions < 3:
        parser.error("Use at least 100000 episodes and 3 measured runs")
    if os.environ.get("DB_NAME") != "forensic_benchmark":
        parser.error("Run this only in the dedicated forensic_benchmark database")
    print(json.dumps(benchmark(args.episodes, args.repetitions), indent=2))


if __name__ == "__main__":
    main()

import argparse
import csv
import json
import os
from datetime import datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from forensic.db import APP_USER, ROOT, execute_script, make_engine


EPISODE_COLUMNS = ("case_number", "scene_id", "occurred_at", "category", "description")


def provision_role(engine):
    password = os.environ.get("DB_APP_PASSWORD")
    if not password or password == os.environ["DB_PASSWORD"]:
        raise ValueError("Set distinct nonempty administrator and application passwords")
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(47031301)"))
        if not conn.execute(text("SELECT 1 FROM pg_roles WHERE rolname=:role"), {"role": APP_USER}).scalar():
            conn.exec_driver_sql("CREATE ROLE forensic_app LOGIN")
        statement = sql.SQL(
            "ALTER ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD {}"
        ).format(sql.Identifier(APP_USER), sql.Literal(password))
        driver = conn.connection.driver_connection
        with driver.cursor() as cursor:
            cursor.execute(statement)


def prepare(*, revision="head", seed=False):
    engine = make_engine()
    try:
        # The session lock covers both Alembic's separate connection and the following seed.
        with engine.connect() as lock:
            lock.execute(text("SELECT pg_advisory_lock(47031302)"))
            provision_role(engine)
            command.upgrade(Config(str(ROOT / "alembic.ini")), revision)
            if seed:
                with engine.begin() as conn:
                    execute_script(conn, "data/seed.sql")
                    if conn.execute(text("SELECT to_regclass('forensic.mv_monthly_episode_counts')")).scalar():
                        conn.execute(text("SELECT forensic.refresh_monthly_episode_counts()"))
    finally:
        engine.dispose()


def read_episode_row(row):
    if None in row or any(not row[name] or not row[name].strip() for name in EPISODE_COLUMNS):
        raise ValueError("Все поля обязательны, лишние поля запрещены")
    values = {name: row[name].strip() for name in EPISODE_COLUMNS}
    values["scene_id"] = int(values["scene_id"])
    if not 0 < values["scene_id"] <= 2**63 - 1:
        raise ValueError("scene_id вне допустимого диапазона")
    values["occurred_at"] = datetime.fromisoformat(values["occurred_at"])
    if values["occurred_at"].utcoffset() is None:
        raise ValueError("occurred_at должен содержать часовой пояс")
    return values


def import_episodes(engine, path: Path):
    result = {"inserted": 0, "errors": []}
    with path.open(encoding="utf-8-sig", newline="") as source, engine.begin() as conn:
        rows = csv.DictReader(source, strict=True)
        if rows.fieldnames != list(EPISODE_COLUMNS):
            raise ValueError("Ожидается заголовок " + ",".join(EPISODE_COLUMNS))
        for row in rows:
            try:
                values = read_episode_row(row)
                with conn.begin_nested():
                    episode = conn.execute(text("""
                        INSERT INTO forensic.episodes (case_id, scene_id, occurred_at, category, description)
                        SELECT id, :scene_id, :occurred_at, :category, :description
                        FROM forensic.cases WHERE case_number = :case_number
                        RETURNING id
                    """), values).scalar_one_or_none()
                    if episode is None:
                        raise ValueError("Номер дела отсутствует в базе")
            except ValueError as exc:
                result["errors"].append({"line": rows.line_num, "message": str(exc)})
            except DBAPIError as exc:
                if getattr(exc.orig, "sqlstate", None) not in {"23503", "23514", "23502"}:
                    raise
                result["errors"].append({"line": rows.line_num, "message": "Нарушена целостность данных"})
            else:
                result["inserted"] += 1
    return result


def main():
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(dest="action", required=True)
    setup = actions.add_parser("prepare")
    setup.add_argument("--seed", action="store_true")
    setup.add_argument("--revision", default="head")
    load = actions.add_parser("import-episodes")
    load.add_argument("csv_file", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            prepare(revision=args.revision, seed=args.seed)
            return
        engine = make_engine()
        try:
            print(json.dumps(import_episodes(engine, args.csv_file), ensure_ascii=False))
        finally:
            engine.dispose()
    except (ValueError, csv.Error, OSError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()

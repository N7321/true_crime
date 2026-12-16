import os
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from forensic.admin import prepare
from forensic.db import APP_USER, make_engine
from forensic.main import app


@pytest.fixture(scope="session")
def db():
    prepare()
    engine = make_engine()
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def clean(db):
    with db.begin() as conn:
        conn.execute(text("""
            TRUNCATE forensic.cases, forensic.scenes, forensic.indicators, forensic.audit_log
            RESTART IDENTITY CASCADE
        """))
        if conn.execute(text("SELECT to_regclass('forensic.seed_history')")).scalar():
            conn.execute(text("TRUNCATE forensic.seed_history"))
    return db


@pytest.fixture
def registry(clean):
    with clean.begin() as conn:
        conn.execute(text("""
            INSERT INTO forensic.cases (case_number, registered_on, status)
            VALUES ('T-1', '2025-01-05', 'open'), ('T-2', '2025-01-10', 'suspended')
        """))
        conn.execute(text("""
            INSERT INTO forensic.scenes (address, district, place_type)
            VALUES ('Учебная 1', 'Северный', 'улица'), ('Учебная 2', 'Западный', 'помещение')
        """))
        conn.execute(text("""
            INSERT INTO forensic.indicators (name, category, description)
            VALUES ('След A', 'след', 'Признак A'), ('След B', 'след', 'Признак B'),
                   ('Запись', 'документ', 'Признак C'), ('Без эпизодов', 'след', 'Нет наблюдений')
        """))
        conn.execute(text("""
            INSERT INTO forensic.episodes (case_id, scene_id, occurred_at, category, description)
            VALUES (1, 1, '2025-01-11 12:00:00+00', 'кража', 'Первый'),
                   (2, 1, '2025-01-12 12:00:00+00', 'кража', 'Второй'),
                   (2, 2, '2025-02-01 12:00:00+00', 'кража', 'Третий'),
                   (1, 2, '2025-02-03 12:00:00+00', 'мошенничество', 'Четвёртый')
        """))
        conn.execute(text("""
            INSERT INTO forensic.episode_indicators VALUES
            (1, 1, 'A'), (1, 2, 'B'), (2, 1, 'A'), (2, 2, 'B'), (2, 3, 'C'),
            (3, 1, 'A'), (4, 3, 'C')
        """))
    return clean


@pytest.fixture
def episode_payload():
    return {
        "case_id": 1,
        "scene_id": 1,
        "occurred_at": datetime(2025, 1, 15, tzinfo=timezone.utc).isoformat(),
        "category": "кража",
        "description": "Сценарий проверки",
        "indicators": [{"indicator_id": 1, "rationale": "Зафиксирован признак"}],
    }


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("DB_USER", APP_USER)
    monkeypatch.setenv("DB_PASSWORD", os.environ["DB_APP_PASSWORD"])
    with TestClient(app) as session:
        yield session

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from forensic.admin import import_episodes
from forensic.db import ROOT, execute_script


@pytest.mark.parametrize(("statement", "code"), [
    ("INSERT INTO forensic.link_reviews (episode_low_id, episode_high_id, rationale) VALUES (2, 1, 'x')", "23514"),
    ("INSERT INTO forensic.episode_indicators VALUES (1, 1, 'повтор')", "23505"),
    ("INSERT INTO forensic.episode_indicators VALUES (1, 999, 'ошибка')", "23503"),
    ("UPDATE forensic.scenes SET latitude = 55 WHERE id = 1", "23514"),
])
def test_constraints(registry, statement, code):
    with pytest.raises(DBAPIError) as error, registry.begin() as conn:
        conn.execute(text(statement))
    assert error.value.orig.sqlstate == code


def test_audit(registry):
    with registry.begin() as conn:
        conn.execute(text("""
            INSERT INTO forensic.evidence (episode_id, inventory_number, kind, collected_on, description)
            VALUES (1, 'TEST-E', 'образец', '2025-01-12', 'старое')
        """))
        conn.execute(text("UPDATE forensic.evidence SET description='новое' WHERE id=1"))
        conn.execute(text("""
            INSERT INTO forensic.link_reviews (episode_low_id, episode_high_id, rationale) VALUES (1, 2, 'x')
        """))
        rows = conn.execute(text("""
            SELECT entity, operation, old_data->>'description', new_data->>'description'
            FROM forensic.audit_log ORDER BY id
        """)).all()
    assert rows == [
        ("evidence", "INSERT", None, "старое"), ("evidence", "UPDATE", "старое", "новое"),
        ("link_reviews", "INSERT", None, None),
    ]


def test_seed_is_repeatable(clean):
    with clean.begin() as conn:
        execute_script(conn, "data/seed.sql")
        execute_script(conn, "data/seed.sql")
        counts = conn.execute(text("""
            SELECT (SELECT count(*) FROM forensic.episodes),
                   (SELECT count(*) FROM forensic.evidence),
                   (SELECT count(*) FROM forensic.examinations),
                   (SELECT count(*) FROM forensic.examination_conclusions)
        """)).one()
        history = conn.execute(text("""
            SELECT entity, count(*) FROM forensic.audit_log
            WHERE operation = 'UPDATE' GROUP BY entity ORDER BY entity
        """)).all()
    assert counts == (540, 460, 410, 82)
    assert history == [("evidence", 35), ("link_reviews", 30)]


def test_batch_import_keeps_valid_rows(registry, tmp_path):
    source = tmp_path / "import.csv"
    source.write_text(
        "case_number,scene_id,occurred_at,category,description\n"
        "T-1,999,2025-01-04T10:00:00+03:00,кража,Нет места\n"
        "T-1,1,2025-01-04T10:00:00+03:00,кража,Корректная запись\n"
        "XXX,1,2025-01-04T10:00:00+03:00,кража,Нет дела\n",
        encoding="utf-8",
    )
    result = import_episodes(registry, source)
    assert result["inserted"] == 1
    assert [row["line"] for row in result["errors"]] == [2, 4]
    with registry.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM forensic.episodes")).scalar_one() == 5


def test_completed_exam_requires_conclusion(registry):
    with pytest.raises(DBAPIError) as error, registry.begin() as conn:
        conn.execute(text("""
            INSERT INTO forensic.evidence (episode_id, inventory_number, kind, collected_on, description)
            VALUES (1, 'T-A', 'документ', '2025-01-11', 'Образец')
        """))
        conn.execute(text("""
            INSERT INTO forensic.examinations (evidence_id, kind, requested_on, due_on, finished_on, status)
            VALUES (1, 'визуальная', '2025-01-11', '2025-01-15', '2025-01-13', 'completed')
        """))
    assert error.value.orig.sqlstate == "23514"
    with registry.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM forensic.evidence")).scalar_one() == 0


def test_migration_preserves_populated_conclusion(registry):
    config = Config(str(ROOT / "alembic.ini"))
    command.downgrade(config, "001")
    try:
        with registry.begin() as conn:
            conn.execute(text("""
                INSERT INTO forensic.evidence (episode_id, inventory_number, kind, collected_on, description)
                VALUES (1, 'E-LEGACY', 'документ', '2025-01-11', 'Исторический образец')
            """))
            conn.execute(text("""
                INSERT INTO forensic.examinations
                    (evidence_id, kind, requested_on, due_on, status, finished_on, conclusion)
                VALUES (1, 'визуальная', '2025-01-11', '2025-01-12', 'completed', '2025-01-12', 'Старый текст')
            """))
    finally:
        command.upgrade(config, "head")
    with registry.connect() as conn:
        assert conn.execute(text("""
            SELECT e.id, e.evidence_id, c.summary
            FROM forensic.examinations e JOIN forensic.examination_conclusions c ON c.examination_id=e.id
        """)).one() == (1, 1, "Старый текст")

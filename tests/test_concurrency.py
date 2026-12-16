import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from forensic.db import make_engine


@pytest.mark.parametrize("first_commits", [True, False])
def test_two_connections_compete_for_same_review(registry, first_commits):
    with registry.begin() as conn:
        review = conn.execute(text("SELECT forensic.start_review(1, 2, 'Общие признаки')")).scalar_one()

    second_read = text("SELECT status FROM forensic.link_reviews WHERE id=:id")
    finish = text("SELECT forensic.finish_review(:id, :result, :comment)")
    engine = make_engine(application=True)
    try:
        with engine.connect() as first, engine.connect() as second, ThreadPoolExecutor(max_workers=1) as pool:
            second_pid = second.execute(text("SELECT pg_backend_pid()")).scalar_one()
            assert first.execute(text("SELECT pg_backend_pid()")).scalar_one() != second_pid
            assert first.execute(second_read, {"id": review}).scalar_one() == "pending"
            assert second.execute(second_read, {"id": review}).scalar_one() == "pending"
            first.execute(finish, {"id": review, "result": "confirmed", "comment": "Первая проверка"})

            def compete():
                return second.execute(finish, {"id": review, "result": "rejected", "comment": "Вторая проверка"})

            future = pool.submit(compete)
            deadline = time.monotonic() + 3
            blocked_by = []
            try:
                while time.monotonic() < deadline and not future.done():
                    blocked_by = first.execute(text("SELECT pg_blocking_pids(:pid)"), {"pid": second_pid}).scalar_one()
                    if blocked_by:
                        break
                    time.sleep(0.02)
            finally:
                if first_commits:
                    first.commit()
                else:
                    first.rollback()

            assert blocked_by, "Второй backend должен ждать блокировку первой транзакции"
            if first_commits:
                with pytest.raises(DBAPIError) as error:
                    future.result(timeout=3)
                assert error.value.orig.sqlstate == "P2002"
                second.rollback()
            else:
                future.result(timeout=3)
                second.commit()
    finally:
        engine.dispose()

    with registry.connect() as conn:
        expected = ("confirmed", "Первая проверка") if first_commits else ("rejected", "Вторая проверка")
        assert conn.execute(text("SELECT status, result, comment FROM forensic.link_reviews")).one() == (
            "closed", *expected,
        )
        assert conn.execute(text("""
            SELECT count(*) FROM forensic.audit_log WHERE operation='UPDATE' AND entity='link_reviews'
        """)).scalar_one() == 1


def test_application_role_cannot_write_protected_tables(registry):
    engine = make_engine(application=True)
    try:
        for query in (
            "TRUNCATE forensic.audit_log",
            "UPDATE forensic.link_reviews SET status='closed'",
            "CREATE TABLE forensic.forbidden(id int)",
        ):
            with pytest.raises(DBAPIError) as error, engine.begin() as conn:
                conn.execute(text(query))
            assert error.value.orig.sqlstate == "42501"
    finally:
        engine.dispose()

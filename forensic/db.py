import os
from pathlib import Path

from alembic import op
from sqlalchemy import URL, create_engine


ROOT = Path(__file__).resolve().parents[1]
SQL = Path(__file__).with_name("sql")
APP_USER = "forensic_app"


def make_engine(*, application=False):
    user = APP_USER if application else os.environ.get("DB_USER", APP_USER)
    password_name = "DB_APP_PASSWORD" if application else "DB_PASSWORD"
    url = URL.create(
        "postgresql+psycopg",
        username=user,
        password=os.environ[password_name],
        host=os.environ.get("DB_HOST", "localhost"),
        port=int(os.environ.get("DB_PORT", "5432")),
        database=os.environ.get("DB_NAME", "forensics"),
    )
    return create_engine(url, pool_pre_ping=True)


def migration_sql(filename):
    connection = op.get_bind()
    script = (SQL / filename).read_text(encoding="utf-8")
    if hasattr(connection, "exec_driver_sql"):
        connection.exec_driver_sql(script, execution_options={"no_parameters": True})
    else:
        connection.execute(script)


def execute_script(connection, filename):
    script = (SQL / filename).read_text(encoding="utf-8")
    return connection.exec_driver_sql(script, execution_options={"no_parameters": True})

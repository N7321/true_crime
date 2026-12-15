from alembic import op

from forensic.db import migration_sql


revision = "001"
down_revision = None


def upgrade():
    migration_sql("schema/001_initial.sql")


def downgrade():
    op.execute("DROP SCHEMA forensic CASCADE")

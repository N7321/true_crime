from forensic.db import migration_sql


revision = "002"
down_revision = "001"


def upgrade():
    migration_sql("schema/002_exam_conclusions.sql")


def downgrade():
    migration_sql("schema/002_downgrade.sql")

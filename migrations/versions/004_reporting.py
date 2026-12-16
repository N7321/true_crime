from forensic.db import migration_sql


revision = "004"
down_revision = "003"


def upgrade():
    migration_sql("schema/004_reporting.sql")
    migration_sql("schema/report_indexes.sql")


def downgrade():
    migration_sql("schema/004_downgrade.sql")

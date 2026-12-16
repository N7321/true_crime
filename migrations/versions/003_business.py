from forensic.db import migration_sql


revision = "003"
down_revision = "002"


def upgrade():
    migration_sql("schema/003_business.sql")


def downgrade():
    migration_sql("schema/003_downgrade.sql")

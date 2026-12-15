from alembic import context

from forensic.db import make_engine


if context.is_offline_mode():
    context.configure(dialect_name="postgresql", literal_binds=True, version_table_schema="public")
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = make_engine()
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, version_table_schema="public")
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()

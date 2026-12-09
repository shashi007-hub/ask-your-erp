"""Alembic environment: migrates the app database only."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from erp_ask.persistence import card_tables, question_tables  # noqa: F401  (registers tables)
from erp_ask.persistence.tables import metadata
from erp_ask.settings import Settings

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name)


def run_migrations() -> None:
    url = Settings().app_database_url.get_secret_value()
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=metadata)
        with context.begin_transaction():
            context.run_migrations()


run_migrations()

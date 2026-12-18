"""Окружение Alembic. Адрес базы приходит из orders.migrate.make_config()."""

from alembic import context
from sqlalchemy import engine_from_config, pool

import orders.models  # noqa: F401  (регистрирует таблицы в Base.metadata)
from orders.db import Base

config = context.config
target_metadata = Base.metadata

# Своя таблица версий: в общей базе (accounts) у другого сервиса уже есть
# alembic_version, и одинаковые номера ревизий (0001) иначе будут перепутаны.
VERSION_TABLE = "alembic_version_orders"


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        version_table=VERSION_TABLE,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        {"sqlalchemy.url": config.get_main_option("sqlalchemy.url")},
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            version_table=VERSION_TABLE,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

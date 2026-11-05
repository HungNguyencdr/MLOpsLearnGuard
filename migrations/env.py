from alembic import context
from sqlalchemy import engine_from_config, pool

config = context.config
target_metadata = None


def database_url():
    from os import environ

    return environ.get("LEARNGUARD_MIGRATION_DATABASE_URL") or environ.get(
        "LEARNGUARD_DATABASE_URL", config.get_main_option("sqlalchemy.url")
    )


def run_migrations_offline():
    context.configure(url=database_url(), literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    section = config.get_section(config.config_ini_section) or {}
    section["sqlalchemy.url"] = database_url()
    connectable = engine_from_config(section, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

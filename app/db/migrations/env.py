import asyncio
from logging.config import fileConfig
from sqlalchemy import JSON
from sqlalchemy import String
from sqlalchemy import BigInteger
from sqlalchemy import pool
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects import mysql
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context

from app.db.base import Base
from app.db.secure_types import EncryptedString
from app.db.compiles_types import SqliteCompatibleBigInteger, WebAuthnBinary, WebAuthnChallenge, WebAuthnCredentialId
from config import database_settings


# --- Idempotent DDL guard -------------------------------------------------
# MySQL/MariaDB cannot roll back DDL: if a migration stopped half-way (or the schema came from
# an older PasarGuard/IDONT install), re-running it fails with "Duplicate column name" (1060)
# or "table already exists" (1050). Skip objects that already exist instead of failing.
try:
    import sqlalchemy as _sa
    from alembic.operations import Operations as _Ops

    _orig_add_column, _orig_create_table, _orig_create_index = _Ops.add_column, _Ops.create_table, _Ops.create_index

    def _inspector(ops):
        return _sa.inspect(ops.get_bind())

    def _add_column(self, table_name, column, *args, **kwargs):
        try:
            if column.name in {c["name"] for c in _inspector(self).get_columns(table_name, schema=kwargs.get("schema"))}:
                return None
        except Exception:  # noqa: BLE001 - never block a migration on the guard itself
            pass
        return _orig_add_column(self, table_name, column, *args, **kwargs)

    def _create_table(self, table_name, *args, **kwargs):
        try:
            if _inspector(self).has_table(table_name, schema=kwargs.get("schema")):
                return None
        except Exception:  # noqa: BLE001
            pass
        return _orig_create_table(self, table_name, *args, **kwargs)

    def _create_index(self, index_name, table_name, columns, *args, **kwargs):
        try:
            if index_name and index_name in {i["name"] for i in _inspector(self).get_indexes(table_name, schema=kwargs.get("schema"))}:
                return None
        except Exception:  # noqa: BLE001
            pass
        return _orig_create_index(self, index_name, table_name, columns, *args, **kwargs)

    _Ops.add_column, _Ops.create_table, _Ops.create_index = _add_column, _create_table, _create_index
except Exception:  # noqa: BLE001
    pass
# --------------------------------------------------------------------------

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config
if not config.get_main_option("sqlalchemy.url"):
    config.set_main_option("sqlalchemy.url", database_settings.url)

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def _compare_type(context, inspected_column, metadata_column, inspected_type, metadata_type) -> bool | None:
    """Treat BIGINT and SqliteCompatibleBigInteger as equivalent on SQLite.

    The custom type compiles to INTEGER for SQLite but may be reflected back as
    BIGINT depending on how the table was originally created, which can produce
    false-positive autogenerate diffs.
    """
    if context.dialect.name == "sqlite":
        # SQLite reflects INTEGER affinity for both BIGINT and the project's
        # SQLite-compatible integer type; these are intentional metadata mappings.
        sqlite_bigint_equivalent = (
            isinstance(inspected_type, (BigInteger, SqliteCompatibleBigInteger))
            and isinstance(metadata_type, (BigInteger, SqliteCompatibleBigInteger))
        )
        if sqlite_bigint_equivalent:
            return False

        # EncryptedString is a logical SQLAlchemy type that stores ciphertext
        # in VARCHAR columns. Legacy columns may have shorter declared lengths;
        # don't propose destructive type/length migrations during schema checks.
        if isinstance(metadata_type, EncryptedString) and isinstance(inspected_type, String):
            return False

    # MySQL/MariaDB reflection normalizes SQLite-compatible integer IDs to
    # INTEGER/BIGINT, while the metadata intentionally uses the custom type.
    if context.dialect.name in {"mysql", "mariadb"} and isinstance(metadata_type, SqliteCompatibleBigInteger):
        if isinstance(inspected_type, (mysql.INTEGER, mysql.BIGINT)):
            return False

    # EncryptedString stores ciphertext in the same SQL string family but its
    # declared logical length differs from legacy on-disk columns. Encryption
    # compatibility is handled by the type itself; avoid false migration drift.
    if context.dialect.name in {"mysql", "mariadb"} and isinstance(metadata_type, EncryptedString):
        if isinstance(inspected_type, (mysql.VARCHAR, mysql.CHAR)):
            return False

    # MySQL reflects WebAuthnBinary as TINYBLOB for challenges and BLOB for
    # credential/public-key data. Both are intentional size-specific mappings.
    if context.dialect.name == "mysql" and isinstance(metadata_type, WebAuthnBinary):
        if isinstance(inspected_type, (mysql.TINYBLOB, mysql.BLOB)):
            return False

    if context.dialect.name == "mysql" and isinstance(metadata_type, WebAuthnCredentialId):
        if isinstance(inspected_type, mysql.VARBINARY) and inspected_type.length == metadata_type.length:
            return False

    if context.dialect.name == "mysql" and isinstance(metadata_type, WebAuthnChallenge):
        if isinstance(inspected_type, mysql.VARBINARY) and inspected_type.length == metadata_type.length:
            return False

    # PostgreSQL reflection can report JSON with explicit astext_type while
    # metadata often renders as bare JSON(), which is not a schema change.
    # Keep JSON vs JSONB detection intact by only bypassing plain JSON pairs.
    if context.dialect.name == "postgresql":
        is_plain_json_pair = (
            isinstance(inspected_type, JSON)
            and isinstance(metadata_type, JSON)
            and not isinstance(inspected_type, JSONB)
            and not isinstance(metadata_type, JSONB)
        )
        if is_plain_json_pair:
            return False

    return None


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
        compare_type=_compare_type,
        dialect_opts={"paramstyle": "named"},
        transaction_per_migration=True,
        transactional_ddl=True,
    )

    with context.begin_transaction():
        context.run_migrations()
def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,
        compare_type=_compare_type,
        transaction_per_migration=True,
        transactional_ddl=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """In this scenario we need to create an Engine
    and associate a connection with the context.

    """

    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""

    existing_connection = config.attributes.get("connection")
    if existing_connection is not None:
        do_run_migrations(existing_connection)
        return

    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

# Database adapter

Copy this module to `project/infrastructure/adapters/database.py` when the package does not
already define a database adapter. Register `Database` in `Container`; repositories obtain
sessions through `Container().database`. Entities never open sessions, and use cases use only
the transaction context — they do not manipulate `AsyncSession`.

`Settings` must expose `SQLALCHEMY_DATABASE_DSN`, `DB_SCHEMA`, and the SQLAlchemy pool settings
(see below).

```python
import asyncio
import contextvars
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.sql.schema import MetaData

from project.settings import Settings, SettingsValidator


class Database:
    """Own the engine, sessions, transactions, and pool lifecycle."""

    def __init__(self, settings: SettingsValidator | None = None) -> None:
        settings = settings or Settings()
        dsn = settings.SQLALCHEMY_DATABASE_DSN
        if not dsn:
            msg = "Database is not configured: set SQLALCHEMY_DATABASE_DSN or DB_* variables"
            raise RuntimeError(msg)

        connect_args: dict = {}
        if settings.DB_SCHEMA:
            connect_args["server_settings"] = {"search_path": settings.DB_SCHEMA}

        self._engine = create_async_engine(
            str(dsn),
            pool_pre_ping=settings.SQLALCHEMY_DATABASE_PRE_PING,
            pool_size=settings.SQLALCHEMY_POOL_SIZE,
            max_overflow=settings.SQLALCHEMY_MAX_OVERFLOW,
            connect_args=connect_args,
        )
        self._sessionmaker = async_sessionmaker(
            self._engine,
            autoflush=False,
            expire_on_commit=False,
        )
        self._current_session: contextvars.ContextVar[AsyncSession | None] = contextvars.ContextVar(
            f"database_session_{id(self)}",
            default=None,
        )
        self._session_owner: contextvars.ContextVar[asyncio.Task | None] = contextvars.ContextVar(
            f"database_session_owner_{id(self)}",
            default=None,
        )

    @property
    def engine(self) -> AsyncEngine:
        """Expose the engine only to lifecycle integrations such as sqladmin and metrics."""
        return self._engine

    def _assert_session_owner(self) -> None:
        owner = self._session_owner.get()
        if owner is not None and owner is not asyncio.current_task():
            msg = "An AsyncSession cannot be shared across concurrent asyncio tasks"
            raise RuntimeError(msg)

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        """Reuse this task's session, or open and close one for the caller."""
        current = self._current_session.get()
        if current is not None:
            self._assert_session_owner()
            yield current
            return

        async with self._sessionmaker() as session:
            session_token = self._current_session.set(session)
            owner_token = self._session_owner.set(asyncio.current_task())
            try:
                yield session
            finally:
                self._session_owner.reset(owner_token)
                self._current_session.reset(session_token)

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncSession]:
        """Begin a transaction, or join the transaction already active in this task."""
        async with self.session() as session:
            if session.in_transaction():
                yield session
            else:
                async with session.begin():
                    yield session

    @asynccontextmanager
    async def savepoint(self) -> AsyncIterator[AsyncSession]:
        """Create an explicit savepoint inside the current transaction."""
        session = self._current_session.get()
        if session is None or not session.in_transaction():
            raise RuntimeError("savepoint() requires an active transaction()")
        self._assert_session_owner()
        async with session.begin_nested():
            yield session

    async def create_all_tables(self, metadata: MetaData) -> None:
        """Create ORM tables for tests and local/e2e setup."""
        async with self._engine.begin() as connection:
            await connection.run_sync(metadata.create_all, checkfirst=True)

    async def close(self) -> None:
        """Dispose the connection pool during application shutdown."""
        await self._engine.dispose()
```

Register the adapter without exposing its internal helpers:

```python
class Services:
    database = LazyService("project.infrastructure.adapters.database:Database")
```

At process shutdown, after dependants stop accepting work:

```python
await Container().database.close()
```

## Contract

| Need | Call |
|---|---|
| Repository read | `async with Container().database.session() as session` |
| Repository write | `async with Container().database.transaction() as session` |
| Multi-repository unit of work | `async with Container().database.transaction(): ...` |
| Deliberate partial rollback | `async with Container().database.savepoint(): ...` |
| SQLAdmin / pool monitoring | `Container().database.engine` |
| Test/e2e schema setup | `await database.create_all_tables(metadata)` |
| Process shutdown | `await database.close()` |

`transaction()` joins an active transaction. It does not create a savepoint for every repository
call; `savepoint()` makes that cost and rollback scope explicit. Repositories may use the yielded
session. A use case may open `transaction()` but must ignore the yielded `AsyncSession` and call
repositories normally.

`ContextVar` reuse is sequential within one asyncio task. The adapter rejects a propagated session
when a child task tries to use it. Do not spawn concurrent database work inside `session()` or
`transaction()`; start each concurrent operation outside the transaction so it gets its own session.

`session()` is a repository operation, not a use-case unit-of-work context. A use case that combines
reads and writes opens `transaction()` first so SQLAlchemy's implicit transaction from a read cannot
be mistaken for an owned commit boundary.

## Settings contract

Add these fields and methods to `SettingsValidator` if missing (`python-architecture/context/python-settings.mdc`).
`SQLALCHEMY_DATABASE_DSN` wins; otherwise assemble it from `DB_*`.

```python
from urllib.parse import quote_plus

from pydantic import PostgresDsn, SecretStr, model_validator
from pydantic_settings import BaseSettings


class SettingsValidator(BaseSettings):
    DB_HOST: str | None = None
    DB_PORT: int = 5432
    DB_NAME: str | None = None
    DB_SCHEMA: str | None = None
    DB_USER: str | None = None
    DB_PASSWORD: SecretStr | None = None
    SQLALCHEMY_DATABASE_DSN: PostgresDsn | None = None
    SQLALCHEMY_DATABASE_PRE_PING: bool = False
    SQLALCHEMY_POOL_SIZE: int = 5
    SQLALCHEMY_MAX_OVERFLOW: int = 10

    @model_validator(mode="after")
    def build_sqlalchemy_database_dsn(self) -> "SettingsValidator":
        if self.SQLALCHEMY_DATABASE_DSN:
            return self
        if self.DB_HOST and self.DB_NAME and self.DB_USER and self.DB_PASSWORD:
            password = quote_plus(self.DB_PASSWORD.get_secret_value())
            object.__setattr__(
                self,
                "SQLALCHEMY_DATABASE_DSN",
                f"postgresql+asyncpg://{self.DB_USER}:{password}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}",
            )
        return self

    def database_is_configured(self) -> bool:
        return bool(self.SQLALCHEMY_DATABASE_DSN)
```

If persistence is optional, check `Settings().database_is_configured()` before resolving
`Container().database`; the `Database` constructor fails clearly when no DSN exists.

## Test fixtures

Merge the database fixtures from the `python-tests` rule (`CONFTEST_DATABASE.md`) into
`tests/conftest.py`. They replace the Container's `database` adapter for each test and roll back
the outer transaction. Persist rows with `create_async` (`python-polyfactory`) while the
`database_session` fixture is active.

# Database conftest fixtures

Merge into `tests/conftest.py` when `python-db-sessions` is installed. Requires its `Database`
adapter and `python-sqlalchemy` ORM metadata. For ORM rows in tests, add
`FACTORIES_ORM.md` to the Polyfactory rule and merge its template into `tests/factories.py`.

Add these imports to the existing conftest imports:

```python
import pytest_asyncio
from sqlalchemy import create_engine
from testcontainers.postgres import PostgresContainer

from project.base.models import Base
from project.infrastructure.adapters.database import Database
```

Append after the HTTP mock section. The session-scoped fixture owns only the Postgres container
and schema. Each test creates and closes its own async engine so connections never cross event
loops.

```python
# --- Database (Testcontainers) -----------------------------------------------


@pytest.fixture(scope="session")
def database_dsn(setup):
    with PostgresContainer("postgres:17.2") as postgres:
        async_dsn = postgres.get_connection_url(driver="asyncpg")
        sync_dsn = async_dsn.replace("postgresql+asyncpg://", "postgresql+psycopg://", 1)
        sync_engine = create_engine(sync_dsn)
        try:
            Base.metadata.create_all(bind=sync_engine, checkfirst=True)
        finally:
            sync_engine.dispose()
        yield async_dsn


@pytest_asyncio.fixture
async def database_session(database_dsn):
    with Settings.local(SQLALCHEMY_DATABASE_DSN=database_dsn, DB_SCHEMA=None):
        database = Database()
        with Container.local(database=database):
            try:
                async with database.transaction() as session:
                    yield session
                    await session.rollback()
            finally:
                await database.close()
```

## Usage

```python
from tests.factories import UserFactory


async def test_repo(database_session):
    # Repositories and factories join this transaction; teardown rolls it back.
    user = await UserFactory.create_async(email="a@example.com")
    ...
```

Tests resolve the adapter through `Container().database`. Do not clear engine caches or override
module functions: each test owns one `Database`, one outer transaction, and a closed pool.

# Database Testing

## Table of Contents
- [SQLite In-Memory Testing](#sqlite-in-memory-testing)
- [PostgreSQL Test Container](#postgresql-test-container)
- [Transaction Rollback Pattern](#transaction-rollback-pattern)
- [Test Data Seeding](#test-data-seeding)
- [Async Database Testing](#async-database-testing)

## SQLite In-Memory Testing

### Basic Setup
```python
# tests/conftest.py
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app

SQLALCHEMY_TEST_URL = "sqlite:///:memory:"

@pytest.fixture(scope="function")
def test_engine():
    engine = create_engine(
        SQLALCHEMY_TEST_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="function")
def db_session(test_engine):
    TestSessionLocal = sessionmaker(bind=test_engine)
    session = TestSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()

@pytest.fixture(scope="function")
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    from fastapi.testclient import TestClient
    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()
```

## PostgreSQL Test Container

### Using testcontainers
```python
import pytest
from testcontainers.postgres import PostgresContainer
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base

@pytest.fixture(scope="session")
def postgres_container():
    with PostgresContainer("postgres:16-alpine") as postgres:
        yield postgres

@pytest.fixture(scope="session")
def test_engine(postgres_container):
    engine = create_engine(postgres_container.get_connection_url())
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="function")
def db_session(test_engine):
    connection = test_engine.connect()
    transaction = connection.begin()
    Session = sessionmaker(bind=connection)
    session = Session()

    yield session

    session.close()
    transaction.rollback()
    connection.close()
```

## Transaction Rollback Pattern

### Isolate Tests with Transactions
```python
@pytest.fixture(scope="function")
def db_session(test_engine):
    """Each test runs in a transaction that gets rolled back."""
    connection = test_engine.connect()
    transaction = connection.begin()

    # Bind session to the connection
    Session = sessionmaker(bind=connection)
    session = Session()

    # Begin a nested transaction (savepoint)
    nested = connection.begin_nested()

    # Restart nested transaction on commit
    @event.listens_for(session, "after_transaction_end")
    def restart_savepoint(session, transaction):
        nonlocal nested
        if transaction.nested and not transaction._parent.nested:
            nested = connection.begin_nested()

    yield session

    session.close()
    transaction.rollback()
    connection.close()
```

### Async Transaction Rollback
```python
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

@pytest_asyncio.fixture
async def async_db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with engine.connect() as conn:
        async with conn.begin() as transaction:
            async_session = AsyncSession(bind=conn, expire_on_commit=False)

            yield async_session

            await transaction.rollback()

    await engine.dispose()
```

## Test Data Seeding

### Seed Data Fixture
```python
@pytest.fixture
def seed_users(db_session):
    """Seed test users."""
    users = [
        User(email="user1@test.com", hashed_password="hash1"),
        User(email="user2@test.com", hashed_password="hash2"),
        User(email="admin@test.com", hashed_password="hash3", is_superuser=True),
    ]
    db_session.add_all(users)
    db_session.commit()

    return users

@pytest.fixture
def seed_items(db_session, seed_users):
    """Seed test items with user relationships."""
    items = [
        Item(title="Item 1", owner_id=seed_users[0].id),
        Item(title="Item 2", owner_id=seed_users[0].id),
        Item(title="Item 3", owner_id=seed_users[1].id),
    ]
    db_session.add_all(items)
    db_session.commit()

    return items
```

### Factory Boy Integration
```python
import factory
from factory.alchemy import SQLAlchemyModelFactory

from app.models.user import User
from app.models.item import Item

class UserFactory(SQLAlchemyModelFactory):
    class Meta:
        model = User
        sqlalchemy_session_persistence = "commit"

    email = factory.Sequence(lambda n: f"user{n}@test.com")
    hashed_password = "hashed_password"
    is_active = True

class ItemFactory(SQLAlchemyModelFactory):
    class Meta:
        model = Item
        sqlalchemy_session_persistence = "commit"

    title = factory.Sequence(lambda n: f"Item {n}")
    owner = factory.SubFactory(UserFactory)

# In conftest.py
@pytest.fixture
def user_factory(db_session):
    UserFactory._meta.sqlalchemy_session = db_session
    return UserFactory

@pytest.fixture
def item_factory(db_session):
    ItemFactory._meta.sqlalchemy_session = db_session
    return ItemFactory

# Usage in tests
def test_user_items(client, user_factory, item_factory):
    user = user_factory.create()
    items = item_factory.create_batch(5, owner=user)

    response = client.get(f"/users/{user.id}/items")

    assert len(response.json()) == 5
```

## Async Database Testing

### Full Async Setup
```python
# tests/conftest.py
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from httpx import AsyncClient, ASGITransport

from app.db.base import Base
from app.db.session import get_async_db
from app.main import app

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

@pytest_asyncio.fixture(scope="function")
async def async_engine():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()

@pytest_asyncio.fixture
async def async_db_session(async_engine):
    async_session_maker = async_sessionmaker(
        async_engine, class_=AsyncSession, expire_on_commit=False
    )

    async with async_session_maker() as session:
        yield session

@pytest_asyncio.fixture
async def async_client(async_db_session):
    async def override_get_db():
        yield async_db_session

    app.dependency_overrides[get_async_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        yield client

    app.dependency_overrides.clear()
```

### Async Test Example
```python
import pytest

@pytest.mark.asyncio
async def test_create_and_get_user(async_client, async_db_session):
    # Create user
    response = await async_client.post(
        "/users",
        json={"email": "test@test.com", "password": "password123"}
    )
    assert response.status_code == 201
    user_id = response.json()["id"]

    # Verify in database
    from app.models.user import User
    from sqlalchemy import select

    result = await async_db_session.execute(
        select(User).where(User.id == user_id)
    )
    user = result.scalar_one()

    assert user.email == "test@test.com"
```

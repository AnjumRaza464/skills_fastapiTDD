# Pytest Fixtures & Factories

## Table of Contents
- [Basic Fixtures](#basic-fixtures)
- [Fixture Scopes](#fixture-scopes)
- [Parameterized Fixtures](#parameterized-fixtures)
- [Factory Fixtures](#factory-fixtures)
- [Database Fixtures](#database-fixtures)
- [Authentication Fixtures](#authentication-fixtures)

## Basic Fixtures

### conftest.py Structure
```python
import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient, ASGITransport

from app.main import app

@pytest.fixture
def client():
    """Synchronous test client."""
    return TestClient(app)

@pytest.fixture
async def async_client():
    """Asynchronous test client."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as ac:
        yield ac

@pytest.fixture
def sample_data():
    """Sample test data."""
    return {
        "id": 1,
        "name": "Test Item",
        "price": 29.99,
        "is_active": True,
    }
```

## Fixture Scopes

```python
# Function scope (default) - new instance for each test
@pytest.fixture(scope="function")
def per_test_client():
    return TestClient(app)

# Class scope - shared within test class
@pytest.fixture(scope="class")
def class_client():
    return TestClient(app)

# Module scope - shared within test module
@pytest.fixture(scope="module")
def module_client():
    return TestClient(app)

# Session scope - shared across all tests
@pytest.fixture(scope="session")
def session_client():
    return TestClient(app)
```

## Parameterized Fixtures

### Parametrize Test Data
```python
@pytest.fixture(params=[
    {"id": 1, "name": "Item A"},
    {"id": 2, "name": "Item B"},
    {"id": 3, "name": "Item C"},
])
def item_data(request):
    return request.param

def test_get_item(client, item_data):
    response = client.get(f"/items/{item_data['id']}")
    assert response.status_code == 200
```

### Parametrize with IDs
```python
@pytest.fixture(params=[
    pytest.param({"status": 200}, id="success"),
    pytest.param({"status": 404}, id="not_found"),
    pytest.param({"status": 422}, id="validation_error"),
])
def expected_response(request):
    return request.param
```

## Factory Fixtures

### Simple Factory
```python
@pytest.fixture
def create_item():
    """Factory to create test items."""
    created_items = []

    def _create_item(name="Test Item", price=10.0, **kwargs):
        item = {
            "id": len(created_items) + 1,
            "name": name,
            "price": price,
            **kwargs
        }
        created_items.append(item)
        return item

    yield _create_item

    # Cleanup if needed
    created_items.clear()

def test_create_multiple_items(create_item):
    item1 = create_item(name="Item 1", price=10.0)
    item2 = create_item(name="Item 2", price=20.0)
    assert item1["id"] != item2["id"]
```

### Async Factory
```python
@pytest.fixture
async def create_user(async_client):
    """Factory to create test users via API."""
    created_users = []

    async def _create_user(email=None, password="testpass123"):
        if email is None:
            email = f"user{len(created_users)}@test.com"

        response = await async_client.post(
            "/users",
            json={"email": email, "password": password}
        )
        user = response.json()
        created_users.append(user)
        return user

    yield _create_user

    # Cleanup
    for user in created_users:
        await async_client.delete(f"/users/{user['id']}")
```

## Database Fixtures

### SQLAlchemy Test Database
```python
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app

TEST_DATABASE_URL = "sqlite:///:memory:"

@pytest.fixture(scope="function")
def db_session():
    """Create a test database session."""
    engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestSessionLocal = sessionmaker(bind=engine)

    # Create tables
    Base.metadata.create_all(bind=engine)

    session = TestSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)

@pytest.fixture
def client(db_session):
    """Test client with database override."""
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()
```

### Async Database Fixture
```python
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

@pytest_asyncio.fixture
async def async_db_session():
    """Async test database session."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async_session = async_sessionmaker(engine, class_=AsyncSession)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()
```

## Authentication Fixtures

### JWT Token Fixture
```python
from app.core.security import create_access_token

@pytest.fixture
def test_user():
    """Test user data."""
    return {
        "id": 1,
        "email": "test@example.com",
        "is_active": True,
    }

@pytest.fixture
def auth_token(test_user):
    """Generate auth token for test user."""
    return create_access_token(subject=test_user["id"])

@pytest.fixture
def auth_headers(auth_token):
    """Authorization headers."""
    return {"Authorization": f"Bearer {auth_token}"}

@pytest.fixture
def authenticated_client(client, auth_headers):
    """Client with authentication headers preset."""
    client.headers.update(auth_headers)
    return client
```

### Multiple User Roles
```python
@pytest.fixture(params=["user", "admin", "superuser"])
def user_role(request):
    return request.param

@pytest.fixture
def role_token(user_role):
    """Token with specific role."""
    return create_access_token(
        subject="1",
        additional_claims={"role": user_role}
    )
```

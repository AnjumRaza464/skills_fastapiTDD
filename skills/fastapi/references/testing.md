# Testing Patterns

## Table of Contents
- [Test Setup](#test-setup)
- [Unit Tests](#unit-tests)
- [Integration Tests](#integration-tests)
- [API Tests](#api-tests)
- [Mocking & Fixtures](#mocking--fixtures)
- [Test Database](#test-database)
- [Coverage](#coverage)

## Test Setup

### conftest.py
```python
# tests/conftest.py
import asyncio
from collections.abc import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.main import app
from app.config import settings
from app.db.session import Base
from app.api.deps import get_db
from app.core.security import hash_password
from app.models.user import User

# Test database
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test.db"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)

@pytest.fixture(scope="session")
def event_loop() -> Generator:
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestSessionLocal() as session:
        yield session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac

    app.dependency_overrides.clear()

@pytest_asyncio.fixture
async def test_user(db_session: AsyncSession) -> User:
    user = User(
        email="test@example.com",
        hashed_password=hash_password("testpassword"),
        full_name="Test User",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user

@pytest_asyncio.fixture
async def auth_headers(test_user: User) -> dict:
    from app.core.security import create_access_token
    token = create_access_token(test_user.id)
    return {"Authorization": f"Bearer {token}"}
```

### pyproject.toml Config
```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
addopts = "-v --strict-markers"
markers = [
    "slow: marks tests as slow",
    "integration: marks tests as integration tests",
]

[tool.coverage.run]
source = ["app"]
omit = ["app/tests/*", "app/migrations/*"]

[tool.coverage.report]
exclude_lines = [
    "pragma: no cover",
    "def __repr__",
    "raise NotImplementedError",
    "if TYPE_CHECKING:",
]
```

## Unit Tests

### Testing Services
```python
# tests/unit/test_security.py
import pytest
from app.core.security import hash_password, verify_password, create_access_token, decode_token

def test_password_hashing():
    password = "testpassword123"
    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed)
    assert not verify_password("wrongpassword", hashed)

def test_jwt_token_creation():
    user_id = 123
    token = create_access_token(user_id)

    payload = decode_token(token)
    assert payload is not None
    assert payload["sub"] == str(user_id)
    assert payload["type"] == "access"

def test_invalid_token():
    payload = decode_token("invalid.token.here")
    assert payload is None
```

### Testing CRUD
```python
# tests/unit/test_crud_user.py
import pytest
from app.crud.user import user_crud
from app.schemas.user import UserCreate

pytestmark = pytest.mark.asyncio

async def test_create_user(db_session):
    user_in = UserCreate(
        email="new@example.com",
        password="newpassword123",
        full_name="New User",
    )
    user = await user_crud.create(db_session, obj_in=user_in)

    assert user.email == "new@example.com"
    assert user.full_name == "New User"
    assert user.hashed_password != "newpassword123"

async def test_get_user_by_email(db_session, test_user):
    user = await user_crud.get_by_email(db_session, email=test_user.email)
    assert user is not None
    assert user.id == test_user.id

async def test_authenticate_user(db_session, test_user):
    user = await user_crud.authenticate(
        db_session,
        email="test@example.com",
        password="testpassword",
    )
    assert user is not None
    assert user.id == test_user.id

async def test_authenticate_wrong_password(db_session, test_user):
    user = await user_crud.authenticate(
        db_session,
        email="test@example.com",
        password="wrongpassword",
    )
    assert user is None
```

## Integration Tests

### Testing Database Operations
```python
# tests/integration/test_user_flow.py
import pytest
from sqlalchemy import select
from app.models.user import User
from app.crud.user import user_crud
from app.schemas.user import UserCreate, UserUpdate

pytestmark = pytest.mark.asyncio

async def test_user_lifecycle(db_session):
    # Create
    user_in = UserCreate(email="lifecycle@example.com", password="password123")
    user = await user_crud.create(db_session, obj_in=user_in)
    assert user.id is not None

    # Read
    retrieved = await user_crud.get(db_session, id=user.id)
    assert retrieved.email == user.email

    # Update
    update_data = UserUpdate(full_name="Updated Name")
    updated = await user_crud.update(db_session, db_obj=user, obj_in=update_data)
    assert updated.full_name == "Updated Name"

    # Delete
    deleted = await user_crud.delete(db_session, id=user.id)
    assert deleted is not None

    # Verify deletion
    result = await db_session.execute(select(User).where(User.id == user.id))
    assert result.scalar_one_or_none() is None
```

## API Tests

### Testing Endpoints
```python
# tests/integration/test_api_auth.py
import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio

async def test_register(client: AsyncClient):
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "register@example.com",
            "password": "registerpass123",
            "full_name": "Register User",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "register@example.com"
    assert "id" in data
    assert "password" not in data
    assert "hashed_password" not in data

async def test_login(client: AsyncClient, test_user):
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": "test@example.com", "password": "testpassword"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"

async def test_get_current_user(client: AsyncClient, auth_headers):
    response = await client.get("/api/v1/users/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "test@example.com"

async def test_unauthorized_access(client: AsyncClient):
    response = await client.get("/api/v1/users/me")
    assert response.status_code == 401
```

### Testing Error Cases
```python
# tests/integration/test_api_errors.py
import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio

async def test_register_duplicate_email(client: AsyncClient, test_user):
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": "test@example.com", "password": "password"},
    )
    assert response.status_code == 409
    assert "already registered" in response.json()["detail"].lower()

async def test_login_wrong_password(client: AsyncClient, test_user):
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": "test@example.com", "password": "wrongpassword"},
    )
    assert response.status_code == 401

async def test_validation_error(client: AsyncClient):
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "pass"},
    )
    assert response.status_code == 422
```

## Mocking & Fixtures

### Mocking External Services
```python
# tests/conftest.py
from unittest.mock import AsyncMock, patch

@pytest.fixture
def mock_email_service():
    with patch("app.services.email.send_email") as mock:
        mock.return_value = AsyncMock(return_value=True)
        yield mock

# Usage
async def test_password_reset_sends_email(client, test_user, mock_email_service):
    response = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "test@example.com"},
    )
    assert response.status_code == 200
    mock_email_service.assert_called_once()
```

### Factory Fixtures
```python
# tests/factories.py
from app.models.user import User
from app.core.security import hash_password

class UserFactory:
    @staticmethod
    async def create(db, **kwargs):
        defaults = {
            "email": f"user{id(kwargs)}@example.com",
            "hashed_password": hash_password("password123"),
            "full_name": "Test User",
            "is_active": True,
        }
        defaults.update(kwargs)
        user = User(**defaults)
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user

# Usage in conftest.py
@pytest_asyncio.fixture
async def user_factory(db_session):
    async def _create(**kwargs):
        return await UserFactory.create(db_session, **kwargs)
    return _create

# Usage in tests
async def test_multiple_users(user_factory):
    user1 = await user_factory(email="user1@example.com")
    user2 = await user_factory(email="user2@example.com")
    assert user1.id != user2.id
```

## Test Database

### PostgreSQL Test Container
```python
# tests/conftest.py
import pytest
from testcontainers.postgres import PostgresContainer

@pytest.fixture(scope="session")
def postgres_container():
    with PostgresContainer("postgres:16-alpine") as postgres:
        yield postgres

@pytest.fixture(scope="session")
def test_database_url(postgres_container):
    return postgres_container.get_connection_url().replace(
        "postgresql://", "postgresql+asyncpg://"
    )
```

### Isolate Tests with Transactions
```python
@pytest_asyncio.fixture
async def db_session():
    async with test_engine.connect() as conn:
        trans = await conn.begin()
        async_session = AsyncSession(bind=conn)

        yield async_session

        await trans.rollback()
        await async_session.close()
```

## Coverage

### Run Tests with Coverage
```bash
# Run all tests with coverage
pytest --cov=app --cov-report=html --cov-report=term

# Run specific test file
pytest tests/integration/test_auth.py -v

# Run tests matching pattern
pytest -k "test_login" -v

# Run marked tests
pytest -m integration -v

# Run with parallel execution
pytest -n auto
```

### Coverage Configuration
```toml
# pyproject.toml
[tool.coverage.run]
source = ["app"]
branch = true
omit = [
    "app/__init__.py",
    "app/config.py",
    "app/tests/*",
]

[tool.coverage.report]
fail_under = 80
show_missing = true
exclude_lines = [
    "pragma: no cover",
    "if TYPE_CHECKING:",
    "raise NotImplementedError",
]
```

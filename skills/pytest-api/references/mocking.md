# Mocking External Services

## Table of Contents
- [Basic Mocking](#basic-mocking)
- [Mocking HTTP Requests](#mocking-http-requests)
- [Mocking Database](#mocking-database)
- [Mocking Dependencies](#mocking-dependencies)
- [Mocking Time](#mocking-time)
- [Mocking Async Functions](#mocking-async-functions)

## Basic Mocking

### Using unittest.mock
```python
from unittest.mock import Mock, patch, MagicMock, AsyncMock

def test_with_mock():
    mock_service = Mock()
    mock_service.get_data.return_value = {"key": "value"}

    result = mock_service.get_data()

    assert result == {"key": "value"}
    mock_service.get_data.assert_called_once()
```

### Patching Functions
```python
from unittest.mock import patch

@patch("app.services.email.send_email")
def test_send_notification(mock_send_email, client):
    mock_send_email.return_value = True

    response = client.post("/notify", json={"email": "test@test.com"})

    assert response.status_code == 200
    mock_send_email.assert_called_once_with("test@test.com")
```

### Patching with Context Manager
```python
def test_external_api():
    with patch("app.services.external.fetch_data") as mock_fetch:
        mock_fetch.return_value = {"status": "ok"}

        result = fetch_and_process()

        assert result["status"] == "ok"
```

## Mocking HTTP Requests

### Using responses library
```python
import responses

@responses.activate
def test_external_api_call(client):
    responses.add(
        responses.GET,
        "https://api.example.com/data",
        json={"result": "success"},
        status=200,
    )

    response = client.get("/fetch-external")

    assert response.status_code == 200
    assert response.json()["result"] == "success"
```

### Using httpx_mock (for async)
```python
import pytest
from pytest_httpx import HTTPXMock

@pytest.mark.asyncio
async def test_async_http_call(async_client, httpx_mock: HTTPXMock):
    httpx_mock.add_response(
        url="https://api.example.com/data",
        json={"result": "success"},
    )

    response = await async_client.get("/fetch-external")

    assert response.status_code == 200
```

### Using respx (for httpx)
```python
import respx
import httpx

@respx.mock
@pytest.mark.asyncio
async def test_with_respx():
    respx.get("https://api.example.com/users").mock(
        return_value=httpx.Response(200, json=[{"id": 1, "name": "Test"}])
    )

    async with httpx.AsyncClient() as client:
        response = await client.get("https://api.example.com/users")

    assert response.json()[0]["name"] == "Test"
```

## Mocking Database

### Mocking SQLAlchemy Session
```python
from unittest.mock import MagicMock

@pytest.fixture
def mock_db():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = {
        "id": 1,
        "name": "Test"
    }
    return db

def test_get_user(mock_db):
    from app.crud.user import get_user

    result = get_user(mock_db, user_id=1)

    assert result["id"] == 1
    mock_db.query.assert_called_once()
```

### Mocking CRUD Operations
```python
@pytest.fixture
def mock_user_crud():
    with patch("app.api.deps.user_crud") as mock:
        mock.get.return_value = {"id": 1, "email": "test@test.com"}
        mock.get_by_email.return_value = None
        mock.create.return_value = {"id": 2, "email": "new@test.com"}
        yield mock

def test_create_user(client, mock_user_crud):
    response = client.post("/users", json={"email": "new@test.com", "password": "pass"})

    assert response.status_code == 201
    mock_user_crud.create.assert_called_once()
```

## Mocking Dependencies

### Override FastAPI Dependencies
```python
from app.api.deps import get_current_user, get_db
from app.main import app

def test_with_mocked_user(client):
    mock_user = {"id": 1, "email": "test@test.com", "is_active": True}

    app.dependency_overrides[get_current_user] = lambda: mock_user

    response = client.get("/users/me")

    assert response.status_code == 200
    assert response.json()["email"] == "test@test.com"

    app.dependency_overrides.clear()

@pytest.fixture
def override_auth():
    """Fixture to override auth dependency."""
    mock_user = {"id": 1, "email": "test@test.com"}
    app.dependency_overrides[get_current_user] = lambda: mock_user
    yield
    app.dependency_overrides.clear()

def test_protected_endpoint(client, override_auth):
    response = client.get("/protected")
    assert response.status_code == 200
```

## Mocking Time

### Freeze Time
```python
from freezegun import freeze_time
from datetime import datetime

@freeze_time("2024-01-15 12:00:00")
def test_time_sensitive_feature(client):
    response = client.get("/current-time")

    assert response.json()["time"] == "2024-01-15T12:00:00"

@freeze_time("2024-01-15")
def test_expired_token(client):
    # Token created "yesterday" should be expired
    old_token = create_token_with_date("2024-01-14")

    response = client.get("/protected", headers={"Authorization": f"Bearer {old_token}"})

    assert response.status_code == 401
```

### Time Travel
```python
from freezegun import freeze_time

def test_token_expiry():
    with freeze_time("2024-01-15 12:00:00") as frozen_time:
        token = create_access_token(user_id=1, expires_in=60)  # 60 seconds

        # Token should be valid
        assert verify_token(token) is True

        # Move forward 2 minutes
        frozen_time.tick(delta=timedelta(minutes=2))

        # Token should be expired
        assert verify_token(token) is False
```

## Mocking Async Functions

### AsyncMock
```python
from unittest.mock import AsyncMock

@pytest.fixture
def mock_async_service():
    service = AsyncMock()
    service.fetch_data.return_value = {"data": "test"}
    return service

@pytest.mark.asyncio
async def test_async_endpoint(async_client, mock_async_service):
    with patch("app.services.async_service", mock_async_service):
        response = await async_client.get("/async-data")

    assert response.status_code == 200
    mock_async_service.fetch_data.assert_awaited_once()
```

### Mocking Async Context Managers
```python
from unittest.mock import AsyncMock, MagicMock

@pytest.fixture
def mock_async_db():
    mock = MagicMock()
    mock.__aenter__ = AsyncMock(return_value=mock)
    mock.__aexit__ = AsyncMock(return_value=None)
    mock.execute = AsyncMock(return_value=MagicMock(scalars=lambda: MagicMock(all=lambda: [])))
    return mock
```

### Side Effects for Async
```python
async def async_side_effect(*args, **kwargs):
    await asyncio.sleep(0.1)
    return {"processed": True}

@pytest.mark.asyncio
async def test_with_async_side_effect():
    mock = AsyncMock(side_effect=async_side_effect)

    result = await mock()

    assert result["processed"] is True
```

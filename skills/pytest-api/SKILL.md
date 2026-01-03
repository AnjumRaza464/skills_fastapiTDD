---
name: pytest-api
description: |
  Comprehensive pytest skill for testing FastAPI/REST API endpoints. Use when: (1) Writing tests for API endpoints, (2) Setting up pytest fixtures for FastAPI, (3) Testing async endpoints, (4) Mocking external services, (5) Testing authentication/authorization, (6) Writing integration tests, (7) Setting up test databases, (8) Generating test coverage reports, or (9) Any pytest-related API testing task.
---

# Pytest API Testing Skill

Write production-quality tests for FastAPI and REST API endpoints.

## Quick Start

### Setup Test Environment
```bash
pip install pytest pytest-asyncio httpx pytest-cov
```

### Basic Test Structure
```
project/
├── app/
│   └── main.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py      # Shared fixtures
│   ├── test_endpoints.py
│   └── test_models.py
└── pyproject.toml
```

## Core Patterns

### 1. FastAPI Test Client Setup (conftest.py)
```python
import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient, ASGITransport

from app.main import app

# Sync client
@pytest.fixture
def client():
    return TestClient(app)

# Async client
@pytest.fixture
async def async_client():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as ac:
        yield ac
```

### 2. Basic Endpoint Test
```python
def test_get_items(client):
    response = client.get("/items")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_get_item_by_id(client):
    response = client.get("/items/1")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
```

### 3. Async Endpoint Test
```python
import pytest

@pytest.mark.asyncio
async def test_async_endpoint(async_client):
    response = await async_client.get("/items")
    assert response.status_code == 200
```

### 4. Testing with Query Parameters
```python
def test_with_query_params(client):
    response = client.get("/items", params={"skip": 0, "limit": 10})
    assert response.status_code == 200
    assert len(response.json()) <= 10
```

### 5. Testing POST/PUT/DELETE
```python
def test_create_item(client):
    payload = {"name": "Test Item", "price": 10.5}
    response = client.post("/items", json=payload)
    assert response.status_code == 201
    assert response.json()["name"] == "Test Item"

def test_update_item(client):
    response = client.put("/items/1", json={"name": "Updated"})
    assert response.status_code == 200

def test_delete_item(client):
    response = client.delete("/items/1")
    assert response.status_code == 204
```

### 6. Testing Authentication
```python
@pytest.fixture
def auth_headers():
    return {"Authorization": "Bearer test-token"}

def test_protected_endpoint(client, auth_headers):
    response = client.get("/protected", headers=auth_headers)
    assert response.status_code == 200

def test_unauthorized_access(client):
    response = client.get("/protected")
    assert response.status_code == 401
```

### 7. Testing Error Responses
```python
def test_not_found(client):
    response = client.get("/items/999999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()

def test_validation_error(client):
    response = client.post("/items", json={"invalid": "data"})
    assert response.status_code == 422
```

## Reference Guides

- **Fixtures & Factories**: See [references/fixtures.md](references/fixtures.md) for advanced fixture patterns
- **Mocking**: See [references/mocking.md](references/mocking.md) for mocking external services
- **Database Testing**: See [references/database.md](references/database.md) for test database setup
- **Coverage**: See [references/coverage.md](references/coverage.md) for coverage configuration

## pyproject.toml Configuration

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
addopts = "-v --strict-markers -x"
markers = [
    "slow: marks tests as slow",
    "integration: marks integration tests",
]

[tool.coverage.run]
source = ["app"]
omit = ["tests/*"]

[tool.coverage.report]
fail_under = 80
show_missing = true
```

## Quick Commands

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test file
pytest tests/test_endpoints.py

# Run tests matching pattern
pytest -k "test_get"

# Run with verbose output
pytest -v

# Stop on first failure
pytest -x

# Run async tests only
pytest -m asyncio
```

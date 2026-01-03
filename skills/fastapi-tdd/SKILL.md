---
name: fastapi-tdd
description: Test-driven development workflow for FastAPI endpoints. Use when building, testing, or debugging FastAPI applications with pytest. Guides test-first development including: (1) Writing tests before implementation, (2) Testing HTTP methods (GET, POST, PUT, DELETE), (3) Database operation testing, (4) Authentication and authorization testing, (5) Error handling and validation testing. Provides pytest patterns, fixtures, and concrete examples for comprehensive endpoint testing.
---

# FastAPI Test-Driven Development

## Overview

This skill guides test-driven development (TDD) for FastAPI applications using pytest. Follow this workflow to build robust, well-tested endpoints by writing tests first.

## TDD Workflow for FastAPI

### 1. Red Phase: Write the Failing Test

Start by writing a test for the endpoint you want to build. The test should fail initially because the endpoint doesn't exist yet.

**Pattern:**
```python
def test_get_user_returns_200():
    response = client.get("/users/1")
    assert response.status_code == 200
    assert response.json()["id"] == 1
```

### 2. Green Phase: Make the Test Pass

Implement the minimal code needed to make the test pass. Don't add extra features yet.

**Pattern:**
```python
@app.get("/users/{user_id}")
def get_user(user_id: int):
    return {"id": user_id, "name": "John"}
```

### 3. Refactor Phase: Improve Code Quality

Once the test passes, refactor the code without breaking the test. Add error handling, validation, and proper structure.

## Quick Start

Use pytest with FastAPI's TestClient. See `scripts/conftest.py` for fixture setup.

### Basic Test Structure
```python
from fastapi.testclient import TestClient

def test_endpoint_method(client):
    response = client.get("/endpoint")
    assert response.status_code == 200
```

### Running Tests
```bash
pytest                    # Run all tests
pytest -v               # Verbose output
pytest test_file.py     # Run specific file
pytest -k test_name     # Run specific test
pytest --cov            # With coverage report
```

## Test Scenarios

### HTTP Method Testing

Test different HTTP verbs (GET, POST, PUT, DELETE) with proper status codes and response validation.

**File:** See `references/http-testing.md` for detailed patterns and status code examples.

### Database Operations

Test endpoints that interact with databases (create, read, update, delete).

**File:** See `references/database-testing.md` for SQLAlchemy mocking and integration patterns.

### Authentication & Authorization

Test secured endpoints with tokens, credentials, and permission checks.

**File:** See `references/auth-testing.md` for JWT, OAuth, and permission testing patterns.

### Error Handling & Validation

Test request validation, error responses, and edge cases.

**File:** See `references/error-testing.md` for validation patterns and error response testing.

## Fixtures

Create reusable test fixtures in `conftest.py`:
- `client` - TestClient instance for making requests
- `db` - Database session for setup/teardown
- `authenticated_client` - Client with authorization headers

See `scripts/conftest.py` for example fixture implementations.

## Example Test Files

Complete working examples provided in `assets/`:
- `test_basic_endpoints.py` - GET, POST, PUT, DELETE examples
- `test_database.py` - Database CRUD testing
- `test_auth.py` - Authentication and authorization testing
- `test_validation.py` - Request validation and error handling

Use these as templates for your own tests.

## Best Practices

1. **One assertion per test when possible** - Easier to debug failures
2. **Use descriptive test names** - Name should explain what is being tested
3. **Setup, Act, Assert pattern** - Arrange data, perform action, verify results
4. **Mock external dependencies** - Use mocks for APIs, emails, etc.
5. **Test edge cases** - Empty inputs, invalid IDs, unauthorized access
6. **Isolate tests** - Each test should be independent and repeatable
7. **Use fixtures** - Share common setup code across tests
8. **Keep tests focused** - Test one behavior per test

## Coverage

Check test coverage to identify untested code:

```bash
pytest --cov=app --cov-report=html
```

Aim for 80%+ coverage on critical paths.

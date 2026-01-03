# Authentication & Authorization Testing

Testing secured endpoints with JWT tokens, API keys, OAuth, and permission checks.

## JWT Token Testing

### Setup

```python
# conftest.py - Fixture for JWT token
from datetime import datetime, timedelta
import jwt

SECRET_KEY = "test-secret-key"
ALGORITHM = "HS256"

@pytest.fixture
def valid_token():
    """Create a valid JWT token for testing."""
    payload = {
        "sub": "test_user",
        "user_id": 1,
        "exp": datetime.utcnow() + timedelta(hours=1)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return token


@pytest.fixture
def expired_token():
    """Create an expired JWT token."""
    payload = {
        "sub": "test_user",
        "user_id": 1,
        "exp": datetime.utcnow() - timedelta(hours=1)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return token


@pytest.fixture
def auth_headers(valid_token):
    """Headers with valid JWT token."""
    return {"Authorization": f"Bearer {valid_token}"}
```

### JWT Testing Patterns

```python
def test_protected_endpoint_requires_auth(client):
    """Test that protected endpoint rejects unauthenticated requests."""
    response = client.get("/api/protected")
    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"


def test_protected_endpoint_with_valid_token(client, auth_headers):
    """Test accessing protected endpoint with valid token."""
    response = client.get("/api/protected", headers=auth_headers)
    assert response.status_code == 200


def test_protected_endpoint_with_expired_token(client, expired_token):
    """Test that expired token is rejected."""
    headers = {"Authorization": f"Bearer {expired_token}"}
    response = client.get("/api/protected", headers=headers)
    assert response.status_code == 401
    assert "expired" in response.json()["detail"].lower()


def test_protected_endpoint_with_invalid_token(client):
    """Test that malformed token is rejected."""
    headers = {"Authorization": "Bearer invalid.token.here"}
    response = client.get("/api/protected", headers=headers)
    assert response.status_code == 401


def test_missing_bearer_prefix(client, valid_token):
    """Test that missing 'Bearer' prefix is rejected."""
    headers = {"Authorization": valid_token}
    response = client.get("/api/protected", headers=headers)
    assert response.status_code == 401


def test_wrong_auth_scheme(client, valid_token):
    """Test that wrong auth scheme is rejected."""
    headers = {"Authorization": f"Basic {valid_token}"}
    response = client.get("/api/protected", headers=headers)
    assert response.status_code == 401
```

## Permission/Authorization Testing

```python
def test_user_can_access_own_data(client, auth_headers, sample_user):
    """Test user can read their own data."""
    response = client.get(f"/users/{sample_user.id}", headers=auth_headers)
    assert response.status_code == 200


def test_user_cannot_access_other_data(client, auth_headers, other_user):
    """Test user cannot read another user's data."""
    response = client.get(f"/users/{other_user.id}", headers=auth_headers)
    assert response.status_code == 403
    assert "permission" in response.json()["detail"].lower()


def test_admin_can_access_all_data(client, admin_headers, sample_user):
    """Test admin user can access any user's data."""
    response = client.get(f"/users/{sample_user.id}", headers=admin_headers)
    assert response.status_code == 200


def test_non_admin_cannot_delete(client, auth_headers):
    """Test that regular user cannot delete."""
    response = client.delete("/users/1", headers=auth_headers)
    assert response.status_code == 403


def test_admin_can_delete(client, admin_headers):
    """Test that admin can delete."""
    response = client.delete("/users/1", headers=admin_headers)
    assert response.status_code == 204
```

## Role-Based Access Control (RBAC)

```python
@pytest.fixture
def user_token():
    """Token for regular user with 'user' role."""
    payload = {
        "sub": "user",
        "user_id": 1,
        "role": "user",
        "exp": datetime.utcnow() + timedelta(hours=1)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return token


@pytest.fixture
def admin_token():
    """Token for admin user with 'admin' role."""
    payload = {
        "sub": "admin",
        "user_id": 2,
        "role": "admin",
        "exp": datetime.utcnow() + timedelta(hours=1)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return token


def test_user_role_access(client, user_token):
    """Test user role can access user endpoints."""
    headers = {"Authorization": f"Bearer {user_token}"}
    response = client.get("/api/user-data", headers=headers)
    assert response.status_code == 200


def test_user_role_denied_admin_access(client, user_token):
    """Test user role cannot access admin endpoints."""
    headers = {"Authorization": f"Bearer {user_token}"}
    response = client.get("/api/admin-data", headers=headers)
    assert response.status_code == 403


def test_admin_role_access(client, admin_token):
    """Test admin role can access admin endpoints."""
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.get("/api/admin-data", headers=headers)
    assert response.status_code == 200
```

## API Key Testing

```python
@pytest.fixture
def valid_api_key():
    """Valid API key for testing."""
    return "test-api-key-123"


@pytest.fixture
def api_key_headers(valid_api_key):
    """Headers with API key."""
    return {"X-API-Key": valid_api_key}


def test_api_key_required(client):
    """Test that API key is required."""
    response = client.get("/api/data")
    assert response.status_code == 401


def test_valid_api_key(client, api_key_headers):
    """Test accessing endpoint with valid API key."""
    response = client.get("/api/data", headers=api_key_headers)
    assert response.status_code == 200


def test_invalid_api_key(client):
    """Test that invalid API key is rejected."""
    headers = {"X-API-Key": "wrong-key"}
    response = client.get("/api/data", headers=headers)
    assert response.status_code == 401


def test_api_key_case_sensitive(client, valid_api_key):
    """Test that API key is case sensitive."""
    headers = {"X-API-Key": valid_api_key.upper()}
    response = client.get("/api/data", headers=headers)
    # Should fail if case-sensitive, depends on implementation
    assert response.status_code in [200, 401]
```

## OAuth/Third-Party Auth Testing

```python
from unittest.mock import patch, MagicMock

def test_oauth_callback(client):
    """Test OAuth callback handling."""
    with patch('app.auth.get_user_from_oauth') as mock_oauth:
        mock_oauth.return_value = {"id": 1, "email": "oauth@example.com"}

        response = client.get("/auth/callback?code=auth_code")
        assert response.status_code == 200
        assert "access_token" in response.json()


def test_oauth_invalid_code(client):
    """Test invalid OAuth code."""
    with patch('app.auth.get_user_from_oauth') as mock_oauth:
        mock_oauth.side_effect = Exception("Invalid code")

        response = client.get("/auth/callback?code=invalid")
        assert response.status_code == 400
```

## Session Testing

```python
@pytest.fixture
def session_cookie():
    """Create a valid session cookie."""
    return "session_id=abc123xyz"


def test_session_required(client):
    """Test that session is required."""
    response = client.get("/api/protected")
    assert response.status_code == 401


def test_valid_session(client, session_cookie):
    """Test accessing with valid session."""
    client.cookies.set("session_id", "abc123xyz")
    response = client.get("/api/protected")
    assert response.status_code == 200


def test_expired_session(client):
    """Test that expired session is rejected."""
    client.cookies.set("session_id", "expired_session")
    response = client.get("/api/protected")
    assert response.status_code == 401
```

## Security Header Testing

```python
def test_cors_headers_present(client, auth_headers):
    """Test that CORS headers are present."""
    response = client.options("/api/data", headers=auth_headers)
    assert "access-control-allow-origin" in response.headers
    assert "access-control-allow-methods" in response.headers


def test_secure_headers(client, auth_headers):
    """Test that security headers are present."""
    response = client.get("/api/data", headers=auth_headers)
    assert "x-content-type-options" in response.headers
    assert response.headers["x-content-type-options"] == "nosniff"
```

## Multi-User Isolation

```python
def test_user_data_isolation(client, test_db):
    """Test that users only see their own data."""
    # Create two users
    user1_token = create_token(user_id=1)
    user2_token = create_token(user_id=2)

    headers1 = {"Authorization": f"Bearer {user1_token}"}
    headers2 = {"Authorization": f"Bearer {user2_token}"}

    # User1 creates data
    client.post("/data", json={"text": "User1 data"}, headers=headers1)

    # User2 tries to access User1's data
    response = client.get("/data/1", headers=headers2)
    assert response.status_code == 403
```

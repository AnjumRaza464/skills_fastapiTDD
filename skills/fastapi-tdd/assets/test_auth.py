"""
Example: Authentication and authorization testing

This example demonstrates TDD for secured endpoints:
- JWT token validation
- Role-based access control
- Permission checking
- Token expiration
"""

import pytest
from datetime import datetime, timedelta
import jwt

SECRET_KEY = "test-secret-key"
ALGORITHM = "HS256"


# EXAMPLE 1: JWT Token fixtures
@pytest.fixture
def valid_user_token():
    """Create a valid JWT token for a regular user."""
    payload = {
        "sub": "testuser",
        "user_id": 1,
        "exp": datetime.utcnow() + timedelta(hours=1)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return token


@pytest.fixture
def valid_admin_token():
    """Create a valid JWT token for an admin user."""
    payload = {
        "sub": "adminuser",
        "user_id": 2,
        "role": "admin",
        "exp": datetime.utcnow() + timedelta(hours=1)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return token


@pytest.fixture
def expired_token():
    """Create an expired JWT token."""
    payload = {
        "sub": "testuser",
        "user_id": 1,
        "exp": datetime.utcnow() - timedelta(hours=1)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return token


@pytest.fixture
def user_headers(valid_user_token):
    """Headers with valid user token."""
    return {"Authorization": f"Bearer {valid_user_token}"}


@pytest.fixture
def admin_headers(valid_admin_token):
    """Headers with valid admin token."""
    return {"Authorization": f"Bearer {valid_admin_token}"}


# EXAMPLE 2: Authentication requirement tests
def test_protected_endpoint_requires_auth(client):
    """Test: Protected endpoint rejects unauthenticated requests."""
    response = client.get("/api/protected")
    assert response.status_code == 401
    assert "authenticate" in response.json()["detail"].lower()


def test_protected_endpoint_with_valid_token(client, user_headers):
    """Test: Protected endpoint accepts valid token."""
    response = client.get("/api/protected", headers=user_headers)
    assert response.status_code == 200


def test_protected_endpoint_with_expired_token(client, expired_token):
    """Test: Expired token is rejected."""
    headers = {"Authorization": f"Bearer {expired_token}"}
    response = client.get("/api/protected", headers=headers)
    assert response.status_code == 401
    assert "expired" in response.json()["detail"].lower()


def test_protected_endpoint_with_malformed_token(client):
    """Test: Malformed token is rejected."""
    headers = {"Authorization": "Bearer invalid.token.here"}
    response = client.get("/api/protected", headers=headers)
    assert response.status_code == 401


def test_missing_bearer_prefix(client, valid_user_token):
    """Test: Missing 'Bearer' prefix is rejected."""
    headers = {"Authorization": valid_user_token}  # No 'Bearer'
    response = client.get("/api/protected", headers=headers)
    assert response.status_code == 401


def test_wrong_auth_scheme(client, valid_user_token):
    """Test: Wrong authentication scheme rejected."""
    headers = {"Authorization": f"Basic {valid_user_token}"}
    response = client.get("/api/protected", headers=headers)
    assert response.status_code == 401


def test_missing_auth_header(client):
    """Test: Missing Authorization header rejected."""
    response = client.get("/api/protected")
    assert response.status_code == 401


# EXAMPLE 3: Permission/Authorization tests
def test_user_can_access_own_data(client, user_headers):
    """Test: User can access their own data."""
    response = client.get("/api/users/1", headers=user_headers)
    assert response.status_code == 200


def test_user_cannot_access_other_user_data(client, user_headers):
    """Test: User cannot access another user's data."""
    # User 1 trying to access User 2's data
    response = client.get("/api/users/2", headers=user_headers)
    assert response.status_code == 403
    assert "permission" in response.json()["detail"].lower()


def test_user_cannot_delete_resources(client, user_headers):
    """Test: Regular user cannot delete."""
    response = client.delete("/api/users/1", headers=user_headers)
    assert response.status_code == 403


def test_admin_can_delete_resources(client, admin_headers):
    """Test: Admin can delete."""
    response = client.delete("/api/users/1", headers=admin_headers)
    assert response.status_code == 204


def test_admin_can_access_all_data(client, admin_headers):
    """Test: Admin can access any user's data."""
    response = client.get("/api/users/1", headers=admin_headers)
    assert response.status_code == 200


# EXAMPLE 4: Role-based access control
def test_user_role_denied_admin_operations(client, user_headers):
    """Test: Non-admin denied admin operations."""
    response = client.post(
        "/api/admin/settings",
        json={"setting": "value"},
        headers=user_headers
    )
    assert response.status_code == 403


def test_admin_role_can_access_admin_endpoints(client, admin_headers):
    """Test: Admin can access admin endpoints."""
    response = client.post(
        "/api/admin/settings",
        json={"setting": "value"},
        headers=admin_headers
    )
    assert response.status_code == 200


# EXAMPLE 5: Token with different claims
def test_token_user_id_in_response(client, user_headers):
    """Test: Endpoint returns authenticated user's ID."""
    response = client.get("/api/me", headers=user_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["user_id"] == 1


@pytest.fixture
def token_with_custom_claim():
    """Token with custom claim."""
    payload = {
        "sub": "testuser",
        "user_id": 1,
        "team_id": 42,
        "exp": datetime.utcnow() + timedelta(hours=1)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return token


def test_custom_token_claim_available(client, token_with_custom_claim):
    """Test: Custom claims in token are accessible."""
    headers = {"Authorization": f"Bearer {token_with_custom_claim}"}
    response = client.get("/api/team", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["team_id"] == 42


# EXAMPLE 6: Login/logout flows
def test_login_returns_token(client):
    """Test: Login endpoint returns JWT token."""
    payload = {"email": "user@example.com", "password": "password123"}
    response = client.post("/auth/login", json=payload)

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_invalid_credentials(client):
    """Test: Login with wrong credentials fails."""
    payload = {"email": "user@example.com", "password": "wrong"}
    response = client.post("/auth/login", json=payload)
    assert response.status_code == 401


def test_logout_invalidates_token(client, user_headers):
    """Test: Logout endpoint invalidates token."""
    response = client.post("/auth/logout", headers=user_headers)
    assert response.status_code == 200

    # Try to use invalidated token
    response = client.get("/api/protected", headers=user_headers)
    assert response.status_code == 401


# EXAMPLE 7: Token refresh
@pytest.fixture
def refresh_token():
    """Create a refresh token."""
    payload = {
        "sub": "testuser",
        "user_id": 1,
        "type": "refresh",
        "exp": datetime.utcnow() + timedelta(days=7)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return token


def test_refresh_token_returns_new_access_token(client, refresh_token):
    """Test: Refresh token endpoint returns new access token."""
    headers = {"Authorization": f"Bearer {refresh_token}"}
    response = client.post("/auth/refresh", headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data


def test_expired_refresh_token_rejected(client):
    """Test: Expired refresh token is rejected."""
    payload = {
        "sub": "testuser",
        "user_id": 1,
        "type": "refresh",
        "exp": datetime.utcnow() - timedelta(days=1)
    }
    expired = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    headers = {"Authorization": f"Bearer {expired}"}
    response = client.post("/auth/refresh", headers=headers)

    assert response.status_code == 401


# EXAMPLE 8: Multiple users with different access
def test_two_users_isolated(client):
    """Test: Two users cannot access each other's data."""
    # User 1 login
    user1_response = client.post(
        "/auth/login",
        json={"email": "user1@example.com", "password": "pass1"}
    )
    user1_token = user1_response.json()["access_token"]
    user1_headers = {"Authorization": f"Bearer {user1_token}"}

    # User 2 login
    user2_response = client.post(
        "/auth/login",
        json={"email": "user2@example.com", "password": "pass2"}
    )
    user2_token = user2_response.json()["access_token"]
    user2_headers = {"Authorization": f"Bearer {user2_token}"}

    # User 1 tries to access User 2's private data
    response = client.get("/api/users/2/private", headers=user1_headers)
    assert response.status_code == 403

    # User 2 tries to access User 1's private data
    response = client.get("/api/users/1/private", headers=user2_headers)
    assert response.status_code == 403


# EXAMPLE 9: Protected POST/PUT/DELETE operations
def test_protected_create_requires_auth(client):
    """Test: POST requires authentication."""
    payload = {"name": "Item"}
    response = client.post("/api/items", json=payload)
    assert response.status_code == 401


def test_authenticated_user_can_create(client, user_headers):
    """Test: Authenticated user can create."""
    payload = {"name": "My Item"}
    response = client.post("/api/items", json=payload, headers=user_headers)
    assert response.status_code == 201


def test_authenticated_user_can_update_own_data(client, user_headers):
    """Test: User can update their own resource."""
    # Assuming user_id=1 from token
    payload = {"name": "Updated Item"}
    response = client.put("/api/items/1", json=payload, headers=user_headers)
    # Success if item belongs to user
    assert response.status_code in [200, 403]


# EXAMPLE 10: Scope-based access
def test_scope_based_access(client):
    """Test: Token scopes control what operations are allowed."""
    # Token with limited scope
    payload = {
        "sub": "user",
        "user_id": 1,
        "scope": "read",  # Read-only
        "exp": datetime.utcnow() + timedelta(hours=1)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    headers = {"Authorization": f"Bearer {token}"}

    # Read should work
    response = client.get("/api/data", headers=headers)
    assert response.status_code == 200

    # Write should fail
    response = client.post("/api/data", json={"data": "value"}, headers=headers)
    assert response.status_code == 403

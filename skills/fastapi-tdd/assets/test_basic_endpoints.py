"""
Example: Basic HTTP endpoint testing (GET, POST, PUT, DELETE)

This example demonstrates how to test CRUD endpoints following TDD:
1. Write test that fails
2. Implement endpoint to make test pass
3. Refactor to improve code quality
"""

import pytest
from fastapi.testclient import TestClient


# EXAMPLE 1: Testing GET endpoint
def test_get_item_success(client):
    """Test: GET endpoint returns 200 with item data."""
    response = client.get("/items/1")

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
    assert "name" in data
    assert "created_at" in data


def test_get_item_not_found(client):
    """Test: GET non-existent item returns 404."""
    response = client.get("/items/99999")
    assert response.status_code == 404


def test_get_items_list(client):
    """Test: GET list returns all items."""
    response = client.get("/items")

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


def test_get_items_with_pagination(client):
    """Test: GET respects pagination parameters."""
    response = client.get("/items?skip=0&limit=10")

    assert response.status_code == 200
    data = response.json()
    assert len(data) <= 10


# EXAMPLE 2: Testing POST endpoint (Create)
def test_create_item_success(client):
    """Test: POST creates new item and returns 201."""
    payload = {
        "name": "Test Item",
        "description": "A test item",
        "price": 29.99
    }

    response = client.post("/items", json=payload)

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Item"
    assert data["price"] == 29.99
    assert "id" in data


def test_create_item_missing_required_field(client):
    """Test: POST with missing required field returns 422."""
    payload = {"description": "Missing name field"}

    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_create_item_invalid_data_type(client):
    """Test: POST with invalid data type returns 422."""
    payload = {
        "name": "Test",
        "price": "not_a_number"  # Should be float
    }

    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_create_item_returns_new_id(client):
    """Test: Created item has unique ID."""
    payload1 = {"name": "Item 1"}
    payload2 = {"name": "Item 2"}

    response1 = client.post("/items", json=payload1)
    response2 = client.post("/items", json=payload2)

    id1 = response1.json()["id"]
    id2 = response2.json()["id"]

    assert id1 != id2


# EXAMPLE 3: Testing PUT endpoint (Update)
def test_update_item_success(client):
    """Test: PUT updates item and returns 200."""
    # Create item first
    create_payload = {"name": "Original Name"}
    create_response = client.post("/items", json=create_payload)
    item_id = create_response.json()["id"]

    # Update item
    update_payload = {"name": "Updated Name", "price": 49.99}
    response = client.put(f"/items/{item_id}", json=update_payload)

    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated Name"
    assert data["price"] == 49.99


def test_update_item_not_found(client):
    """Test: PUT non-existent item returns 404."""
    payload = {"name": "Updated"}
    response = client.put("/items/99999", json=payload)
    assert response.status_code == 404


def test_update_preserves_other_fields(client):
    """Test: PUT only updates specified fields."""
    # Create item
    create_payload = {"name": "Item", "description": "Original", "price": 10.00}
    create_response = client.post("/items", json=create_payload)
    item_id = create_response.json()["id"]

    # Update only name
    update_payload = {"name": "Updated Name"}
    response = client.put(f"/items/{item_id}", json=update_payload)

    data = response.json()
    assert data["name"] == "Updated Name"
    # Price should remain unchanged
    assert data["price"] == 10.00


# EXAMPLE 4: Testing DELETE endpoint
def test_delete_item_success(client):
    """Test: DELETE removes item and returns 204."""
    # Create item
    create_response = client.post("/items", json={"name": "To Delete"})
    item_id = create_response.json()["id"]

    # Delete it
    response = client.delete(f"/items/{item_id}")
    assert response.status_code == 204


def test_delete_item_not_found(client):
    """Test: DELETE non-existent item returns 404."""
    response = client.delete("/items/99999")
    assert response.status_code == 404


def test_deleted_item_not_accessible(client):
    """Test: Deleted item cannot be retrieved."""
    # Create item
    create_response = client.post("/items", json={"name": "To Delete"})
    item_id = create_response.json()["id"]

    # Delete it
    client.delete(f"/items/{item_id}")

    # Try to get it
    response = client.get(f"/items/{item_id}")
    assert response.status_code == 404


# EXAMPLE 5: Response validation
def test_response_includes_all_fields(client):
    """Test: Response includes all expected fields."""
    response = client.get("/items/1")

    data = response.json()
    required_fields = ["id", "name", "created_at", "updated_at"]

    for field in required_fields:
        assert field in data, f"Missing field: {field}"


def test_response_field_types(client):
    """Test: Response fields have correct types."""
    response = client.get("/items/1")
    data = response.json()

    assert isinstance(data["id"], int)
    assert isinstance(data["name"], str)
    assert isinstance(data["created_at"], str)  # ISO format


# EXAMPLE 6: Testing with fixtures
@pytest.fixture
def sample_item(client):
    """Fixture: Create a sample item for testing."""
    response = client.post("/items", json={
        "name": "Sample Item",
        "description": "For testing"
    })
    return response.json()


def test_using_fixture(client, sample_item):
    """Test: Use fixture to provide test data."""
    response = client.get(f"/items/{sample_item['id']}")

    assert response.status_code == 200
    assert response.json()["name"] == "Sample Item"


# EXAMPLE 7: Testing error messages
def test_error_message_is_helpful(client):
    """Test: Error messages help identify the problem."""
    payload = {"price": "invalid"}
    response = client.post("/items", json=payload)

    assert response.status_code == 422
    error_detail = str(response.json()["detail"])
    assert "price" in error_detail.lower()  # Should mention the field

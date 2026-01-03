# HTTP Method Testing

Testing GET, POST, PUT, DELETE endpoints with proper status codes and response validation.

## Status Code Reference

| Code | Usage | Test Example |
|------|-------|--------------|
| 200 | Success | `assert response.status_code == 200` |
| 201 | Created | POST endpoint returns new resource |
| 204 | No Content | DELETE returns no body |
| 400 | Bad Request | Invalid input validation |
| 401 | Unauthorized | Missing authentication |
| 403 | Forbidden | Authenticated but no permission |
| 404 | Not Found | Resource doesn't exist |
| 500 | Server Error | Unhandled exception |

## GET Endpoint Testing

```python
def test_get_single_resource(client):
    """Test retrieving a single resource by ID."""
    response = client.get("/items/1")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
    assert "name" in data


def test_get_list(client):
    """Test retrieving a list of resources."""
    response = client.get("/items")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0


def test_get_with_query_params(client):
    """Test GET with query parameters for filtering."""
    response = client.get("/items?skip=0&limit=10")
    assert response.status_code == 200
    data = response.json()
    assert len(data) <= 10


def test_get_not_found(client):
    """Test GET for non-existent resource."""
    response = client.get("/items/99999")
    assert response.status_code == 404
```

## POST Endpoint Testing

```python
def test_create_resource(client):
    """Test creating a new resource."""
    payload = {"name": "New Item", "description": "Test item"}
    response = client.post("/items", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "New Item"
    assert "id" in data


def test_create_with_invalid_data(client):
    """Test POST with missing required fields."""
    payload = {"description": "No name"}
    response = client.post("/items", json=payload)
    assert response.status_code == 422  # Validation error


def test_create_returns_created_resource(client):
    """Test that created resource matches request."""
    payload = {"name": "Item", "price": 9.99}
    response = client.post("/items", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == payload["name"]
    assert data["price"] == payload["price"]
```

## PUT Endpoint Testing

```python
def test_update_resource(client):
    """Test updating an existing resource."""
    update_payload = {"name": "Updated Name", "description": "Updated"}
    response = client.put("/items/1", json=update_payload)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated Name"


def test_update_partial_fields(client):
    """Test PATCH for partial updates (if supported)."""
    update_payload = {"name": "Only Name Changed"}
    response = client.patch("/items/1", json=update_payload)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Only Name Changed"


def test_update_not_found(client):
    """Test updating non-existent resource."""
    payload = {"name": "Updated"}
    response = client.put("/items/99999", json=payload)
    assert response.status_code == 404
```

## DELETE Endpoint Testing

```python
def test_delete_resource(client):
    """Test deleting a resource."""
    response = client.delete("/items/1")
    assert response.status_code == 204


def test_delete_not_found(client):
    """Test deleting non-existent resource."""
    response = client.delete("/items/99999")
    assert response.status_code == 404


def test_resource_deleted(client):
    """Test that resource is actually deleted."""
    # Delete
    response = client.delete("/items/1")
    assert response.status_code == 204

    # Verify it's gone
    response = client.get("/items/1")
    assert response.status_code == 404
```

## Response Validation Patterns

```python
def test_response_structure(client):
    """Validate response has expected fields."""
    response = client.get("/items/1")
    data = response.json()

    required_fields = ["id", "name", "created_at"]
    for field in required_fields:
        assert field in data, f"Missing required field: {field}"


def test_response_types(client):
    """Validate response field types."""
    response = client.get("/items/1")
    data = response.json()

    assert isinstance(data["id"], int)
    assert isinstance(data["name"], str)
    assert isinstance(data["tags"], list)


def test_response_headers(client):
    """Validate response headers."""
    response = client.get("/items")
    assert response.headers["content-type"] == "application/json"
```

## Common Test Patterns

```python
def test_empty_list(client):
    """Test endpoint behavior with no data."""
    response = client.get("/items")
    assert response.status_code == 200
    assert response.json() == []


def test_pagination(client):
    """Test pagination parameters."""
    response = client.get("/items?page=1&per_page=10")
    assert response.status_code == 200
    data = response.json()
    assert "total" in data
    assert "items" in data


def test_sorting(client):
    """Test sorting parameters."""
    response = client.get("/items?sort=name&order=asc")
    assert response.status_code == 200
    data = response.json()
    # Verify sorting is applied
    names = [item["name"] for item in data]
    assert names == sorted(names)
```

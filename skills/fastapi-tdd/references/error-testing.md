# Error Handling & Validation Testing

Testing request validation, error responses, and edge cases.

## Input Validation Testing

### Required Field Validation

```python
def test_missing_required_field(client):
    """Test that missing required field returns 422."""
    payload = {"description": "No name"}  # name is required
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_multiple_missing_fields(client):
    """Test response with multiple missing fields."""
    payload = {}  # All fields missing
    response = client.post("/items", json=payload)
    assert response.status_code == 422
    errors = response.json()["detail"]
    assert len(errors) >= 2


def test_validation_error_includes_field_name(client):
    """Test that validation errors identify the field."""
    payload = {"price": "not_a_number"}
    response = client.post("/items", json=payload)
    assert response.status_code == 422
    error_detail = str(response.json()["detail"])
    assert "price" in error_detail.lower()
```

### Data Type Validation

```python
def test_string_field_requires_string(client):
    """Test that string field rejects non-strings."""
    payload = {"name": 12345}  # Should be string
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_integer_field_requires_integer(client):
    """Test that integer field rejects strings."""
    payload = {"quantity": "five"}  # Should be integer
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_float_field_accepts_numbers(client):
    """Test that float field accepts integers and floats."""
    payload = {"price": 10}  # Integer accepted for float
    response = client.post("/items", json=payload)
    assert response.status_code == 201


def test_boolean_field_type(client):
    """Test boolean field validation."""
    payload = {"is_active": "yes"}  # Should be boolean
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_datetime_field_format(client):
    """Test datetime field format validation."""
    payload = {"created_at": "invalid-date"}
    response = client.post("/items", json=payload)
    assert response.status_code == 422

    # Valid ISO format should work
    payload = {"created_at": "2024-01-01T12:00:00"}
    response = client.post("/items", json=payload)
    assert response.status_code == 201
```

### Range Validation

```python
def test_string_length_validation(client):
    """Test minimum/maximum string length."""
    # Too short
    payload = {"name": "a"}
    response = client.post("/items", json=payload)
    assert response.status_code == 422

    # Too long
    payload = {"name": "x" * 1000}
    response = client.post("/items", json=payload)
    assert response.status_code == 422

    # Valid length
    payload = {"name": "Valid Name"}
    response = client.post("/items", json=payload)
    assert response.status_code == 201


def test_number_range_validation(client):
    """Test minimum/maximum values."""
    # Too small
    payload = {"price": -10}
    response = client.post("/items", json=payload)
    assert response.status_code == 422

    # Too large
    payload = {"price": 1000000}
    response = client.post("/items", json=payload)
    assert response.status_code == 422

    # Valid range
    payload = {"price": 99.99}
    response = client.post("/items", json=payload)
    assert response.status_code == 201


def test_list_length_validation(client):
    """Test list min/max items."""
    # Too few items
    payload = {"tags": []}
    response = client.post("/items", json=payload)
    assert response.status_code == 422

    # Valid list
    payload = {"tags": ["tag1", "tag2", "tag3"]}
    response = client.post("/items", json=payload)
    assert response.status_code == 201
```

### Format Validation

```python
def test_email_validation(client):
    """Test email format validation."""
    invalid_emails = [
        "notanemail",
        "user@",
        "@example.com",
        "user@.com",
    ]

    for email in invalid_emails:
        payload = {"email": email}
        response = client.post("/users", json=payload)
        assert response.status_code == 422, f"Should reject {email}"

    # Valid email
    payload = {"email": "user@example.com"}
    response = client.post("/users", json=payload)
    assert response.status_code == 201


def test_url_validation(client):
    """Test URL format validation."""
    invalid_urls = ["notaurl", "http://", "example.com"]

    for url in invalid_urls:
        payload = {"website": url}
        response = client.post("/profiles", json=payload)
        assert response.status_code == 422

    # Valid URL
    payload = {"website": "https://example.com"}
    response = client.post("/profiles", json=payload)
    assert response.status_code == 201


def test_uuid_validation(client):
    """Test UUID format validation."""
    # Invalid UUID
    payload = {"id": "not-a-uuid"}
    response = client.post("/items", json=payload)
    assert response.status_code == 422

    # Valid UUID
    payload = {"id": "550e8400-e29b-41d4-a716-446655440000"}
    response = client.post("/items", json=payload)
    assert response.status_code == 201
```

## Business Logic Validation

```python
def test_custom_validation_error(client):
    """Test custom business logic validation."""
    # Example: start_date must be before end_date
    payload = {
        "start_date": "2024-12-31",
        "end_date": "2024-01-01"
    }
    response = client.post("/events", json=payload)
    assert response.status_code == 422
    assert "start_date" in str(response.json()["detail"])


def test_duplicate_prevention(client):
    """Test that duplicates are prevented."""
    payload = {"email": "unique@example.com"}

    # Create first
    response1 = client.post("/users", json=payload)
    assert response1.status_code == 201

    # Try duplicate
    response2 = client.post("/users", json=payload)
    assert response2.status_code == 400  # or 409 Conflict


def test_foreign_key_validation(client):
    """Test that foreign key must exist."""
    # Non-existent category_id
    payload = {"name": "Product", "category_id": 99999}
    response = client.post("/products", json=payload)
    assert response.status_code == 422


def test_enum_validation(client):
    """Test enum field validation."""
    # Invalid enum value
    payload = {"status": "invalid_status"}
    response = client.post("/orders", json=payload)
    assert response.status_code == 422

    # Valid enum value
    payload = {"status": "pending"}
    response = client.post("/orders", json=payload)
    assert response.status_code == 201
```

## Error Response Format

```python
def test_error_includes_detail(client):
    """Test that error response includes detail field."""
    response = client.post("/items", json={})
    assert response.status_code == 422
    assert "detail" in response.json()


def test_validation_error_structure(client):
    """Test validation error response structure."""
    response = client.post("/items", json={"price": "invalid"})
    assert response.status_code == 422

    data = response.json()
    assert "detail" in data
    errors = data["detail"]
    assert isinstance(errors, list)
    assert len(errors) > 0

    error = errors[0]
    assert "loc" in error  # Field location
    assert "msg" in error  # Error message
    assert "type" in error  # Error type


def test_404_error_message(client):
    """Test 404 error message."""
    response = client.get("/items/99999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_500_error_response(client):
    """Test 500 error handling."""
    # This requires a route that raises an exception
    response = client.get("/items/error")
    assert response.status_code == 500
    data = response.json()
    assert "detail" in data
```

## Edge Cases

```python
def test_empty_string_validation(client):
    """Test empty string handling."""
    payload = {"name": ""}
    response = client.post("/items", json=payload)
    # Should reject if min_length > 0
    assert response.status_code == 422


def test_whitespace_only_string(client):
    """Test whitespace-only string."""
    payload = {"name": "   "}
    response = client.post("/items", json=payload)
    # Behavior depends on implementation
    assert response.status_code in [201, 422]


def test_null_required_field(client):
    """Test null value for required field."""
    payload = {"name": None}
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_extra_fields_ignored(client):
    """Test that extra fields are ignored."""
    payload = {
        "name": "Item",
        "extra_field": "ignored"
    }
    response = client.post("/items", json=payload)
    # FastAPI typically ignores extra fields
    assert response.status_code == 201


def test_special_characters_in_string(client):
    """Test special characters in string fields."""
    special_chars = "!@#$%^&*()[]{}|\\<>?,./;:'\""
    payload = {"name": special_chars}
    response = client.post("/items", json=payload)
    assert response.status_code == 201
    assert response.json()["name"] == special_chars


def test_unicode_characters(client):
    """Test unicode/emoji handling."""
    payload = {"name": "Product 🚀 中文"}
    response = client.post("/items", json=payload)
    assert response.status_code == 201
    assert "🚀" in response.json()["name"]


def test_very_large_number(client):
    """Test handling of very large numbers."""
    payload = {"quantity": 9999999999999}
    response = client.post("/items", json=payload)
    # Should either accept or validate based on max value
    assert response.status_code in [201, 422]


def test_decimal_precision(client):
    """Test decimal precision handling."""
    payload = {"price": 19.9999999}
    response = client.post("/items", json=payload)
    assert response.status_code == 201
    # Check if precision is preserved
    data = response.json()
    assert isinstance(data["price"], (int, float))
```

## Concurrency & Race Conditions

```python
import asyncio
from concurrent.futures import ThreadPoolExecutor

def test_concurrent_creation_prevents_duplicates(client):
    """Test that concurrent requests don't create duplicates."""
    payload = {"email": "unique@example.com"}

    def create_user():
        return client.post("/users", json=payload)

    with ThreadPoolExecutor(max_workers=5) as executor:
        responses = list(executor.map(lambda _: create_user(), range(5)))

    # Only one should succeed with 201, others should fail
    success_count = sum(1 for r in responses if r.status_code == 201)
    assert success_count == 1
```

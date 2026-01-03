"""
Example: Request validation and error handling testing

This example demonstrates TDD for validation and error cases:
- Required field validation
- Data type validation
- Format validation (email, URL, etc.)
- Range/length validation
- Custom business logic validation
"""

import pytest


# EXAMPLE 1: Required field validation
def test_missing_required_field_returns_422(client):
    """Test: POST without required field returns 422."""
    payload = {"description": "Missing name"}  # name is required
    response = client.post("/items", json=payload)

    assert response.status_code == 422
    assert "detail" in response.json()


def test_validation_error_identifies_field(client):
    """Test: Validation error clearly identifies the problem."""
    payload = {"price": "invalid"}  # Should be number
    response = client.post("/items", json=payload)

    assert response.status_code == 422
    error_text = str(response.json()["detail"])
    assert "price" in error_text.lower()


def test_multiple_missing_fields_error(client):
    """Test: Error when multiple required fields missing."""
    payload = {}  # All fields missing
    response = client.post("/items", json=payload)

    assert response.status_code == 422
    errors = response.json()["detail"]
    # Should have multiple error items
    assert len(errors) >= 2


# EXAMPLE 2: Data type validation
def test_string_field_rejects_number(client):
    """Test: String field rejects numeric value."""
    payload = {"name": 12345}  # Should be string
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_integer_field_rejects_string(client):
    """Test: Integer field rejects string value."""
    payload = {"quantity": "five"}  # Should be integer
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_float_field_accepts_integer(client):
    """Test: Float field accepts integer (auto-converts)."""
    payload = {"price": 10}  # Can be integer or float
    response = client.post("/items", json=payload)
    assert response.status_code == 201


def test_boolean_field_rejects_string(client):
    """Test: Boolean field rejects string."""
    payload = {"is_active": "yes"}  # Should be true/false
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_list_field_rejects_string(client):
    """Test: List field rejects non-list."""
    payload = {"tags": "single-tag"}  # Should be list
    response = client.post("/items", json=payload)
    assert response.status_code == 422


# EXAMPLE 3: String validation
def test_string_too_short(client):
    """Test: String shorter than min_length rejected."""
    payload = {"name": "a"}  # Assume min_length=2
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_string_too_long(client):
    """Test: String longer than max_length rejected."""
    payload = {"name": "x" * 1000}  # Assume max_length=100
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_valid_string_length(client):
    """Test: String within valid range accepted."""
    payload = {"name": "Valid Name"}
    response = client.post("/items", json=payload)
    assert response.status_code == 201


def test_empty_string_rejected(client):
    """Test: Empty string rejected if min_length > 0."""
    payload = {"name": ""}
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_whitespace_only_string(client):
    """Test: Whitespace-only strings handled."""
    payload = {"name": "   "}
    response = client.post("/items", json=payload)
    # Behavior depends on implementation
    # Could be accepted, trimmed, or rejected
    assert response.status_code in [201, 422]


# EXAMPLE 4: Number validation
def test_negative_price_rejected(client):
    """Test: Negative price rejected."""
    payload = {"price": -10.00}  # Should be > 0
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_price_too_high_rejected(client):
    """Test: Price exceeding max rejected."""
    payload = {"price": 1000000.00}  # Assume max_price=10000
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_valid_price_range(client):
    """Test: Valid price accepted."""
    payload = {"price": 99.99}
    response = client.post("/items", json=payload)
    assert response.status_code == 201


def test_zero_value_handling(client):
    """Test: Zero handling in number validation."""
    payload = {"quantity": 0}
    response = client.post("/items", json=payload)
    # Usually rejected (needs at least 1)
    assert response.status_code == 422


# EXAMPLE 5: Format validation
def test_email_format_validation(client):
    """Test: Invalid email formats rejected."""
    invalid_emails = [
        "notanemail",
        "user@",
        "@example.com",
        "user..name@example.com",
    ]

    for email in invalid_emails:
        payload = {"email": email}
        response = client.post("/users", json=payload)
        assert response.status_code == 422, f"Should reject {email}"


def test_valid_email_accepted(client):
    """Test: Valid email format accepted."""
    payload = {"email": "user@example.com"}
    response = client.post("/users", json=payload)
    assert response.status_code == 201


def test_url_format_validation(client):
    """Test: Invalid URL formats rejected."""
    invalid_urls = [
        "notaurl",
        "http://",
        "example.com",  # Missing protocol
    ]

    for url in invalid_urls:
        payload = {"website": url}
        response = client.post("/profiles", json=payload)
        assert response.status_code == 422


def test_valid_url_accepted(client):
    """Test: Valid URL format accepted."""
    payload = {"website": "https://example.com"}
    response = client.post("/profiles", json=payload)
    assert response.status_code == 201


def test_uuid_format_validation(client):
    """Test: Invalid UUID rejected."""
    payload = {"id": "not-a-uuid"}
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_valid_uuid_accepted(client):
    """Test: Valid UUID accepted."""
    payload = {"id": "550e8400-e29b-41d4-a716-446655440000"}
    response = client.post("/items", json=payload)
    assert response.status_code == 201


# EXAMPLE 6: Date/Time validation
def test_invalid_datetime_format(client):
    """Test: Invalid datetime format rejected."""
    payload = {"created_at": "not-a-date"}
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_valid_iso_datetime_accepted(client):
    """Test: Valid ISO format datetime accepted."""
    payload = {"created_at": "2024-01-15T10:30:00"}
    response = client.post("/items", json=payload)
    assert response.status_code == 201


# EXAMPLE 7: Enum validation
def test_invalid_enum_value(client):
    """Test: Invalid enum value rejected."""
    payload = {"status": "invalid_status"}
    response = client.post("/orders", json=payload)
    assert response.status_code == 422


def test_valid_enum_values(client):
    """Test: Valid enum values accepted."""
    valid_statuses = ["pending", "processing", "completed"]

    for status in valid_statuses:
        payload = {"status": status}
        response = client.post("/orders", json=payload)
        assert response.status_code == 201


def test_enum_case_sensitive(client):
    """Test: Enum is case sensitive."""
    # If valid value is "pending"
    payload = {"status": "Pending"}  # Wrong case
    response = client.post("/orders", json=payload)
    # Usually rejected
    assert response.status_code == 422


# EXAMPLE 8: Business logic validation
def test_start_date_before_end_date(client):
    """Test: Custom validation - start date must be before end date."""
    payload = {
        "start_date": "2024-12-31",
        "end_date": "2024-01-01"  # Before start
    }
    response = client.post("/events", json=payload)
    assert response.status_code == 422


def test_end_date_after_start_date_accepted(client):
    """Test: Valid date range accepted."""
    payload = {
        "start_date": "2024-01-01",
        "end_date": "2024-12-31"
    }
    response = client.post("/events", json=payload)
    assert response.status_code == 201


def test_password_strength_validation(client):
    """Test: Password must meet strength requirements."""
    weak_passwords = [
        "short",  # Too short
        "noupppercase",  # No uppercase
        "NOLOWERCASE",  # No lowercase
        "NoSpecial1",  # No special char (if required)
    ]

    for password in weak_passwords:
        payload = {"password": password}
        response = client.post("/auth/register", json=payload)
        assert response.status_code == 422


def test_strong_password_accepted(client):
    """Test: Strong password accepted."""
    payload = {"password": "StrongP@ssw0rd"}
    response = client.post("/auth/register", json=payload)
    # Should pass validation
    assert response.status_code in [201, 422]  # Depends on other fields


# EXAMPLE 9: Duplicate/unique validation
def test_duplicate_email_rejected(client):
    """Test: Duplicate email rejected."""
    payload = {"email": "unique@example.com"}

    # Create first user
    response1 = client.post("/users", json=payload)
    assert response1.status_code == 201

    # Try duplicate
    response2 = client.post("/users", json=payload)
    assert response2.status_code == 400  # Conflict/duplicate


def test_duplicate_username_rejected(client):
    """Test: Duplicate username rejected."""
    payload = {"username": "unique_user"}

    response1 = client.post("/users", json=payload)
    assert response1.status_code == 201

    response2 = client.post("/users", json=payload)
    assert response2.status_code == 400


# EXAMPLE 10: Error response format
def test_validation_error_response_structure(client):
    """Test: Validation error has proper structure."""
    response = client.post("/items", json={"price": "invalid"})

    assert response.status_code == 422
    data = response.json()

    assert "detail" in data
    errors = data["detail"]
    assert isinstance(errors, list)

    error = errors[0]
    assert "loc" in error  # Field location
    assert "msg" in error  # Error message
    assert "type" in error  # Error type


def test_error_message_is_user_friendly(client):
    """Test: Error messages are clear and helpful."""
    response = client.post("/items", json={})

    assert response.status_code == 422
    error_text = str(response.json()["detail"])

    # Should mention what went wrong, not just internal codes
    assert "required" in error_text.lower() or "field" in error_text.lower()


# EXAMPLE 11: Edge cases
def test_special_characters_in_string(client):
    """Test: Special characters accepted in strings."""
    special_chars = "!@#$%^&*()_+-=[]{}|;:',.<>?/~`"
    payload = {"name": f"Item {special_chars}"}
    response = client.post("/items", json=payload)
    assert response.status_code == 201


def test_unicode_characters(client):
    """Test: Unicode/emoji handling."""
    payload = {"name": "Product 🚀 中文 العربية"}
    response = client.post("/items", json=payload)
    assert response.status_code == 201


def test_very_large_number(client):
    """Test: Very large numbers handled correctly."""
    payload = {"quantity": 9999999999999}
    response = client.post("/items", json=payload)
    # Should either accept or reject based on max_value
    assert response.status_code in [201, 422]


def test_null_value_handling(client):
    """Test: Null values in required fields rejected."""
    payload = {"name": None}
    response = client.post("/items", json=payload)
    assert response.status_code == 422


def test_extra_fields_ignored(client):
    """Test: Extra unexpected fields are ignored."""
    payload = {
        "name": "Item",
        "extra_field_1": "ignored",
        "extra_field_2": "also_ignored"
    }
    response = client.post("/items", json=payload)
    # FastAPI typically ignores extra fields
    assert response.status_code == 201

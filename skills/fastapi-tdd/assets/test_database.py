"""
Example: Database operation testing

This example demonstrates TDD for endpoints that interact with databases:
- Testing CRUD operations persist to database
- Testing database relationships
- Testing transactions and rollbacks
"""

import pytest


# EXAMPLE 1: CREATE - Verify data persists to database
def test_create_persists_to_database(client, db):
    """Test: POST creates record in database."""
    payload = {"email": "test@example.com", "name": "Test User"}

    response = client.post("/users", json=payload)
    assert response.status_code == 201

    # Verify record exists in database
    from app.models import User
    user = db.query(User).filter(User.email == "test@example.com").first()
    assert user is not None
    assert user.name == "Test User"


def test_create_with_relationships(client, db):
    """Test: Creating record with foreign key relationships."""
    # First create parent
    category_response = client.post("/categories", json={"name": "Electronics"})
    category_id = category_response.json()["id"]

    # Then create child with foreign key
    product_response = client.post(
        "/products",
        json={"name": "Laptop", "category_id": category_id}
    )

    assert product_response.status_code == 201

    # Verify relationship in database
    from app.models import Product, Category
    product = db.query(Product).filter(Product.name == "Laptop").first()
    assert product.category_id == category_id

    category = db.query(Category).filter(Category.id == category_id).first()
    assert category.name == "Electronics"


def test_create_with_invalid_foreign_key(client):
    """Test: POST fails with non-existent foreign key."""
    payload = {"name": "Orphan Product", "category_id": 99999}

    response = client.post("/products", json=payload)
    # Should fail with validation error or database constraint
    assert response.status_code in [422, 400, 422]


def test_duplicate_prevention(client, db):
    """Test: Duplicate records are prevented."""
    from app.models import User

    payload = {"email": "unique@example.com", "name": "User"}

    # First creation succeeds
    response1 = client.post("/users", json=payload)
    assert response1.status_code == 201

    # Duplicate creation fails
    response2 = client.post("/users", json=payload)
    assert response2.status_code == 400  # Conflict

    # Verify only one record exists
    count = db.query(User).filter(User.email == "unique@example.com").count()
    assert count == 1


# EXAMPLE 2: READ - Verify data is retrieved correctly from database
def test_read_returns_correct_database_data(client, db):
    """Test: GET returns data that matches database."""
    from app.models import User

    # Add user directly to database
    user = User(email="db@example.com", name="Database User")
    db.add(user)
    db.commit()
    db.refresh(user)

    # Retrieve via API
    response = client.get(f"/users/{user.id}")
    assert response.status_code == 200

    data = response.json()
    assert data["email"] == "db@example.com"
    assert data["name"] == "Database User"


def test_read_with_relationships(client, db):
    """Test: GET includes related data from database."""
    from app.models import Product, Category

    # Create category and product in database
    category = Category(name="Books")
    db.add(category)
    db.commit()
    db.refresh(category)

    product = Product(name="Python Guide", category_id=category.id)
    db.add(product)
    db.commit()
    db.refresh(product)

    # Retrieve via API
    response = client.get(f"/products/{product.id}")
    assert response.status_code == 200

    data = response.json()
    assert data["name"] == "Python Guide"
    assert data["category"]["id"] == category.id
    assert data["category"]["name"] == "Books"


def test_read_filters_correctly(client, db):
    """Test: GET filters return correct subset from database."""
    from app.models import Product

    # Add products with different prices
    db.add(Product(name="Cheap Item", price=5.00))
    db.add(Product(name="Expensive Item", price=100.00))
    db.commit()

    # Filter by price
    response = client.get("/products?min_price=50")
    assert response.status_code == 200

    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "Expensive Item"


# EXAMPLE 3: UPDATE - Verify changes persist to database
def test_update_modifies_database(client, db):
    """Test: PUT updates data in database."""
    from app.models import User

    # Create user
    user = User(email="original@example.com", name="Original Name")
    db.add(user)
    db.commit()
    db.refresh(user)
    user_id = user.id

    # Update via API
    update_payload = {"name": "Updated Name", "email": "updated@example.com"}
    response = client.put(f"/users/{user_id}", json=update_payload)
    assert response.status_code == 200

    # Verify change in database
    updated_user = db.query(User).filter(User.id == user_id).first()
    assert updated_user.name == "Updated Name"
    assert updated_user.email == "updated@example.com"


def test_update_preserves_other_fields(client, db):
    """Test: PATCH preserves fields not being updated."""
    from app.models import User

    # Create user with multiple fields
    user = User(
        email="user@example.com",
        name="Original Name",
        is_active=True
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Update only name
    response = client.patch(f"/users/{user.id}", json={"name": "New Name"})
    assert response.status_code == 200

    # Verify other fields unchanged
    updated_user = db.query(User).filter(User.id == user.id).first()
    assert updated_user.name == "New Name"
    assert updated_user.email == "user@example.com"  # Unchanged
    assert updated_user.is_active is True  # Unchanged


def test_update_invalid_data_rollback(client, db):
    """Test: Failed update doesn't modify database."""
    from app.models import User

    user = User(email="test@example.com", name="Original")
    db.add(user)
    db.commit()
    db.refresh(user)

    # Try to update with invalid data
    response = client.put(f"/users/{user.id}", json={"email": "invalid"})
    assert response.status_code == 422

    # Verify database unchanged
    unchanged_user = db.query(User).filter(User.id == user.id).first()
    assert unchanged_user.email == "test@example.com"


# EXAMPLE 4: DELETE - Verify records are removed
def test_delete_removes_from_database(client, db):
    """Test: DELETE removes record from database."""
    from app.models import User

    # Create user
    user = User(email="delete@example.com", name="To Delete")
    db.add(user)
    db.commit()
    user_id = user.id

    # Delete via API
    response = client.delete(f"/users/{user_id}")
    assert response.status_code == 204

    # Verify deleted from database
    deleted_user = db.query(User).filter(User.id == user_id).first()
    assert deleted_user is None


def test_delete_cascade(client, db):
    """Test: DELETE with CASCADE removes related records."""
    from app.models import Category, Product

    # Create category with products
    category = Category(name="Category to Delete")
    db.add(category)
    db.commit()
    db.refresh(category)

    db.add(Product(name="Product 1", category_id=category.id))
    db.add(Product(name="Product 2", category_id=category.id))
    db.commit()

    # Delete category via API
    response = client.delete(f"/categories/{category.id}")
    assert response.status_code == 204

    # Verify category and products deleted (if cascade is enabled)
    category_count = db.query(Category).filter(
        Category.id == category.id
    ).count()
    assert category_count == 0

    # Products should also be deleted
    product_count = db.query(Product).filter(
        Product.category_id == category.id
    ).count()
    assert product_count == 0


# EXAMPLE 5: Data isolation and integrity
def test_updates_dont_affect_other_records(client, db):
    """Test: Updating one record doesn't affect others."""
    from app.models import User

    # Create two users
    user1 = User(email="user1@example.com", name="User 1")
    user2 = User(email="user2@example.com", name="User 2")
    db.add(user1)
    db.add(user2)
    db.commit()
    db.refresh(user1)
    db.refresh(user2)

    # Update user1
    response = client.put(f"/users/{user1.id}", json={"name": "Updated User 1"})
    assert response.status_code == 200

    # Verify user2 unchanged
    unchanged_user2 = db.query(User).filter(User.id == user2.id).first()
    assert unchanged_user2.name == "User 2"


def test_concurrent_creation_unique_ids(client, db):
    """Test: Concurrent creations get unique IDs."""
    from concurrent.futures import ThreadPoolExecutor
    from app.models import User

    def create_user(index):
        payload = {"email": f"user{index}@example.com", "name": f"User {index}"}
        return client.post("/users", json=payload)

    with ThreadPoolExecutor(max_workers=5) as executor:
        responses = list(executor.map(create_user, range(5)))

    # All should succeed
    assert all(r.status_code == 201 for r in responses)

    # All IDs should be unique
    ids = [r.json()["id"] for r in responses]
    assert len(ids) == len(set(ids))  # All unique


# EXAMPLE 6: Using fixtures for database setup
@pytest.fixture
def sample_user_in_db(db):
    """Fixture: Create a test user in database."""
    from app.models import User
    user = User(email="fixture@example.com", name="Fixture User")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_using_db_fixture(client, sample_user_in_db):
    """Test: Use fixture to set up test data."""
    response = client.get(f"/users/{sample_user_in_db.id}")

    assert response.status_code == 200
    assert response.json()["name"] == "Fixture User"

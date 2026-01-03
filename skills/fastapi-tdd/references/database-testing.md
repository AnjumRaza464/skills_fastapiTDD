# Database Testing

Testing endpoints that interact with databases: create, read, update, delete operations.

## Database Setup for Tests

Use an in-memory SQLite database or separate test database to avoid affecting production data.

```python
# conftest.py
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

@pytest.fixture
def test_db():
    """Create test database with fresh schema."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(bind=engine)
    db = TestingSessionLocal()

    yield db

    db.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(test_db):
    """Override database dependency."""
    def override_get_db():
        try:
            yield test_db
        finally:
            test_db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()
```

## CREATE (POST) Testing

```python
def test_create_user_in_database(client, test_db):
    """Test that POST creates record in database."""
    payload = {"email": "test@example.com", "name": "Test User"}
    response = client.post("/users", json=payload)

    assert response.status_code == 201

    # Verify in database
    from app.models import User
    user = test_db.query(User).filter(User.email == "test@example.com").first()
    assert user is not None
    assert user.name == "Test User"


def test_create_with_relationships(client, test_db):
    """Test creating record with relationships."""
    # Create parent first
    parent_payload = {"name": "Parent Category"}
    parent_response = client.post("/categories", json=parent_payload)
    category_id = parent_response.json()["id"]

    # Create child with foreign key
    payload = {"name": "Product", "category_id": category_id}
    response = client.post("/products", json=payload)

    assert response.status_code == 201

    # Verify relationship in database
    from app.models import Product
    product = test_db.query(Product).filter(Product.name == "Product").first()
    assert product.category_id == category_id


def test_create_duplicate_prevention(client, test_db):
    """Test that duplicate entries are prevented."""
    payload = {"email": "unique@example.com", "name": "User"}

    # Create first user
    response1 = client.post("/users", json=payload)
    assert response1.status_code == 201

    # Try to create duplicate
    response2 = client.post("/users", json=payload)
    assert response2.status_code == 400  # Conflict
```

## READ (GET) Testing

```python
def test_read_returns_database_data(client, test_db, sample_user):
    """Test that GET returns actual database data."""
    response = client.get(f"/users/{sample_user.id}")

    assert response.status_code == 200
    data = response.json()
    assert data["email"] == sample_user.email
    assert data["name"] == sample_user.name


def test_read_with_filters(client, test_db):
    """Test reading with WHERE clause filters."""
    # Add test data
    from app.models import Product
    test_db.add(Product(name="Product A", price=10.00))
    test_db.add(Product(name="Product B", price=20.00))
    test_db.commit()

    # Filter by price
    response = client.get("/products?min_price=15")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "Product B"


def test_read_with_relationships(client, test_db):
    """Test reading data with relationships loaded."""
    response = client.get("/products/1")
    data = response.json()

    # Check related object is included
    assert "category" in data
    assert data["category"]["id"] > 0


def test_read_list_pagination(client, test_db):
    """Test list endpoint with pagination."""
    response = client.get("/users?skip=0&limit=10")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) <= 10
```

## UPDATE (PUT/PATCH) Testing

```python
def test_update_modifies_database(client, test_db, sample_user):
    """Test that PUT updates the database record."""
    update_payload = {"name": "Updated Name", "email": "newemail@example.com"}
    response = client.put(f"/users/{sample_user.id}", json=update_payload)

    assert response.status_code == 200

    # Verify in database
    from app.models import User
    updated_user = test_db.query(User).filter(User.id == sample_user.id).first()
    assert updated_user.name == "Updated Name"
    assert updated_user.email == "newemail@example.com"


def test_partial_update(client, test_db, sample_user):
    """Test PATCH for partial updates."""
    update_payload = {"name": "Only Name Changed"}
    response = client.patch(f"/users/{sample_user.id}", json=update_payload)

    assert response.status_code == 200

    # Verify only name changed, email stayed same
    from app.models import User
    updated_user = test_db.query(User).filter(User.id == sample_user.id).first()
    assert updated_user.name == "Only Name Changed"
    assert updated_user.email == sample_user.email  # Unchanged


def test_update_with_validation(client, test_db, sample_user):
    """Test that validation prevents invalid updates."""
    invalid_payload = {"email": "invalid-email"}
    response = client.put(f"/users/{sample_user.id}", json=invalid_payload)

    assert response.status_code == 422  # Validation error

    # Verify database unchanged
    from app.models import User
    unchanged_user = test_db.query(User).filter(User.id == sample_user.id).first()
    assert unchanged_user.email == sample_user.email
```

## DELETE Testing

```python
def test_delete_removes_from_database(client, test_db, sample_user):
    """Test that DELETE removes record from database."""
    user_id = sample_user.id

    response = client.delete(f"/users/{user_id}")
    assert response.status_code == 204

    # Verify deleted from database
    from app.models import User
    deleted_user = test_db.query(User).filter(User.id == user_id).first()
    assert deleted_user is None


def test_delete_cascade(client, test_db):
    """Test that CASCADE delete works properly."""
    # Create parent and children
    from app.models import Category, Product
    category = Category(name="Test Category")
    test_db.add(category)
    test_db.commit()

    test_db.add(Product(name="Product", category_id=category.id))
    test_db.commit()

    # Delete category
    response = client.delete(f"/categories/{category.id}")
    assert response.status_code == 204

    # Verify children deleted too (if cascade is set)
    products = test_db.query(Product).filter(Product.category_id == category.id).all()
    assert len(products) == 0


def test_delete_prevents_orphans(client, test_db):
    """Test delete validation when children exist."""
    # If cascade delete isn't desired
    from app.models import Category, Product
    category = Category(name="Category")
    test_db.add(category)
    test_db.commit()

    test_db.add(Product(name="Product", category_id=category.id))
    test_db.commit()

    # Try to delete parent with children
    response = client.delete(f"/categories/{category.id}")
    assert response.status_code == 400  # Cannot delete

    # Verify still in database
    cat = test_db.query(Category).filter(Category.id == category.id).first()
    assert cat is not None
```

## Transaction Testing

```python
def test_transaction_rollback_on_error(client, test_db):
    """Test that failed operations rollback changes."""
    from app.models import User

    # Add initial user
    user = User(email="test@example.com", name="Test")
    test_db.add(user)
    test_db.commit()
    initial_count = test_db.query(User).count()

    # Try operation that should fail and rollback
    response = client.post("/users", json={"email": "test@example.com"})  # Duplicate
    assert response.status_code == 400

    # Verify count unchanged
    final_count = test_db.query(User).count()
    assert final_count == initial_count
```

## Performance Testing

```python
def test_bulk_create_performance(client, test_db):
    """Test creating many records efficiently."""
    users = [{"email": f"user{i}@example.com", "name": f"User {i}"} for i in range(100)]

    response = client.post("/users/bulk", json=users)
    assert response.status_code == 201

    # Verify all created
    from app.models import User
    count = test_db.query(User).count()
    assert count == 100


def test_query_includes_only_necessary_fields(client):
    """Test that queries are optimized (no N+1)."""
    # This requires some kind of query logging or profiling
    response = client.get("/products")
    assert response.status_code == 200
```

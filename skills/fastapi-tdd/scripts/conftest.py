"""
pytest configuration and fixtures for FastAPI testing.

Copy this to your project root as conftest.py and customize the app import
and database setup as needed for your specific application.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

# TODO: Import your FastAPI app
# from app.main import app
# from app.database import Base, get_db

# Example imports (customize for your project)
# from myapp.main import app
# from myapp.models import Base
# from myapp.database import get_db


@pytest.fixture
def db():
    """
    Database fixture using in-memory SQLite for tests.

    Customize this based on your database setup:
    - Use create_engine("sqlite:///:memory:") for in-memory testing
    - Use create_engine("postgresql://...") for PostgreSQL
    - Add your Base.metadata.create_all(engine) call
    """
    # TODO: Configure for your database
    # engine = create_engine("sqlite:///:memory:")
    # TestingSessionLocal = sessionmaker(bind=engine)
    # Base.metadata.create_all(bind=engine)
    # db = TestingSessionLocal()

    # yield db
    # db.close()
    # Base.metadata.drop_all(bind=engine)
    pass


@pytest.fixture
def client(db):
    """
    FastAPI TestClient fixture with dependency override for database.

    This ensures tests use a test database instead of the production one.
    """
    # TODO: Uncomment and customize this for your app
    # def override_get_db():
    #     try:
    #         yield db
    #     finally:
    #         db.close()

    # app.dependency_overrides[get_db] = override_get_db
    # client = TestClient(app)

    # yield client

    # app.dependency_overrides.clear()
    pass


@pytest.fixture
def auth_headers():
    """
    Fixture providing valid authentication headers for protected endpoints.

    Customize this based on your authentication method:
    - JWT tokens: return {"Authorization": f"Bearer {token}"}
    - API Keys: return {"X-API-Key": api_key}
    - OAuth: return {"Authorization": "Bearer access_token"}
    """
    # TODO: Generate a valid token for your auth system
    # token = create_test_token(user_id=1)
    # return {"Authorization": f"Bearer {token}"}
    return {}


@pytest.fixture
def authenticated_client(client, auth_headers):
    """
    TestClient with authentication headers already set.
    Use this for testing protected endpoints.
    """
    client.headers.update(auth_headers)
    return client


@pytest.fixture
def sample_user(db):
    """
    Fixture providing a test user in the database.
    Customize based on your User model.
    """
    # TODO: Create a sample user for testing
    # from app.models import User
    # user = User(
    #     email="test@example.com",
    #     username="testuser",
    #     hashed_password="hashed_password"
    # )
    # db.add(user)
    # db.commit()
    # db.refresh(user)
    # return user
    pass


@pytest.fixture
def sample_data(db):
    """
    Fixture providing multiple test records in the database.
    Customize this to set up data needed across multiple tests.
    """
    # TODO: Create multiple test records
    # Example:
    # records = [
    #     create_test_record(name="Record 1"),
    #     create_test_record(name="Record 2"),
    #     create_test_record(name="Record 3"),
    # ]
    # for record in records:
    #     db.add(record)
    # db.commit()
    # return records
    pass

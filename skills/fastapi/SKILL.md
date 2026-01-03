---
name: fastapi
description: |
  Production-level FastAPI project builder with comprehensive support for REST APIs, microservices, and full-stack applications. Use when: (1) Creating new FastAPI projects from scratch, (2) Building REST APIs with CRUD operations, (3) Implementing microservices architecture, (4) Setting up JWT authentication, (5) Configuring databases (PostgreSQL, MongoDB, MySQL), (6) Creating Docker/Kubernetes deployments, (7) Implementing production patterns like dependency injection, middleware, error handling, (8) Adding background tasks with Celery, (9) Setting up testing infrastructure, or (10) Any FastAPI-related development task.
---

# FastAPI Production Skill

Build production-ready FastAPI applications with best practices.

## Quick Start

### New Project
Run the scaffolding script:
```bash
python scripts/scaffold_project.py <project-name> --db postgres --auth jwt
```

Options:
- `--db`: postgres | mongodb | mysql | sqlite (default: postgres)
- `--auth`: jwt | apikey | oauth2 | none (default: jwt)
- `--type`: api | microservice | fullstack (default: api)

### Existing Project
Apply patterns from references based on need.

## Project Structure (Production)

```
project/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app entry
│   ├── config.py            # Settings with pydantic-settings
│   ├── api/
│   │   ├── __init__.py
│   │   ├── deps.py          # Dependencies (DB, auth, etc.)
│   │   └── v1/
│   │       ├── __init__.py
│   │       ├── router.py    # API router aggregator
│   │       └── endpoints/   # Route handlers
│   ├── core/
│   │   ├── __init__.py
│   │   ├── security.py      # JWT, hashing
│   │   └── exceptions.py    # Custom exceptions
│   ├── models/              # SQLAlchemy/ODM models
│   ├── schemas/             # Pydantic schemas
│   ├── crud/                # Database operations
│   ├── services/            # Business logic
│   └── utils/               # Helpers
├── tests/
│   ├── conftest.py
│   ├── unit/
│   └── integration/
├── alembic/                 # DB migrations
├── docker/
│   ├── Dockerfile
│   └── docker-compose.yml
├── k8s/                     # Kubernetes manifests
├── .env.example
├── pyproject.toml
└── README.md
```

## Core Patterns

### 1. Configuration (config.py)
```python
from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    # App
    APP_NAME: str = "FastAPI App"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str

    # Auth
    SECRET_KEY: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Redis (optional)
    REDIS_URL: str | None = None

    class Config:
        env_file = ".env"
        case_sensitive = True

@lru_cache
def get_settings() -> Settings:
    return Settings()

settings = get_settings()
```

### 2. Main App (main.py)
```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.api.v1.router import api_router
from app.core.exceptions import setup_exception_handlers

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    yield
    # Shutdown

app = FastAPI(
    title=settings.APP_NAME,
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    lifespan=lifespan,
)

# Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Exception handlers
setup_exception_handlers(app)

# Routes
app.include_router(api_router, prefix=settings.API_V1_PREFIX)

@app.get("/health")
async def health():
    return {"status": "healthy"}
```

### 3. Dependencies (api/deps.py)
```python
from typing import Annotated, Generator
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.config import settings
from app.db.session import SessionLocal
from app.models.user import User
from app.schemas.token import TokenPayload

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/login")

def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

async def get_current_user(
    db: Annotated[Session, Depends(get_db)],
    token: Annotated[str, Depends(oauth2_scheme)],
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception
    return user

# Type aliases for cleaner signatures
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[Session, Depends(get_db)]
```

### 4. Exception Handling
```python
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

class AppException(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail

class NotFoundError(AppException):
    def __init__(self, resource: str):
        super().__init__(status.HTTP_404_NOT_FOUND, f"{resource} not found")

class UnauthorizedError(AppException):
    def __init__(self, detail: str = "Unauthorized"):
        super().__init__(status.HTTP_401_UNAUTHORIZED, detail)

def setup_exception_handlers(app: FastAPI):
    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
        )
```

### 5. CRUD Pattern
```python
from typing import Generic, TypeVar, Type
from pydantic import BaseModel
from sqlalchemy.orm import Session

ModelType = TypeVar("ModelType")
CreateSchemaType = TypeVar("CreateSchemaType", bound=BaseModel)
UpdateSchemaType = TypeVar("UpdateSchemaType", bound=BaseModel)

class CRUDBase(Generic[ModelType, CreateSchemaType, UpdateSchemaType]):
    def __init__(self, model: Type[ModelType]):
        self.model = model

    def get(self, db: Session, id: int) -> ModelType | None:
        return db.query(self.model).filter(self.model.id == id).first()

    def get_multi(self, db: Session, skip: int = 0, limit: int = 100) -> list[ModelType]:
        return db.query(self.model).offset(skip).limit(limit).all()

    def create(self, db: Session, obj_in: CreateSchemaType) -> ModelType:
        obj = self.model(**obj_in.model_dump())
        db.add(obj)
        db.commit()
        db.refresh(obj)
        return obj

    def update(self, db: Session, db_obj: ModelType, obj_in: UpdateSchemaType) -> ModelType:
        update_data = obj_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_obj, field, value)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def delete(self, db: Session, id: int) -> ModelType | None:
        obj = db.query(self.model).get(id)
        if obj:
            db.delete(obj)
            db.commit()
        return obj
```

## Reference Guides

- **Database Setup**: See [references/database-patterns.md](references/database-patterns.md) for PostgreSQL, MongoDB, MySQL configurations
- **Authentication**: See [references/auth-patterns.md](references/auth-patterns.md) for JWT, OAuth2, API key implementations
- **Deployment**: See [references/deployment.md](references/deployment.md) for Docker, Kubernetes, CI/CD
- **Testing**: See [references/testing.md](references/testing.md) for pytest patterns
- **Advanced Patterns**: See [references/advanced-patterns.md](references/advanced-patterns.md) for caching, background tasks, WebSockets

## Essential Dependencies

```toml
# pyproject.toml
[project]
dependencies = [
    "fastapi>=0.109.0",
    "uvicorn[standard]>=0.27.0",
    "pydantic>=2.5.0",
    "pydantic-settings>=2.1.0",
    "python-jose[cryptography]>=3.3.0",
    "passlib[bcrypt]>=1.7.4",
    "python-multipart>=0.0.6",
    # Database (choose one)
    "sqlalchemy>=2.0.0",
    "asyncpg>=0.29.0",        # PostgreSQL async
    "psycopg2-binary>=2.9.9", # PostgreSQL sync
    # "motor>=3.3.0",         # MongoDB
    # Testing
    "pytest>=7.4.0",
    "pytest-asyncio>=0.23.0",
    "httpx>=0.26.0",
]
```

## Quick Commands

```bash
# Development
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Database migrations
alembic init alembic
alembic revision --autogenerate -m "message"
alembic upgrade head

# Docker
docker build -t myapp -f docker/Dockerfile .
docker-compose -f docker/docker-compose.yml up -d

# Testing
pytest -v --cov=app tests/
```

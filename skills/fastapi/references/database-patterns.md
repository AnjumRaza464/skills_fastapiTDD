# Database Patterns

## Table of Contents
- [PostgreSQL (Async)](#postgresql-async)
- [MongoDB with Beanie](#mongodb-with-beanie)
- [MySQL (Async)](#mysql-async)
- [Connection Pooling](#connection-pooling)
- [Migrations with Alembic](#migrations-with-alembic)
- [Repository Pattern](#repository-pattern)

## PostgreSQL (Async)

### Setup
```python
# app/db/session.py
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,  # postgresql+asyncpg://user:pass@host:5432/db
    echo=settings.DEBUG,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
)

async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

class Base(DeclarativeBase):
    pass
```

### Model Example
```python
# app/models/item.py
from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    owner: Mapped["User"] = relationship("User", back_populates="items")
```

### Relationships
```python
# One-to-Many
class User(Base):
    items: Mapped[list["Item"]] = relationship("Item", back_populates="owner")

class Item(Base):
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    owner: Mapped["User"] = relationship("User", back_populates="items")

# Many-to-Many
association_table = Table(
    "user_roles",
    Base.metadata,
    Column("user_id", ForeignKey("users.id"), primary_key=True),
    Column("role_id", ForeignKey("roles.id"), primary_key=True),
)

class User(Base):
    roles: Mapped[list["Role"]] = relationship(secondary=association_table)
```

## MongoDB with Beanie

### Setup
```python
# app/db/session.py
from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie

from app.config import settings

async def init_db():
    client = AsyncIOMotorClient(settings.DATABASE_URL)
    await init_beanie(
        database=client.get_default_database(),
        document_models=[User, Item],  # Import all models
    )
```

### Document Model
```python
# app/models/item.py
from datetime import datetime
from beanie import Document, Indexed, Link
from pydantic import Field

class Item(Document):
    title: Indexed(str)
    description: str | None = None
    owner: Link["User"]
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "items"
        indexes = [
            [("title", 1), ("created_at", -1)],
        ]
```

### CRUD Operations
```python
# Create
item = Item(title="New Item", owner=user)
await item.insert()

# Read
item = await Item.get(item_id)
items = await Item.find(Item.owner.id == user_id).to_list()

# Update
await item.set({Item.title: "Updated Title"})

# Delete
await item.delete()

# Aggregation
result = await Item.aggregate([
    {"$match": {"owner": user_id}},
    {"$group": {"_id": "$category", "count": {"$sum": 1}}},
]).to_list()
```

## MySQL (Async)

### Setup
```python
# app/db/session.py
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

engine = create_async_engine(
    "mysql+aiomysql://user:pass@localhost:3306/db",
    echo=False,
    pool_pre_ping=True,
    pool_recycle=3600,  # Reconnect after 1 hour
)

async_session_maker = async_sessionmaker(engine, class_=AsyncSession)
```

## Connection Pooling

### PostgreSQL with pgbouncer
```python
engine = create_async_engine(
    settings.DATABASE_URL,
    pool_size=20,
    max_overflow=10,
    pool_timeout=30,
    pool_recycle=1800,
    pool_pre_ping=True,
)
```

### Redis Connection Pool
```python
import redis.asyncio as redis

redis_pool = redis.ConnectionPool.from_url(
    settings.REDIS_URL,
    max_connections=10,
    decode_responses=True,
)

async def get_redis():
    return redis.Redis(connection_pool=redis_pool)
```

## Migrations with Alembic

### Initial Setup
```bash
alembic init alembic
```

### Configure env.py
```python
# alembic/env.py
from app.config import settings
from app.db.session import Base
from app.models import user, item  # Import all models

target_metadata = Base.metadata

def get_url():
    return settings.DATABASE_URL.replace("+asyncpg", "")  # Use sync driver
```

### Commands
```bash
# Create migration
alembic revision --autogenerate -m "Add items table"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1

# View history
alembic history
```

### Async Migrations
```python
# alembic/env.py
import asyncio
from sqlalchemy.ext.asyncio import async_engine_from_config

async def run_async_migrations():
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

def run_migrations_online():
    asyncio.run(run_async_migrations())
```

## Repository Pattern

### Base Repository
```python
# app/repositories/base.py
from typing import Generic, TypeVar, Type
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import Base

T = TypeVar("T", bound=Base)

class BaseRepository(Generic[T]):
    def __init__(self, model: Type[T], db: AsyncSession):
        self.model = model
        self.db = db

    async def get_by_id(self, id: int) -> T | None:
        return await self.db.get(self.model, id)

    async def get_all(self, skip: int = 0, limit: int = 100) -> list[T]:
        result = await self.db.execute(
            select(self.model).offset(skip).limit(limit)
        )
        return list(result.scalars().all())

    async def create(self, **kwargs) -> T:
        obj = self.model(**kwargs)
        self.db.add(obj)
        await self.db.commit()
        await self.db.refresh(obj)
        return obj

    async def update(self, obj: T, **kwargs) -> T:
        for key, value in kwargs.items():
            setattr(obj, key, value)
        await self.db.commit()
        await self.db.refresh(obj)
        return obj

    async def delete(self, obj: T) -> None:
        await self.db.delete(obj)
        await self.db.commit()
```

### Usage in Endpoints
```python
# app/api/v1/endpoints/items.py
from app.repositories.item import ItemRepository

@router.get("/")
async def list_items(db: DbSession):
    repo = ItemRepository(db)
    return await repo.get_all()
```

# Advanced Patterns

## Table of Contents
- [Background Tasks](#background-tasks)
- [Caching](#caching)
- [WebSockets](#websockets)
- [File Uploads](#file-uploads)
- [Middleware](#middleware)
- [Dependency Injection](#dependency-injection)
- [Event-Driven Architecture](#event-driven-architecture)
- [API Versioning](#api-versioning)

## Background Tasks

### FastAPI Background Tasks
```python
from fastapi import BackgroundTasks

async def send_notification(user_id: int, message: str):
    # Simulated notification
    await asyncio.sleep(1)
    print(f"Sent to {user_id}: {message}")

@router.post("/orders")
async def create_order(
    order: OrderCreate,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
):
    # Create order
    new_order = await order_crud.create(db, obj_in=order)

    # Queue background task
    background_tasks.add_task(
        send_notification,
        current_user.id,
        f"Order {new_order.id} created",
    )

    return new_order
```

### Celery Integration
```python
# app/worker.py
from celery import Celery

celery_app = Celery(
    "worker",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/0",
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    task_track_started=True,
)

# app/tasks/email.py
from app.worker import celery_app

@celery_app.task(bind=True, max_retries=3)
def send_email_task(self, to: str, subject: str, body: str):
    try:
        # Send email logic
        pass
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)

# Usage in endpoint
@router.post("/users")
async def create_user(user: UserCreate):
    new_user = await user_crud.create(db, obj_in=user)
    send_email_task.delay(
        to=new_user.email,
        subject="Welcome!",
        body="Thanks for signing up.",
    )
    return new_user
```

### ARQ (Async Redis Queue)
```python
# app/worker.py
from arq import create_pool
from arq.connections import RedisSettings

async def send_email(ctx, to: str, subject: str, body: str):
    # Async email sending
    pass

class WorkerSettings:
    functions = [send_email]
    redis_settings = RedisSettings(host="localhost", port=6379)

# Usage
async def enqueue_email(to: str, subject: str, body: str):
    redis = await create_pool(RedisSettings())
    await redis.enqueue_job("send_email", to, subject, body)
```

## Caching

### Redis Caching
```python
# app/core/cache.py
import json
from typing import Any
import redis.asyncio as redis

from app.config import settings

redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)

async def get_cache(key: str) -> Any | None:
    data = await redis_client.get(key)
    return json.loads(data) if data else None

async def set_cache(key: str, value: Any, expire: int = 3600):
    await redis_client.setex(key, expire, json.dumps(value))

async def delete_cache(key: str):
    await redis_client.delete(key)

async def delete_pattern(pattern: str):
    keys = await redis_client.keys(pattern)
    if keys:
        await redis_client.delete(*keys)
```

### Caching Decorator
```python
from functools import wraps

def cached(key_prefix: str, expire: int = 3600):
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Build cache key from function name and arguments
            key = f"{key_prefix}:{hash(str(args) + str(kwargs))}"

            # Check cache
            cached_result = await get_cache(key)
            if cached_result is not None:
                return cached_result

            # Call function
            result = await func(*args, **kwargs)

            # Store in cache
            await set_cache(key, result, expire)
            return result
        return wrapper
    return decorator

# Usage
@cached("user", expire=300)
async def get_user_profile(user_id: int) -> dict:
    user = await user_crud.get(db, id=user_id)
    return UserResponse.model_validate(user).model_dump()
```

### Cache Invalidation
```python
@router.patch("/users/{user_id}")
async def update_user(user_id: int, user_in: UserUpdate, db: DbSession):
    user = await user_crud.update(db, id=user_id, obj_in=user_in)

    # Invalidate cache
    await delete_cache(f"user:{user_id}")
    await delete_pattern(f"users:list:*")

    return user
```

## WebSockets

### Basic WebSocket
```python
# app/api/v1/endpoints/ws.py
from fastapi import WebSocket, WebSocketDisconnect
from typing import Dict

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[int, WebSocket] = {}

    async def connect(self, websocket: WebSocket, user_id: int):
        await websocket.accept()
        self.active_connections[user_id] = websocket

    def disconnect(self, user_id: int):
        self.active_connections.pop(user_id, None)

    async def send_personal(self, message: str, user_id: int):
        if ws := self.active_connections.get(user_id):
            await ws.send_text(message)

    async def broadcast(self, message: str):
        for ws in self.active_connections.values():
            await ws.send_text(message)

manager = ConnectionManager()

@router.websocket("/ws/{token}")
async def websocket_endpoint(websocket: WebSocket, token: str, db: DbSession):
    # Validate token
    payload = decode_token(token)
    if not payload:
        await websocket.close(code=4001)
        return

    user_id = int(payload["sub"])
    await manager.connect(websocket, user_id)

    try:
        while True:
            data = await websocket.receive_text()
            # Process message
            await manager.send_personal(f"Echo: {data}", user_id)
    except WebSocketDisconnect:
        manager.disconnect(user_id)
```

### WebSocket with Pub/Sub
```python
# app/core/pubsub.py
import redis.asyncio as redis
import asyncio
import json

class PubSubManager:
    def __init__(self, redis_url: str):
        self.redis = redis.from_url(redis_url)
        self.pubsub = self.redis.pubsub()

    async def publish(self, channel: str, message: dict):
        await self.redis.publish(channel, json.dumps(message))

    async def subscribe(self, channel: str):
        await self.pubsub.subscribe(channel)

    async def listen(self):
        async for message in self.pubsub.listen():
            if message["type"] == "message":
                yield json.loads(message["data"])

pubsub = PubSubManager(settings.REDIS_URL)

# In WebSocket handler
async def websocket_handler(websocket: WebSocket, user_id: int):
    await pubsub.subscribe(f"user:{user_id}")

    async def receive_messages():
        async for message in pubsub.listen():
            await websocket.send_json(message)

    asyncio.create_task(receive_messages())
```

## File Uploads

### Basic Upload
```python
from fastapi import UploadFile, File
import aiofiles

UPLOAD_DIR = Path("uploads")

@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    current_user: CurrentUser = None,
):
    # Validate file
    if file.size > 10 * 1024 * 1024:  # 10MB
        raise HTTPException(400, "File too large")

    allowed_types = {"image/jpeg", "image/png", "application/pdf"}
    if file.content_type not in allowed_types:
        raise HTTPException(400, "Invalid file type")

    # Save file
    filename = f"{uuid4()}_{file.filename}"
    filepath = UPLOAD_DIR / filename

    async with aiofiles.open(filepath, "wb") as f:
        content = await file.read()
        await f.write(content)

    return {"filename": filename, "size": file.size}
```

### S3 Upload
```python
import boto3
from botocore.config import Config

s3_client = boto3.client(
    "s3",
    aws_access_key_id=settings.AWS_ACCESS_KEY,
    aws_secret_access_key=settings.AWS_SECRET_KEY,
    config=Config(signature_version="s3v4"),
)

@router.post("/upload/s3")
async def upload_to_s3(file: UploadFile = File(...)):
    key = f"uploads/{uuid4()}/{file.filename}"

    s3_client.upload_fileobj(
        file.file,
        settings.S3_BUCKET,
        key,
        ExtraArgs={"ContentType": file.content_type},
    )

    url = s3_client.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.S3_BUCKET, "Key": key},
        ExpiresIn=3600,
    )

    return {"url": url, "key": key}
```

## Middleware

### Custom Middleware
```python
# app/middleware/timing.py
import time
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

class TimingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.time()
        response = await call_next(request)
        duration = time.time() - start

        response.headers["X-Process-Time"] = str(duration)
        return response

# app/main.py
app.add_middleware(TimingMiddleware)
```

### Request ID Middleware
```python
from uuid import uuid4
from contextvars import ContextVar

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")

class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid4()))
        request_id_ctx.set(request_id)

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

def get_request_id() -> str:
    return request_id_ctx.get()
```

### Error Handling Middleware
```python
import traceback
import logging

logger = logging.getLogger(__name__)

class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        try:
            return await call_next(request)
        except Exception as e:
            logger.error(
                f"Unhandled exception: {e}",
                extra={
                    "request_id": get_request_id(),
                    "path": request.url.path,
                    "traceback": traceback.format_exc(),
                },
            )
            return JSONResponse(
                status_code=500,
                content={"detail": "Internal server error"},
            )
```

## Dependency Injection

### Service Layer Pattern
```python
# app/services/user.py
from app.crud.user import user_crud
from app.core.security import hash_password

class UserService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def register(self, user_in: UserCreate) -> User:
        # Check existing
        existing = await user_crud.get_by_email(self.db, email=user_in.email)
        if existing:
            raise ConflictError("Email already registered")

        # Create user
        return await user_crud.create(self.db, obj_in=user_in)

    async def update_password(self, user: User, new_password: str) -> User:
        return await user_crud.update(
            self.db,
            db_obj=user,
            obj_in={"hashed_password": hash_password(new_password)},
        )

# Dependency
async def get_user_service(db: DbSession) -> UserService:
    return UserService(db)

UserServiceDep = Annotated[UserService, Depends(get_user_service)]

# Usage
@router.post("/register")
async def register(user_in: UserCreate, service: UserServiceDep):
    return await service.register(user_in)
```

### Factory Pattern
```python
# app/core/factory.py
class ServiceFactory:
    def __init__(self, db: AsyncSession):
        self.db = db
        self._user_service = None
        self._order_service = None

    @property
    def user_service(self) -> UserService:
        if not self._user_service:
            self._user_service = UserService(self.db)
        return self._user_service

    @property
    def order_service(self) -> OrderService:
        if not self._order_service:
            self._order_service = OrderService(self.db)
        return self._order_service

async def get_services(db: DbSession) -> ServiceFactory:
    return ServiceFactory(db)

ServicesDep = Annotated[ServiceFactory, Depends(get_services)]

# Usage
@router.post("/orders")
async def create_order(order_in: OrderCreate, services: ServicesDep):
    user = await services.user_service.get_current()
    return await services.order_service.create(order_in, user)
```

## Event-Driven Architecture

### Event Bus
```python
# app/core/events.py
from typing import Callable, Dict, List
import asyncio

class EventBus:
    def __init__(self):
        self._handlers: Dict[str, List[Callable]] = {}

    def subscribe(self, event: str, handler: Callable):
        if event not in self._handlers:
            self._handlers[event] = []
        self._handlers[event].append(handler)

    async def publish(self, event: str, data: dict):
        handlers = self._handlers.get(event, [])
        await asyncio.gather(*(h(data) for h in handlers))

event_bus = EventBus()

# Handlers
async def on_user_created(data: dict):
    await send_welcome_email(data["email"])

async def on_order_created(data: dict):
    await notify_warehouse(data["order_id"])

# Register handlers
event_bus.subscribe("user.created", on_user_created)
event_bus.subscribe("order.created", on_order_created)

# Publish events
await event_bus.publish("user.created", {"email": user.email})
```

## API Versioning

### URL Path Versioning
```python
# app/api/v1/router.py
from fastapi import APIRouter

api_router_v1 = APIRouter()
api_router_v1.include_router(users.router, prefix="/users")

# app/api/v2/router.py
api_router_v2 = APIRouter()
api_router_v2.include_router(users_v2.router, prefix="/users")

# app/main.py
app.include_router(api_router_v1, prefix="/api/v1")
app.include_router(api_router_v2, prefix="/api/v2")
```

### Header-Based Versioning
```python
from fastapi import Header

async def get_api_version(
    x_api_version: str = Header(default="1", alias="X-API-Version")
) -> str:
    return x_api_version

@router.get("/users")
async def get_users(version: str = Depends(get_api_version)):
    if version == "2":
        return await get_users_v2()
    return await get_users_v1()
```

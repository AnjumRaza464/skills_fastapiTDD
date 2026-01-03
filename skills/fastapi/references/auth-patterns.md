# Authentication Patterns

## Table of Contents
- [JWT Authentication](#jwt-authentication)
- [OAuth2 with External Providers](#oauth2-with-external-providers)
- [API Key Authentication](#api-key-authentication)
- [Role-Based Access Control (RBAC)](#role-based-access-control-rbac)
- [Rate Limiting](#rate-limiting)
- [Session-Based Auth](#session-based-auth)

## JWT Authentication

### Security Module
```python
# app/core/security.py
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from passlib.context import CryptContext

from app.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

def create_token(subject: str, token_type: str, expires_delta: timedelta) -> str:
    expire = datetime.now(timezone.utc) + expires_delta
    payload = {
        "sub": subject,
        "type": token_type,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

def create_access_token(user_id: int | str) -> str:
    return create_token(
        str(user_id),
        "access",
        timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )

def create_refresh_token(user_id: int | str) -> str:
    return create_token(
        str(user_id),
        "refresh",
        timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )

def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None
```

### Token Refresh Endpoint
```python
# app/api/v1/endpoints/auth.py
@router.post("/refresh", response_model=Token)
async def refresh_token(
    db: DbSession,
    refresh_token: str = Body(..., embed=True),
):
    payload = decode_token(refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    user = await user_crud.get(db, id=int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    return Token(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
    )
```

### Password Reset Flow
```python
def create_password_reset_token(email: str) -> str:
    return create_token(email, "password_reset", timedelta(hours=1))

@router.post("/forgot-password")
async def forgot_password(db: DbSession, email: EmailStr = Body(..., embed=True)):
    user = await user_crud.get_by_email(db, email=email)
    if user:
        token = create_password_reset_token(email)
        # Send email with token
        await send_password_reset_email(email, token)
    return {"message": "If email exists, reset link sent"}

@router.post("/reset-password")
async def reset_password(
    db: DbSession,
    token: str = Body(...),
    new_password: str = Body(...),
):
    payload = decode_token(token)
    if not payload or payload.get("type") != "password_reset":
        raise HTTPException(status_code=400, detail="Invalid token")

    user = await user_crud.get_by_email(db, email=payload["sub"])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    await user_crud.update(db, db_obj=user, obj_in={"hashed_password": hash_password(new_password)})
    return {"message": "Password updated"}
```

## OAuth2 with External Providers

### Google OAuth2
```python
# app/core/oauth.py
from authlib.integrations.starlette_client import OAuth

oauth = OAuth()
oauth.register(
    name="google",
    client_id=settings.GOOGLE_CLIENT_ID,
    client_secret=settings.GOOGLE_CLIENT_SECRET,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)

# app/api/v1/endpoints/auth.py
@router.get("/google/login")
async def google_login(request: Request):
    redirect_uri = request.url_for("google_callback")
    return await oauth.google.authorize_redirect(request, redirect_uri)

@router.get("/google/callback")
async def google_callback(request: Request, db: DbSession):
    token = await oauth.google.authorize_access_token(request)
    user_info = token.get("userinfo")

    user = await user_crud.get_by_email(db, email=user_info["email"])
    if not user:
        user = await user_crud.create(
            db,
            obj_in=UserCreate(
                email=user_info["email"],
                full_name=user_info.get("name"),
                password=secrets.token_urlsafe(32),  # Random password
            ),
        )

    return Token(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
    )
```

### GitHub OAuth2
```python
oauth.register(
    name="github",
    client_id=settings.GITHUB_CLIENT_ID,
    client_secret=settings.GITHUB_CLIENT_SECRET,
    access_token_url="https://github.com/login/oauth/access_token",
    authorize_url="https://github.com/login/oauth/authorize",
    api_base_url="https://api.github.com/",
    client_kwargs={"scope": "user:email"},
)
```

## API Key Authentication

### API Key Model
```python
# app/models/api_key.py
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base

class APIKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
```

### API Key Dependency
```python
# app/api/deps.py
from fastapi.security import APIKeyHeader

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

async def get_api_key_user(
    db: DbSession,
    api_key: str | None = Depends(api_key_header),
) -> User | None:
    if not api_key:
        return None

    result = await db.execute(
        select(APIKey).where(APIKey.key == api_key, APIKey.is_active == True)
    )
    key_obj = result.scalar_one_or_none()

    if not key_obj:
        return None

    # Update last used
    key_obj.last_used_at = datetime.utcnow()
    await db.commit()

    return await user_crud.get(db, id=key_obj.user_id)

# Combined auth (JWT or API Key)
async def get_current_user_or_api_key(
    db: DbSession,
    token_user: User | None = Depends(get_current_user_optional),
    api_key_user: User | None = Depends(get_api_key_user),
) -> User:
    user = token_user or api_key_user
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user
```

### Generate API Key
```python
import secrets

@router.post("/api-keys", response_model=APIKeyResponse)
async def create_api_key(
    db: DbSession,
    current_user: CurrentUser,
    name: str = Body(..., embed=True),
):
    key = secrets.token_urlsafe(32)
    api_key = APIKey(key=key, name=name, user_id=current_user.id)
    db.add(api_key)
    await db.commit()
    return {"key": key, "name": name}  # Only show key once!
```

## Role-Based Access Control (RBAC)

### Permission Model
```python
# app/models/permission.py
from enum import Enum

class Permission(str, Enum):
    READ_USERS = "users:read"
    WRITE_USERS = "users:write"
    DELETE_USERS = "users:delete"
    READ_ITEMS = "items:read"
    WRITE_ITEMS = "items:write"
    ADMIN = "admin:*"

# app/models/role.py
class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    permissions: Mapped[list[str]] = mapped_column(JSON, default=[])
```

### Permission Checker
```python
# app/api/deps.py
from functools import wraps

def require_permissions(*permissions: Permission):
    """Dependency that checks for required permissions."""
    async def permission_checker(current_user: CurrentUser):
        user_permissions = set()
        for role in current_user.roles:
            user_permissions.update(role.permissions)

        # Admin has all permissions
        if Permission.ADMIN in user_permissions:
            return current_user

        missing = set(permissions) - user_permissions
        if missing:
            raise HTTPException(
                status_code=403,
                detail=f"Missing permissions: {', '.join(missing)}",
            )
        return current_user

    return Depends(permission_checker)

# Usage
@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    db: DbSession,
    _: User = require_permissions(Permission.DELETE_USERS),
):
    await user_crud.delete(db, id=user_id)
    return {"message": "User deleted"}
```

## Rate Limiting

### With slowapi
```python
# app/core/limiter.py
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

# app/main.py
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Usage
@router.post("/login")
@limiter.limit("5/minute")
async def login(request: Request, ...):
    ...
```

### Custom Rate Limiter with Redis
```python
# app/core/rate_limit.py
import redis.asyncio as redis
from fastapi import HTTPException, Request

async def rate_limit(
    request: Request,
    key_prefix: str = "rate_limit",
    limit: int = 100,
    window: int = 60,
):
    redis_client = request.app.state.redis
    key = f"{key_prefix}:{request.client.host}"

    current = await redis_client.incr(key)
    if current == 1:
        await redis_client.expire(key, window)

    if current > limit:
        raise HTTPException(
            status_code=429,
            detail="Too many requests",
            headers={"Retry-After": str(window)},
        )
```

## Session-Based Auth

### With Redis Sessions
```python
# app/core/session.py
from uuid import uuid4
import redis.asyncio as redis

SESSION_EXPIRE = 3600 * 24 * 7  # 7 days

async def create_session(redis_client: redis.Redis, user_id: int) -> str:
    session_id = str(uuid4())
    await redis_client.setex(
        f"session:{session_id}",
        SESSION_EXPIRE,
        str(user_id),
    )
    return session_id

async def get_session_user(redis_client: redis.Redis, session_id: str) -> int | None:
    user_id = await redis_client.get(f"session:{session_id}")
    return int(user_id) if user_id else None

async def delete_session(redis_client: redis.Redis, session_id: str):
    await redis_client.delete(f"session:{session_id}")
```

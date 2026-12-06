from collections.abc import Callable

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, ForbiddenError
from app.core.security import decode_access_token
from app.db.models import User
from app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise AppError(401, "unauthenticated", "Bearer token is required")
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        raise AppError(401, "invalid_token", "Bearer token is invalid or expired") from exc
    user = db.scalar(
        select(User).where(
            User.id == payload["sub"],
            User.tenant_id == payload["tenant_id"],
            User.is_active.is_(True),
        )
    )
    if not user:
        raise AppError(
            401, "invalid_token_subject", "Token subject no longer exists or is inactive"
        )
    return user


def require_roles(*roles: str) -> Callable:
    allowed = set(roles)

    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed and user.role != "operations_admin":
            raise ForbiddenError(f"Role {user.role} is not authorized for this operation")
        return user

    return dependency


def actor_from_user(user: User):
    from app.workflow.orchestrator import Actor

    return Actor(id=user.id, tenant_id=user.tenant_id, role=user.role, email=user.email)

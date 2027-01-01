from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import InvalidTokenError, decode_access_token
from app.db.dependencies import get_db
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.user import User


bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    user: User
    organization_id: UUID | None
    role: str


@dataclass(frozen=True)
class TenantContext:
    organization_id: UUID
    user_id: UUID
    role: str


def _extract_payload(
    credentials: HTTPAuthorizationCredentials | None,
) -> dict[str, Any]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        return decode_access_token(credentials.credentials)
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthenticatedPrincipal:
    payload = _extract_payload(credentials)

    try:
        user_id = UUID(str(payload["sub"]))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user identifier in token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = (
        db.query(User)
        .filter(
            User.id == user_id,
            User.is_active.is_(True),
        )
        .first()
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )

    raw_org_id = payload.get("org_id")
    org_id: UUID | None = None
    if raw_org_id is not None:
        try:
            org_id = UUID(str(raw_org_id))
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid organization identifier in token",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc

    return AuthenticatedPrincipal(
        user=user,
        organization_id=org_id,
        role=str(payload.get("role") or "CANDIDATE"),
    )


def get_current_user(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> User:
    return principal.user


def get_tenant_context(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
) -> TenantContext:
    """Resolve and verify active organization membership from the JWT."""
    if principal.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organization context is required for this endpoint",
        )

    organization = (
        db.query(Organization)
        .filter(
            Organization.id == principal.organization_id,
            Organization.is_active.is_(True),
        )
        .first()
    )
    if not organization:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organization not found or inactive",
        )

    # Always re-check live membership so removed users lose access immediately
    membership = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.organization_id == principal.organization_id,
            OrganizationMember.user_id == principal.user.id,
        )
        .first()
    )
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User does not belong to this organization",
        )

    return TenantContext(
        organization_id=organization.id,
        user_id=principal.user.id,
        role=membership.role,
    )


def require_roles(*allowed_roles: str) -> Callable[..., TenantContext]:
    allowed = {role.upper() for role in allowed_roles}

    def _dependency(
        tenant: TenantContext = Depends(get_tenant_context),
    ) -> TenantContext:
        if tenant.role.upper() not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action",
            )
        return tenant

    return _dependency

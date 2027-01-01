from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    AuthenticatedPrincipal,
    TenantContext,
    get_current_principal,
    require_roles,
)
from app.db.dependencies import get_db
from app.schemas.auth import (
    CandidateRegisterRequest,
    LoginRequest,
    MeResponse,
    MemberCreateRequest,
    MembershipResponse,
    OrganizationRegisterRequest,
    SwitchOrganizationRequest,
    TokenResponse,
    UserResponse,
)
from app.services.auth_service import (
    AuthConflictError,
    AuthCredentialsError,
    AuthForbiddenError,
    authenticate_user,
    create_organization_member,
    list_organization_members,
    list_user_memberships,
    register_candidate_user,
    register_organization_with_admin,
    switch_active_organization,
)


router = APIRouter()


@router.post(
    "/register-organization",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_organization(
    data: OrganizationRegisterRequest,
    db: Session = Depends(get_db),
):
    try:
        return register_organization_with_admin(db=db, data=data)
    except AuthConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post(
    "/register-candidate",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_candidate(
    data: CandidateRegisterRequest,
    db: Session = Depends(get_db),
):
    try:
        return register_candidate_user(db=db, data=data)
    except AuthConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post(
    "/login",
    response_model=TokenResponse,
)
def login(
    data: LoginRequest,
    db: Session = Depends(get_db),
):
    try:
        return authenticate_user(
            db=db,
            email=data.email,
            password=data.password,
            organization_id=data.organization_id,
        )
    except AuthCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except AuthForbiddenError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc


@router.post(
    "/switch-organization",
    response_model=TokenResponse,
)
def switch_organization(
    data: SwitchOrganizationRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    try:
        return switch_active_organization(
            db=db,
            user=principal.user,
            organization_id=data.organization_id,
        )
    except AuthForbiddenError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc


@router.get(
    "/me",
    response_model=MeResponse,
)
def get_me(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    memberships = list_user_memberships(db=db, user_id=principal.user.id)
    return MeResponse(
        user=UserResponse.model_validate(principal.user),
        active_organization_id=principal.organization_id,
        active_role=principal.role,
        memberships=memberships,
    )


@router.get(
    "/members",
    response_model=list[MembershipResponse],
)
def get_members(
    tenant: TenantContext = Depends(require_roles("ADMIN", "RECRUITER")),
    db: Session = Depends(get_db),
):
    return list_organization_members(
        db=db,
        organization_id=tenant.organization_id,
    )


@router.post(
    "/members",
    response_model=MembershipResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_member(
    data: MemberCreateRequest,
    tenant: TenantContext = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
):
    try:
        return create_organization_member(
            db=db,
            organization_id=tenant.organization_id,
            data=data,
        )
    except AuthConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.user import User
from app.schemas.auth import (
    CandidateRegisterRequest,
    MemberCreateRequest,
    MembershipResponse,
    OrganizationRegisterRequest,
    OrganizationResponse,
    TokenResponse,
    UserResponse,
)


class AuthConflictError(Exception):
    """Raised when an organization slug or user email already exists."""


class AuthCredentialsError(Exception):
    """Raised when login credentials are invalid or account is inactive."""


class AuthForbiddenError(Exception):
    """Raised when a user lacks membership for the requested organization."""


def _build_token_response(
    user: User,
    organization: Organization | None,
    role: str,
) -> TokenResponse:
    token = create_access_token(
        subject=str(user.id),
        organization_id=str(organization.id) if organization else None,
        role=role,
    )
    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user),
        organization=(
            OrganizationResponse.model_validate(organization)
            if organization
            else None
        ),
        role=role,
    )


def register_organization_with_admin(
    db: Session,
    data: OrganizationRegisterRequest,
) -> TokenResponse:
    if db.query(Organization).filter(Organization.slug == data.organization_slug).first():
        raise AuthConflictError("Organization slug is already taken")

    if db.query(User).filter(User.email == data.email).first():
        raise AuthConflictError("An account with this email already exists")

    try:
        organization = Organization(
            name=data.organization_name.strip(),
            slug=data.organization_slug.strip().lower(),
            is_active=True,
        )
        user = User(
            full_name=data.full_name.strip(),
            email=data.email,
            hashed_password=hash_password(data.password),
            is_active=True,
        )
        db.add_all([organization, user])
        db.flush()

        membership = OrganizationMember(
            organization_id=organization.id,
            user_id=user.id,
            role="ADMIN",
        )
        db.add(membership)
        db.commit()
        db.refresh(organization)
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise AuthConflictError(
            "Organization slug or user email already exists"
        ) from exc
    except Exception:
        db.rollback()
        raise

    return _build_token_response(user=user, organization=organization, role="ADMIN")


def register_candidate_user(
    db: Session,
    data: CandidateRegisterRequest,
) -> TokenResponse:
    if db.query(User).filter(User.email == data.email).first():
        raise AuthConflictError("An account with this email already exists")

    try:
        user = User(
            full_name=data.full_name.strip(),
            email=data.email,
            hashed_password=hash_password(data.password),
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise AuthConflictError("An account with this email already exists") from exc
    except Exception:
        db.rollback()
        raise

    return _build_token_response(user=user, organization=None, role="CANDIDATE")


def authenticate_user(
    db: Session,
    email: str,
    password: str,
    organization_id: UUID | None = None,
) -> TokenResponse:
    user = db.query(User).filter(User.email == email.strip().lower()).first()
    if not user or not user.is_active:
        raise AuthCredentialsError("Invalid email or password")

    if not verify_password(password, user.hashed_password):
        raise AuthCredentialsError("Invalid email or password")

    memberships = (
        db.query(OrganizationMember, Organization)
        .join(Organization, OrganizationMember.organization_id == Organization.id)
        .filter(
            OrganizationMember.user_id == user.id,
            Organization.is_active.is_(True),
        )
        .order_by(OrganizationMember.created_at.asc())
        .all()
    )

    if organization_id is not None:
        matched = next(
            ((m, org) for m, org in memberships if org.id == organization_id),
            None,
        )
        if matched is None:
            raise AuthForbiddenError("User does not belong to this organization")
        membership, organization = matched
        return _build_token_response(
            user=user,
            organization=organization,
            role=membership.role,
        )

    if memberships:
        membership, organization = memberships[0]
        return _build_token_response(
            user=user,
            organization=organization,
            role=membership.role,
        )

    return _build_token_response(user=user, organization=None, role="CANDIDATE")


def switch_active_organization(
    db: Session,
    user: User,
    organization_id: UUID,
) -> TokenResponse:
    result = (
        db.query(OrganizationMember, Organization)
        .join(Organization, OrganizationMember.organization_id == Organization.id)
        .filter(
            OrganizationMember.user_id == user.id,
            OrganizationMember.organization_id == organization_id,
            Organization.is_active.is_(True),
        )
        .first()
    )
    if result is None:
        raise AuthForbiddenError("User does not belong to this active organization")

    membership, organization = result
    return _build_token_response(
        user=user,
        organization=organization,
        role=membership.role,
    )


def list_user_memberships(db: Session, user_id: UUID) -> list[MembershipResponse]:
    rows = (
        db.query(OrganizationMember, Organization)
        .join(Organization, OrganizationMember.organization_id == Organization.id)
        .filter(OrganizationMember.user_id == user_id)
        .order_by(OrganizationMember.created_at.asc())
        .all()
    )
    return [
        MembershipResponse(
            id=membership.id,
            organization_id=membership.organization_id,
            user_id=membership.user_id,
            role=membership.role,
            organization_name=org.name,
            organization_slug=org.slug,
            created_at=membership.created_at,
        )
        for membership, org in rows
    ]


def list_organization_members(
    db: Session,
    organization_id: UUID,
) -> list[MembershipResponse]:
    rows = (
        db.query(OrganizationMember, User)
        .join(User, OrganizationMember.user_id == User.id)
        .filter(OrganizationMember.organization_id == organization_id)
        .order_by(OrganizationMember.created_at.asc())
        .all()
    )
    return [
        MembershipResponse(
            id=membership.id,
            organization_id=membership.organization_id,
            user_id=membership.user_id,
            role=membership.role,
            user_full_name=user.full_name,
            user_email=user.email,
            created_at=membership.created_at,
        )
        for membership, user in rows
    ]


def create_organization_member(
    db: Session,
    organization_id: UUID,
    data: MemberCreateRequest,
) -> MembershipResponse:
    existing_user = db.query(User).filter(User.email == data.email).first()

    try:
        if existing_user is not None:
            existing_membership = (
                db.query(OrganizationMember)
                .filter(
                    OrganizationMember.organization_id == organization_id,
                    OrganizationMember.user_id == existing_user.id,
                )
                .first()
            )
            if existing_membership is not None:
                raise AuthConflictError(
                    "User is already a member of this organization"
                )
            user = existing_user
        else:
            user = User(
                full_name=data.full_name.strip(),
                email=data.email,
                hashed_password=hash_password(data.password),
                is_active=True,
            )
            db.add(user)
            db.flush()

        membership = OrganizationMember(
            organization_id=organization_id,
            user_id=user.id,
            role=data.role,
        )
        db.add(membership)
        db.commit()
        db.refresh(membership)
        db.refresh(user)
    except AuthConflictError:
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        raise AuthConflictError("User could not be added to organization") from exc
    except Exception:
        db.rollback()
        raise

    return MembershipResponse(
        id=membership.id,
        organization_id=membership.organization_id,
        user_id=membership.user_id,
        role=membership.role,
        user_full_name=user.full_name,
        user_email=user.email,
        created_at=membership.created_at,
    )

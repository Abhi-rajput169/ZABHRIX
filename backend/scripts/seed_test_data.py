
import uuid

from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.organization import Organization
from app.models.user import User
from app.models.organization_member import OrganizationMember


db: Session = SessionLocal()

try:
    # Create organization
    organization = Organization(
        id=uuid.uuid4(),
        name="ZABHRIX Test Company",
        slug=f"zabrix-test-{uuid.uuid4().hex[:8]}",
    )

    # Create recruiter user
    user = User(
        id=uuid.uuid4(),
        full_name="Test Recruiter",
        email=f"recruiter-{uuid.uuid4().hex[:8]}@example.com",
        hashed_password="TEMPORARY_TEST_HASH",
    )

    db.add_all([organization, user])
    db.flush()

    # Add recruiter to organization
    membership = OrganizationMember(
        organization_id=organization.id,
        user_id=user.id,
        role="RECRUITER",
    )

    db.add(membership)
    db.commit()

    print("TEST DATA CREATED SUCCESSFULLY")
    print("Organization ID:", organization.id)
    print("User ID:", user.id)

except Exception:
    db.rollback()
    raise

finally:
    db.close()

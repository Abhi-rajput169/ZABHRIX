
from datetime import datetime
from decimal import Decimal
from uuid import UUID
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from app.schemas.job_requirement import (
    JobRequirementCreate,
    JobRequirementResponse,
)


EmploymentType = Literal[
    "FULL_TIME",
    "PART_TIME",
    "CONTRACT",
    "INTERNSHIP",
]

WorkplaceType = Literal[
    "ONSITE",
    "HYBRID",
    "REMOTE",
]


class JobCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    department: str | None = Field(default=None, max_length=150)
    description: str = Field(min_length=1)
    location: str | None = Field(default=None, max_length=200)

    employment_type: EmploymentType = "FULL_TIME"
    workplace_type: WorkplaceType = "ONSITE"

    salary_min: Decimal | None = Field(default=None, ge=0)
    salary_max: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)

    closing_at: datetime | None = None

    requirements: list[JobRequirementCreate] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def validate_salary_range(self):
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_max < self.salary_min
        ):
            raise ValueError(
                "salary_max cannot be less than salary_min"
            )

        return self


class JobUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    department: str | None = Field(default=None, max_length=150)
    description: str | None = Field(default=None, min_length=1)
    location: str | None = Field(default=None, max_length=200)
    employment_type: EmploymentType | None = None
    workplace_type: WorkplaceType | None = None
    salary_min: Decimal | None = Field(default=None, ge=0)
    salary_max: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    closing_at: datetime | None = None
    requirements: list[JobRequirementCreate] | None = None

    @model_validator(mode="after")
    def validate_salary_range(self):
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_max < self.salary_min
        ):
            raise ValueError("salary_max cannot be less than salary_min")

        return self

    @model_validator(mode="after")
    def validate_non_nullable_fields(self):
        non_nullable_fields = {
            "title",
            "description",
            "employment_type",
            "workplace_type",
            "currency",
        }

        for field in non_nullable_fields:
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")

        return self


class JobResponse(BaseModel):
    id: UUID
    organization_id: UUID
    created_by_user_id: UUID | None

    title: str
    department: str | None
    description: str
    location: str | None

    employment_type: EmploymentType
    workplace_type: WorkplaceType

    salary_min: Decimal | None
    salary_max: Decimal | None
    currency: str

    status: Literal[
        "DRAFT",
        "PUBLISHED",
        "PAUSED",
        "CLOSED",
    ]

    source_type: Literal[
        "MANUAL",
        "CSV",
        "EXTERNAL",
    ]

    closing_at: datetime | None
    published_at: datetime | None

    created_at: datetime
    updated_at: datetime

    requirements: list[JobRequirementResponse]

    model_config = ConfigDict(from_attributes=True)

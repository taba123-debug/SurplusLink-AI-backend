from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.marketplace import Input, normalize

AccountType = Literal["SELLER", "BUYER"]


def example(**values) -> ConfigDict:
    return ConfigDict(json_schema_extra={"examples": [values]})


class RegisterRequest(Input):
    model_config = example(full_name="Ali Khan", email="ali@example.com", password="choose-a-long-password",
        account_type="SELLER", organization_name="Khan Bakers", city="Lahore", area="Gulberg",
        address="12 Main Boulevard", phone="03001234567")

    full_name: str = Field(min_length=1, max_length=150)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    account_type: AccountType
    organization_name: str = Field(min_length=1, max_length=150)
    city: str = Field(min_length=1, max_length=100)
    area: str = Field(min_length=1, max_length=120)
    address: str = Field(min_length=1, max_length=2000)
    phone: str = Field(min_length=7, max_length=30)

    # Matching compares cities exactly, so store them the way listings do.
    @field_validator("city", mode="before")
    @classmethod
    def normalize_city(cls, value):
        return normalize(value) if isinstance(value, str) else value


class LoginRequest(Input):
    model_config = example(email="ali@example.com", password="choose-a-long-password")
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class DemoLoginRequest(Input):
    model_config = example(account_type="SELLER")
    account_type: AccountType


class RefreshRequest(Input):
    model_config = example(refresh_token="paste-the-refresh_token-you-received")
    refresh_token: str = Field(min_length=20, max_length=200)


class UserSummary(BaseModel):
    id: UUID
    full_name: str
    email: str


class OrganizationSummary(BaseModel):
    id: UUID
    name: str
    city: str


class AccountResponse(BaseModel):
    account_type: AccountType
    role: Literal["OWNER", "MANAGER", "STAFF"]
    user: UserSummary
    organization: OrganizationSummary


class AuthResponse(AccountResponse):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class MessageResponse(BaseModel):
    message: str

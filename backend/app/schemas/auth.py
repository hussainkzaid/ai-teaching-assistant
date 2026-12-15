import re

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.roles import Role

PASSWORD_REGEX = re.compile(
    r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%?.&-])[A-Za-z\d@$!%?.&-]{8,}$"
)
PHONE_REGEX = re.compile(r"^\+?\d{10,15}$")


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    phone: str
    role: Role
    password: str = Field(max_length=72)
    invite_code: str = ""  # doctors and TAs need TEACHER_INVITE_CODE from .env

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        if not PHONE_REGEX.match(value):
            raise ValueError("Phone must be 10-15 digits, optionally starting with +")
        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not PASSWORD_REGEX.match(value):
            raise ValueError(
                "Password must be at least 8 characters and include a lowercase "
                "letter, an uppercase letter, a number, and a special character "
                "(@$!%?.&-)"
            )
        return value

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class RefreshRequest(BaseModel):
    refresh_token: str

class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class UserOut(BaseModel):
    id: int
    name: str
    email: EmailStr | None = None  # accounts made by the seed may have no email
    phone: str = ""
    role: Role
    username: str | None = None

    model_config = ConfigDict(from_attributes=True)
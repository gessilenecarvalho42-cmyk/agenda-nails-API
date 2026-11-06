from pydantic import BaseModel, Field
from typing import Optional


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=8, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    consent_whatsapp: bool = False
    role: str = "CLIENTE"

    address: Optional[str] = None
    description: Optional[str] = None

    client_id: Optional[int] = None
    manicure_id: Optional[int] = None


class UserResponse(BaseModel):
    id: int
    phone: str
    role: str
    client_id: Optional[int] = None
    manicure_id: Optional[int] = None

    model_config = {"from_attributes": True}


class LoginRequest(BaseModel):
    phone: str = Field(min_length=8, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    role: str = "CLIENTE"
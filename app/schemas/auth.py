from typing import Optional
from pydantic import BaseModel, Field


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    nis: Optional[str] = None
    nip: Optional[str] = None

class StudentResgisterRequest(BaseModel):
    nis_nip: str = Field(..., min_length=4, max_length=20, description="NIS" )
    password: str = Field(..., min_length=6, description="password for app")

class RegisterResponse(BaseModel):
    message: str
    user_id: int
    username: str
    role: str
    nis: str | None = None
    nip: str | None = None

    class Config:
        from_attributes = True
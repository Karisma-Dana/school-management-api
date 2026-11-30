from typing import Optional
from pydantic import BaseModel, Field
from datetime import date


class TeacherInfo(BaseModel):
    nip: str
    name : str
    phone_number: str | None = None
    profile_picture: str |None = None
    email: str
    sex: str
    faith: str | None = None
    address: str |None = None
    dob: date |None = None
    pob: str


    
    
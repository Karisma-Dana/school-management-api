from typing import Optional
from pydantic import BaseModel, Field
from datetime import date
from app.models.people import Sex, Faith




class StudentRegister(BaseModel):
    name: str
    phone_number: str
    major_id: int
    phone_number: str
    sex: Sex
    faith: Faith
    address: str
    dob: date
    pob: str

class TeacherRegister(BaseModel):
    name: str
    phone_number: str
    email: str
    sex: Sex
    faith: Faith
    address: str
    dob: date
    pob: str
    spesialization: list[int] = Field(..., min_length=1, description="List of specialization IDs for the teacher")


class StudentUpdate(BaseModel):
    student_name: str | None = None
    phone_num: str | None = None
    major_id: int | None = None
    sex: Sex | None = None
    faith: Faith | None = None
    address: str | None = None
    dob: date | None = None
    pob: str | None = None


class TeacherUpdate(BaseModel):
    name: str | None = None
    phone_number: str | None = None
    email: str | None = None
    sex: Sex | None = None
    faith: Faith | None = None
    address: str | None = None
    dob: date | None = None
    pob: str | None = None
    spesialization: list[int] | None = Field(None, description="List of specialization IDs for the teacher")
    
    

class DropdownItem(BaseModel):
    id: int
    name: str

class GetDropdown(BaseModel):
    major: list[DropdownItem]
    subject: list[DropdownItem]
    room_type: list[DropdownItem]
    faith: list[str]
    sex: list[str]
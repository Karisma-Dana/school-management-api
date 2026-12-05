from typing import Optional
from pydantic import BaseModel, Field, ConfigDict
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
    sex: Sex | None = None
    faith: Faith | None = None
    address: str | None = None
    dob: date | None = None
    pob: str | None = None


class TeacherUpdate(BaseModel):
    teacher_name: str |None = None
    email: str | None = None
    phone_num: str | None = None
    email: str | None = None
    sex: Sex | None = None
    faith: Faith | None = None
    address: str | None = None
    dob: date | None = None
    pob: str | None = None
    

class DropdownItem(BaseModel):
    id: int
    name: str

class GetDropdown(BaseModel):
    major: list[DropdownItem]
    subject: list[DropdownItem]
    room_type: list[DropdownItem]
    faith: list[str]
    sex: list[str]






class RoomCreate(BaseModel):
    room_name: str = Field(..., min_length=1, max_length=100)
    room_type_id: int = Field(..., gt=0)
    capacity: int = Field(..., ge=1, le=500)
    building: str | None = Field(default=None, max_length=50)
    floor: int | None = Field(default=None, ge=0, le=50)


class RoomUpdate(BaseModel):
    room_name: str | None = Field(default=None, min_length=1, max_length=100)
    room_type_id: int | None = Field(default=None, gt=0)
    capacity: int | None = Field(default=None, ge=1, le=500)
    building: str | None = Field(default=None, max_length=50)
    floor: int | None = Field(default=None, ge=0, le=50)


class RoomResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    room_id: int
    room_name: str
    room_type_id: int
    capacity: int
    building: str | None = None
    floor: int | None = None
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
    
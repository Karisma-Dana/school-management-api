from typing import Optional
from pydantic import BaseModel, Field

from datetime import date


#for standart respone dasboard


#for respone student info in class
class StudentInClassOut(BaseModel):
    nis: str
    name: str
    phone_number: str | None = None
    sex: str
    faith: str | None = None
    address: str | None = None
    profile_picture: str | None = None
    dob: date
    pob: str | None = None

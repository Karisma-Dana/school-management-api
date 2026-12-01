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

class ListClassTeacher(BaseModel):
    id: int
    name: str
    academic_year: str

class ListSubjectTeacher(BaseModel):
    id: int
    name: str
    class_join: list[ListClassTeacher] = []

class StudentScoreItem(BaseModel):
    profile_picture: str | None = None
    name: str
    nis: str
    uts: float | None = None
    uas: float | None = None
    tugas: float | None = None
    teacher_note: str |None = None

class ScoreUpdateItem(BaseModel):
    nis: str
    uts: float | None = None
    uas: float |None = None
    tugas: float | None = None
    teacher_note: float | None = None
    
class TeacherSubjectOut(BaseModel):
    subject_id: int
    subject_name: str

class TeacherSubjectClassOut(BaseModel):
    class_id: int
    class_name: str
    
    
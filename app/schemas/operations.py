from typing import Optional
from pydantic import BaseModel, Field
from datetime import time, date
import enum
from app.schemas.teacher import TeacherInfo
from app.schemas.student import StudentInClassOut
from app.models import Status


class StudentInfo(BaseModel):
    nis: str
    name: str
    major: str
    entry_year: int
    phone_number: str
    sex: str
    faith: str
    address: str
    profile_picture: str| None = None
    dob: date
    pob: str


class ClassDetailOut(BaseModel):
    class_id: int
    class_name: str
    grade_level: str
    major: str
    academic_year: str
    homeroom_teacher: TeacherInfo | None = None
    default_room: str | None = None
    total_student: int
    students: list[StudentInClassOut]

#for studnet 
class ClassScadule(BaseModel):
    day: str
    subject: str
    room_name: str
    start_time: time
    end_time: time
    teacher: TeacherInfo

class ClassSummary(BaseModel):
    name: str
    room: str
    building: str
    total_student: int

#for teacher
class TeacherSchedule(BaseModel):
    day: str
    subject: str
    room_name: str
    start_time: time
    end_time: time
    class_info: ClassSummary

class TeacherGeneralInfo(BaseModel):
    teacher: TeacherInfo
    total_student: int | None = None
    total_class: int | None = None
    total_hours: int | None = None
    total_specialization: int | None = None
    schedule: list[TeacherSchedule] = []


    
class ReportSummary(BaseModel):
    academic_year: str
    semester: int
    average_score: float | None = None
    is_complete: bool
    message: str | None = None

class AttendanceSummary(BaseModel):
    academic_year: str
    semester: int
    hadir: int
    izin: int
    sakit: int
    alpa: int
    total_meetings: int
    attendance_percentage: float
    message: str | None = None

class ScoreResponse(BaseModel):
    subject_name: str
    tugas: float
    uts: float
    uas: float
    teacher_note: str | None = None

class ReportFull(BaseModel):
    nis: str
    name: str
    address: str
    class_name: str
    grade: str
    semester: int
    academic_year: str
    homeRoom_teacher_nip: str
    homeRoom_teacher_name: str
    attendace_summary: AttendanceSummary
    score: list[ScoreResponse] = []


class StudentStandartResponse(BaseModel):
    student: StudentInfo
    attendance_status: Status | None = None
    class_name: str | None = None
    photo_profile: str |None = None
    semester: int
    attendance_presentation: int
    schdules_clasas: list[ClassScadule] = []
    report_summary: list[ReportSummary] = []



class StudentAttendanceChoice(str, enum.Enum):
    hadir = "Hadir"
    izin = "Izin"
    sakit = "Sakit"

class CheckInRequest(BaseModel):
    status: StudentAttendanceChoice = Field(..., example="Hadir")

class CheckInResponse(BaseModel):
    message: str
    nis: str
    attendance_date: date
    status: Status

class ProfilePicResponse(BaseModel):
    message: str
    profile_pic_url: str
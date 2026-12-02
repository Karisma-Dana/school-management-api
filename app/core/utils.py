from datetime import date
from sqlalchemy.orm import Session, joinedload, with_loader_criteria
from sqlalchemy import func, case, between
from app.models import *
from app.schemas import ReportSummary
from fastapi import HTTPException, status
from app.services import *

from zoneinfo import ZoneInfo
from datetime import date, datetime


SCHOOL_TZ = ZoneInfo("Asia/Makassar")

def get_current_academic_year(target_date: date | datetime | None = None) -> str:
    if target_date is None:
        current = datetime.now(SCHOOL_TZ)
    else:
        current = target_date

    if current.month >= 7:
        return f"{current.year}/{current.year + 1}"
    return f"{current.year - 1}/{current.year}"


def get_grade_and_semester(entry_year: int) -> dict:
    today = date.today()
    current_year = today.year
    current_month = today.month

    if current_month >= 7:
        semester = 1
        grade = 10 + (current_year - entry_year)
    else:
        semester = 2
        grade = 10 + (current_year - 1 - entry_year)

    return {
        "grade": grade,        
        "semester": semester   
    }

def get_current_class(db: Session, student_nis: str, grade: int) -> School_class | None:
    
    enrollment = (
        db.query(Class_enrol)
        .join(School_class, Class_enrol.class_id == School_class.class_id)
        .join(Grade_level, School_class.grade_level_id == Grade_level.grade_level_id)
        .filter(
            Class_enrol.nis == student_nis,
            Grade_level.grade_level == str(grade),
        ).first()
    )

    if not enrollment:
        return None

    # penggunaan reletion ship
    active_class = enrollment.school_class
    return active_class

def get_attendance_percentage(db: Session, student_nis: str) -> int:
    today = date.today()

    if today.month >= 7:
        start_date = date(today.year, 7, 1)
        end_date = date(today.year, 12, 31)
    else:
        start_date = date(today.year, 1, 1)
        end_date = date(today.year, 6, 30)

    result = db.query(
        func.count(Attendance.attendance_date).label("total_days"),
        func.sum(
            case((Attendance.status == Status.Hadir, 1), else_=0)
        ).label("total_hadir")
    ).filter(
        Attendance.nis == student_nis,
        Attendance.attendance_date.between(start_date, end_date)
    ).first()

    total_days = result.total_days or 0
    total_hadir = result.total_hadir or 0

    if total_days == 0:
        return 0

    return round((total_hadir / total_days) * 100)



def get_date_range(academic_year: str, semester:int) -> tuple[date, date]:

    start_year, end_year = map(int, academic_year.split("/"))

    if semester == 1:
        return date(start_year, 7, 1), date(start_year, 12, 31)
    else:
        return date(end_year, 1, 1), date(end_year, 6, 30)

    

def get_attendance_summary(db: Session, student_nis: str, academic_year:str, semester: int) -> dict:

    start_date, end_date = get_date_range(academic_year=academic_year, semester=semester)

    hadir_count = func.coalesce(func.sum(case((Attendance.status == Status.Hadir, 1), else_=0)), 0)
    izin_count = func.coalesce(func.sum(case((Attendance.status == Status.Izin, 1), else_=0)), 0)
    sakit_count = func.coalesce(func.sum(case((Attendance.status == Status.Sakit, 1), else_=0)), 0)
    alpa_count = func.coalesce(func.sum(case((Attendance.status == Status.Alpa, 1), else_=0)), 0)

    row = (
        db.query(
            hadir_count.label("hadir"),
            izin_count.label("izin"),
            sakit_count.label("sakit"),
            alpa_count.label("alpa"),
            func.count(Attendance.attendance_date).label("total_days")
        )
        .filter(
            Attendance.nis == student_nis,
            Attendance.attendance_date.between(start_date, end_date)
        ).one()
    )

    total = row.total_days or 0
    percentage = round((row.hadir / total) * 100, 2) if total > 0 else 0.0

    if total == 0:
        message = "Belum ada data kehadiran pada semester ini"
    elif date.today() <= end_date:
        message = "Rekap sementara (semester masih berjalan)"
    else:
        message = None

    return {
        "academic_year": academic_year,
        "semester": semester,
        "hadir": int(row.hadir),
        "izin": int(row.izin),
        "sakit": int(row.sakit),
        "alpa": int(row.alpa),
        "total_meetings": total,
        "attendance_percentage": percentage,
        "message": message,
    }


def get_report_summary(db: Session, student_nis: str) -> list[dict]:
    subject_final_score = (Score.tugas + Score.uts + Score.uas) / 3.0

    total_subject_req = func.count(Score.subject_req_id)
    is_all_filled = (
        (func.count(Score.tugas) == total_subject_req)
        & (func.count(Score.uts) == total_subject_req)
        & (func.count(Score.uas) == total_subject_req)

    )

    conditional_avg = case(
        (is_all_filled, func.round(func.avg(subject_final_score), 2)),
        else_=None,
    )

    rows = (
        db.query(
            Academic_year.academic_year.label("academic_year"),
            Score.semester.label("semester"),
            conditional_avg.label("average_score"),
            is_all_filled.label("is_complete"),
        )
        .join(Academic_year, Score.academic_year_id == Academic_year.academic_year_id)
        .filter(Score.nis == student_nis)
        .group_by(Score.academic_year_id, Academic_year.academic_year, Score.semester)
        .order_by(Score.academic_year_id.asc(), Score.semester.asc())
        .all()
    )

    return [
        ReportSummary(
            academic_year=row.academic_year,
            semester=row.semester,
            average_score=float(row.average_score) if row.average_score is not None else None,
            is_complete=bool(row.is_complete),
            message=None if row.is_complete else "Nilai mata pelajaran belum lengkap",
        )
        for row in rows
    ]

def get_student_schdules(db:Session, class_id: int ) -> list[dict]:
    rows = (
            db.query(
                Class_TimeTable.day.label("day"),
                TimeSlot.start_time.label("start_time"),
                TimeSlot.end_time.label("end_time"),
                Subject.subject_name.label("subject_name"),
                ClassRoom.room_name.label("room_name"),


                #teacher_info
                Teacher.nip.label("nip"),
                Teacher.teacher_name.label("teacher_name"),
                Teacher.email.label("email"),
                Teacher.phone_num.label("phone_num"),
                Teacher.profile_pic.label("profile_picture"),
                Teacher.sex.label("sex"),
                Teacher.faith.label("faith"),
                Teacher.address.label("address"),
                Teacher.dob.label("dob"),
                Teacher.pob.label("pob"),
            )
            .join(TimeSlot, Class_TimeTable.time_slot_id == TimeSlot.time_slot_id)
            .join(Subject, Class_TimeTable.subject_id == Subject.subject_id)
            .join(Teacher, Class_TimeTable.nip == Teacher.nip)
            .join(ClassRoom, Class_TimeTable.room_id == ClassRoom.room_id)
            .filter(
                Class_TimeTable.class_id == class_id,
                TimeSlot.is_break == False, 
            )
            .order_by(Class_TimeTable.day.asc(), TimeSlot.start_time.asc())
            .all()
        )

    return [
        {
            "day": row.day,
            "subject": row.subject_name,
            "room_name": row.room_name,
            "start_time": row.start_time,
            "end_time": row.end_time,
            "teacher":{
                "nip": row.nip,
                "name":row.teacher_name,
                "phone_number":row.phone_num,
                "profile_picture": generate_presigned_url(row.profile_picture),
                "email":row.email,
                "sex": row.sex,
                "faith": row.faith,
                "address": row.address,
                "dob": row.dob,
                "pob": row.pob,
            }
        }
        for row in rows
    ]

def get_student_score(db: Session,student_nis: str,  academic_year:str, semester:int) -> list[dict]:
    result = (
        db.query(Subject.subject_name.label("subject_name"),
                 Score.tugas,
                 Score.uts,
                 Score.uas,
                 Score.teacher_note
                 )
        .select_from(Score)
        .join(Academic_year, Score.academic_year_id == Academic_year.academic_year_id)
        .join(Subject_requirement, Score.subject_req_id == Subject_requirement.subject_req_id)
        .join(Subject, Subject.subject_id == Subject_requirement.subject_id)
        .filter(
            Score.nis == student_nis,
            Academic_year.academic_year == academic_year,
            Score.semester == semester
        ).all()
    )

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data nilai pada semester ini tidak ditemukan",
        )
    
    is_incomplete = any(
        row.tugas is None or row.uts is None or row.uas is None
        for row in result
        )

    if is_incomplete:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The data score is not yet complete",
        )

    
    return [
        {
            "subject_name": row.subject_name,
            "tugas": float(row.tugas), 
            "uts": float(row.uts), 
            "uas":float(row.uas), 
            "teacher_note": row.teacher_note,
        }
        for row in result
    ]

def get_student_report(db: Session, student_nis: str, academic_year: str, semester:int) -> dict:

    result = (
        db.query(
            Student.nis.label("nis"),
            Student.student_name.label("name"),
            Student.address.label("address"),
            School_class.class_name.label("class_name"),
            Grade_level.grade_level.label("grade"), 
            Academic_year.academic_year.label("academic_year"),
            Teacher.nip.label("teacher_nip"),
            Teacher.teacher_name.label("teacher_name"),
        )
        .join(Class_enrol, Student.nis == Class_enrol.nis)
        .join(School_class, Class_enrol.class_id == School_class.class_id)
        .join(Grade_level, School_class.grade_level_id == Grade_level.grade_level_id)
        .join(Academic_year, School_class.academic_year_id == Academic_year.academic_year_id)
        .join(Teacher, School_class.homeroom_teacher == Teacher.nip)
        .filter(
            Student.nis == student_nis,
            Student.deleted_at.is_(None),
            Academic_year.academic_year == academic_year,            
        ).first()
    )
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data kelas siswa pada tahun ajaran tersebut tidak ditemukan",
    )

    return{
        "nis": result.nis,
        "name": result.name,
        "address": result.address,
        "class_name": result.class_name,
        "grade": result.grade,
        "semester": semester,
        "academic_year": result.academic_year,
        "homeRoom_teacher_nip": result.teacher_nip,
        "homeRoom_teacher_name": result.teacher_name,
        "attendace_summary": get_attendance_summary(db, student_nis=student_nis, academic_year=academic_year, semester=semester),
        "score": get_student_score(db, student_nis, academic_year, semester)

    }

def get_class_detail(db: Session, class_id: int) -> dict:

    kelas = (
        db.query(School_class)
        .options(
            joinedload(School_class.class_enrolments).joinedload(Class_enrol.student),
            with_loader_criteria(Student, Student.deleted_at.is_(None)),
            joinedload(School_class.grade_level),
            joinedload(School_class.major),
            joinedload(School_class.teacher_homeroom),
            joinedload(School_class.classroom),
            joinedload(School_class.academic_year)
        )
        .filter(
            School_class.class_id == class_id
        ).first()
    )

    if not kelas:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="cant found class"
        )
    #extract all student object
    students = [enrol.student for enrol in kelas.class_enrolments if enrol.student is not None]

    return{
        "class_id": kelas.class_id,
        "class_name": kelas.class_name,
        "grade_level": kelas.grade_level.grade_level,
        "major": kelas.major.major_name,
        "academic_year": kelas.academic_year.academic_year,
        "homeroom_teacher": (
            {
                "nip" : kelas.teacher_homeroom.nip,
                "name": kelas.teacher_homeroom.teacher_name,
                "profile_picture": generate_presigned_url(kelas.teacher_homeroom.profile_pic),
                "phone_number": kelas.teacher_homeroom.phone_num,
                "email": kelas.teacher_homeroom.email,
                "sex": kelas.teacher_homeroom.sex,
                "faith": kelas.teacher_homeroom.faith,
                "address": kelas.teacher_homeroom.address,
                "dob": kelas.teacher_homeroom.dob,
                "pob": kelas.teacher_homeroom.pob,
            }
        ),
        "default_room": kelas.classroom.room_name,
        "total_student": len(students),
        "students": [
            {
                "nis": s.nis,
                "name": s.student_name,
                "phone_number": s.phone_num,
                "sex": s.sex,
                "faith": s.faith,
                "address": s.address,
                "profile_picture": generate_presigned_url(s.profile_pic),
                "dob": s.dob,
                "pob": s.pob
            }
            for s in students
        ]
    }


    

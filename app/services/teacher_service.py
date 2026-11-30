from datetime import datetime, time
from zoneinfo import ZoneInfo
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy import and_
from app.schemas import StudentAttendanceChoice

from app.models import *
from app.database import SessionLocal
from app.services.storage import *

# total_student: int | None = None
#     total_class: int | None = None
#     total_hours: int | None = None
#     total_spesialization: int | None = None


def teacher_info_summary(db: Session, nip: str, academic_year: str) -> dict:

    total_class_student = (
        db.query(
            func.count(func.distinct(Teacher_assignment.class_id)).label("total_class"),
            func.count(func.distinct(Class_enrol.nis)).label("total_student")
        )
        .join(School_class, Teacher_assignment.class_id == School_class.class_id)
        .join(Academic_year, School_class.academic_year_id == Academic_year.academic_year_id)
        .outerjoin(Class_enrol, School_class.class_id == Class_enrol.class_id)
        .filter(
            Teacher_assignment.nip == nip,
            Academic_year.academic_year == academic_year,
        ).one()
    )

    total_hours = (
        db.query(
            func.count(Class_TimeTable.time_slot_id)
        )
        .join(School_class, Class_TimeTable.class_id == School_class.class_id)
        .join(Academic_year, School_class.academic_year_id == Academic_year.academic_year_id)
        .join(TimeSlot, Class_TimeTable.time_slot_id == TimeSlot.time_slot_id)
        .filter(
            Class_TimeTable.nip == nip,
            Academic_year.academic_year == academic_year,
            TimeSlot.is_break == False
        )
        .scalar()
    )

    total_spesialization = (
        db.query(
            func.count(Subject_specialization.subject_id)
        ).filter(Subject_specialization.nip == nip).scalar()
    )

    return{
        "total_class": int(total_class_student.total_class or 0),
        "total_student": int(total_class_student.total_student or 0),
        "total_hours": int(total_hours or 0),
        "total_specialization": int(total_spesialization or 0)
    }



def get_teacher_general_info(db: Session, academic_year: str, nip: str) ->dict:


    teacher = db.query(Teacher).filter(Teacher.nip == nip).one()
    teacher_summary_stat = teacher_info_summary(db, teacher.nip, academic_year)

    schedules = (
        db.query(
            Class_TimeTable.day.label("day"),
            TimeSlot.start_time.label("start_time"),
            TimeSlot.end_time.label("end_time"),
            Subject.subject_name.label("subject_name"),
            ClassRoom.room_name.label("room_name"),

            School_class.class_name.label("class_name"),
            ClassRoom.building.label("building_name"),
            func.count(Class_enrol.nis).label("total_student"),
        )
        .select_from(Class_TimeTable)
        .join(TimeSlot, Class_TimeTable.time_slot_id == TimeSlot.time_slot_id)
        .join(Subject, Class_TimeTable.subject_id == Subject.subject_id)
        .join(School_class, Class_TimeTable.class_id == School_class.class_id)
        .join(Academic_year, School_class.academic_year_id == Academic_year.academic_year_id )
        .outerjoin(ClassRoom, Class_TimeTable.room_id == ClassRoom.room_id)
        .outerjoin(Class_enrol, School_class.class_id == Class_enrol.class_id)
        .filter(
            Class_TimeTable.nip == nip,
            Academic_year.academic_year == academic_year,
            TimeSlot.is_break == False
        )
        .group_by(
            Class_TimeTable.class_id,
            Class_TimeTable.day,
            Class_TimeTable.time_slot_id,
            TimeSlot.start_time,
            TimeSlot.end_time,
            Subject.subject_name,
            ClassRoom.room_name,
            ClassRoom.building,
            School_class.class_name,
        )
        .order_by(
            Class_TimeTable.day.asc(),
            TimeSlot.start_time.asc()
        )
        .all()
    )

    return{
        "teacher":{
            "nip": teacher.nip,
            "name": teacher.teacher_name,
            "phone_number": teacher.phone_num,
            "profile_picture": generate_presigned_url(teacher.profile_pic),
            "email": teacher.email,
            "sex": teacher.sex,
            "faith": teacher.faith,
            "address": teacher.address,
            "dob": teacher.dob,
            "pob": teacher.pob,
        },
        "total_student": teacher_summary_stat["total_student"],
        "total_class": teacher_summary_stat["total_class"],
        "total_hours": teacher_summary_stat["total_hours"],
        "total_specialization": teacher_summary_stat["total_specialization"],
        "schedule":[
            {
                "day": s.day,
                "subject": s.subject_name,
                "room_name": s.room_name,
                "start_time": s.start_time,
                "end_time": s.end_time,
                "class_info": {
                    "name": s.class_name,
                    "room": s.room_name,
                    "building": s.building_name,
                    "total_student": s.total_student,
                },
            }
            for s in schedules
        ],

    }


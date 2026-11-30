from datetime import datetime, time
from zoneinfo import ZoneInfo
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.schemas import StudentAttendanceChoice

from app.models import Attendance, Status, Class_enrol, School_class, Academic_year
from app.database import SessionLocal


SCHOOL_TZ = ZoneInfo("Asia/Makassar")
ATTENDANCE_START = time(7, 0)
ATTENDANCE_END = time(8, 30)


def check_in_student(db: Session, nis: str, chosen_status:StudentAttendanceChoice ) -> Attendance:
    now = datetime.now(SCHOOL_TZ)
    today = now.date()
    current_time = now.time()

    if now.weekday() >= 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Absensi hanya dibuka pada hari sekolah (Senin - Jumat)",
        )

    if current_time < ATTENDANCE_START:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="attendance system not open yet (start at 07:00)",
        )

    existing = (
        db.query(Attendance)
        .filter(
            Attendance.nis == nis,
            Attendance.attendance_date == today,
        )
        .first()
    )
    if existing: 
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"allready check in for today: {existing.status.value}",
        )

    if current_time <= ATTENDANCE_END:
        final_status = Status(chosen_status.value)
    else:
        final_status = Status.Alpa

    new_attendance = Attendance(
        nis=nis,
        attendance_date=today,
        status=final_status,
    )
    db.add(new_attendance)
    db.commit()
    db.refresh(new_attendance)

    return new_attendance


def get_current_academic_year_str(now: datetime) -> str:
    if now.month >= 7:
        return f"{now.year}/{now.year + 1}"
    return f"{now.year - 1}/{now.year}"


def auto_mark_alpa():
    now = datetime.now(SCHOOL_TZ)

    if now.weekday() >= 5:
        return
    today = now.date()
    current_ay = get_current_academic_year_str(now)
    db: Session = SessionLocal()

    try:
        missing_nis_rows = (
            db.query(
                Class_enrol.nis
            )
            .join(School_class, Class_enrol.class_id == School_class.class_id)
            .join(Academic_year, School_class.academic_year_id == Academic_year.academic_year_id)
            .outerjoin(
                Attendance,
                and_(
                    Attendance.nis == Class_enrol.nis,
                    Attendance.attendance_date == today,
                ),
            )
            .filter(
                Academic_year.academic_year == current_ay,
                Attendance.nis.is_(None)
            )
            .distinct()
            .all()
        )


        if not missing_nis_rows:
            return

        alpa_records  = [
            Attendance(nis=row.nis, attendance_date=today, status=Status.Alpa)
            for row in missing_nis_rows
        ]

        db.bulk_save_objects(alpa_records)
        db.commit()
        
    except Exception as e:
        db.rollback()
        print(f"[AUTO-ALPA ERROR] {e}")
    finally:
        db.close()

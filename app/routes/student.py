from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.schemas import *
from app.database import get_db
from app.models import *
from app.core import *

from app.services import *

router = APIRouter(prefix="/student", tags=["student_session"] )


@router.get("/me/dashboard", response_model=StudentStandartResponse)
def student_dashboard(
    current_student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    student = (
        db.query(
            Student.nis.label("nis"),
            Student.student_name.label("name"),
            Student.phone_num.label("phone_number"),
            Student.entry_year.label("entry_year"),
            Student.sex.label("sex"),
            Student.faith.label("faith"),
            Student.address.label("address"),
            Student.profile_pic.label("profile_picture"),
            Student.dob.label("dob"),
            Student.pob.label("pob"),
            Major.major_name.label("major_name"),
        )
        .select_from(Student)
        .join(Major, Student.major_id == Major.major_id)
        .filter(
            Student.nis == current_student.nis).one())

    today = datetime.now(SCHOOL_TZ).date()
    attendance_status = (
        db.query(
            Attendance.status,
        )
        .select_from(Attendance)
        .filter(
            Attendance.nis == student.nis,
            Attendance.attendance_date == today,
        ).scalar()
    )

    academic_info = get_grade_and_semester(student.entry_year)
    student_class = get_current_class(db, student.nis, academic_info["grade"])
    attendance_percentage = get_attendance_percentage(db, student.nis)
    schedules=get_student_schdules(db, student_class.class_id if student_class else [])

    report_summary = get_report_summary(db, student.nis)
    
    

    student_info = StudentInfo(
        nis=student.nis,
        name=student.name,
        major=student.major_name,
        entry_year=student.entry_year,
        phone_number=student.phone_number,
        sex=student.sex,
        faith=student.faith,
        address=student.address,
        profile_picture=student.profile_picture,
        dob=student.dob,
        pob=student.pob,
    )

    return StudentStandartResponse(
        student=student_info,
        class_name=student_class.class_name if student_class else None,
        attendance_status=attendance_status.value if attendance_status else None,
        photo_profile=generate_presigned_url(student.profile_picture),
        semester=academic_info["semester"],
        attendance_presentation=attendance_percentage if student_class else None,
        schdules_clasas=schedules if student_class else None,
        report_summary=report_summary
    )



@router.get("/me/report", response_model=ReportFull)
def student_report(
    academic_year: str = Query(..., example="2025/2026"),
    semester: int = Query(..., ge=1, le=2, example=1),
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    student_nis = current_user.nis
    return get_student_report(db, student_nis, academic_year, semester)


@router.get("/me/class", response_model=ClassDetailOut)
def student_class(
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db)
):
    student = db.query(Student).filter(Student.nis == current_user.nis).one()
    academic_info = get_grade_and_semester(student.entry_year)
    current_class = get_current_class(db, student.nis, academic_info["grade"])

    return get_class_detail(db, current_class.class_id)

@router.post(
    "/check-in",
    response_model=CheckInResponse,
    status_code=status.HTTP_201_CREATED,
)
def student_check_in(
    payload: CheckInRequest,
    current_user: User = Depends(require_student),
    db:Session = Depends(get_db),
):
    record = check_in_student(db, current_user.nis, chosen_status=payload.status)

    if record.status == Status.Alpa:
        message = "attendance time is allready over at 8.30"
    else:
        message = f"Success, today you sign as {record.status.value}"

    return CheckInResponse(
        message=message,
        nis=current_user.nis,
        attendance_date=record.attendance_date,
        status=record.status,
    )













    




    
        






    

from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.schemas import *
from app.database import get_db
from app.models.user import User
from app.models.people import Student
from app.core import (get_grade_and_semester, get_current_user, get_current_class, 
get_attendance_percentage, require_student, get_report_summary, get_student_schdules, 
get_student_report, get_class_detail )

from app.services import *

router = APIRouter(prefix="/student", tags=["studnet_session"] )


@router.get("/me/dashboard", response_model=StudentStandartResponse)
def student_dashboard(
    current_student: User = Depends(require_student),
    db: Session = Depends(get_db)
):
    student = db.query(Student).filter(Student.nis == current_student.nis).one()
    academic_info = get_grade_and_semester(student.entry_year)
    student_class = get_current_class(db, student.nis, academic_info["grade"])
    attendance_percentage = get_attendance_percentage(db, student.nis)
    schedules=get_student_schdules(db, student_class.class_id)

    report_summary = get_report_summary(db, student.nis)

    return StudentStandartResponse(
        name=student.student_name,
        class_name=student_class.class_name if student_class else None,
        photo_profile=generate_presigned_url(student.profile_pic),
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
@router.patch(
        "/me/upload_photo", 
        response_model=ProfilePicResponse, 
        status_code=status.HTTP_200_OK)
async def student_upload_photo(
    photo: UploadFile = File(...), 
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db)
):
    student = db.query(Student).filter(Student.nis == current_user.nis).one()
    old_object_key = student.profile_pic
    is_replacing = old_object_key is not None

    new_object_key = await upload_photo(photo, student.nis)
    student.profile_pic = new_object_key
    db.commit()
    db.refresh(student)

    if is_replacing:
        delate_photo(old_object_key)

    return ProfilePicResponse(
        message="Photo profile have done change" if is_replacing else "photo submited",
        profile_pic_url=generate_presigned_url(new_object_key)
    )
    
    










    




    
        






    

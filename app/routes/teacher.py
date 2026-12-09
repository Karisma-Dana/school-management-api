from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.core.utils import get_class_detail, get_current_academic_year
from app.schemas import *
from app.database import get_db
from app.models import *
from app.core import *
from app.services import *
from datetime import date

router = APIRouter(prefix="/teacher", tags=["teacher_session"])


@router.get("/me/dashboard", response_model=TeacherGeneralInfo)
def teacher_dashboard(
        current_user: User = Depends(require_teacher),
        db: Session = Depends(get_db)
):
    now_academic_year = get_current_academic_year(datetime.now(SCHOOL_TZ).date())
    return get_teacher_general_info(db, now_academic_year, current_user.nip)
    




@router.get(
    "/me/classes/{class_id}/subjects/{subject_id}/scores",
    response_model=list[StudentScoreItem],
    status_code=status.HTTP_200_OK,
)
def read_class_subject_scores(
    class_id: int,
    subject_id: int,
    semester: int,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db)
):
    return get_class_subject_scores(
        db=db,
        nip=current_user.nip,
        class_id=class_id,
        subject_id=subject_id,
        semester=semester,
    )


@router.put(
    "/me/classes/{class_id}/subjects/{subject_id}/scores",
    status_code=status.HTTP_200_OK,
)
def save_student_scores(
    class_id: int,
    subject_id: int,
    semester: int,
    payload: list[ScoreUpdateItem],
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db)
):
    is_assigned = (
        db.query(Teacher_assignment)
        .filter(
            Teacher_assignment.nip == current_user.nip,
            Teacher_assignment.class_id == class_id,
            Teacher_assignment.subject_id == subject_id,
        )
        .first()
    )

    if not is_assigned:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="you not belongs to this subject or class"
        )

    req_info = (
        db.query(
            Subject_requirement.subject_req_id,
            School_class.academic_year_id,
        )
        .select_from(School_class)
        .join(
            Subject_requirement,
            and_(
                Subject_requirement.subject_id == subject_id,
                Subject_requirement.grade_level_id == School_class.grade_level_id,
                Subject_requirement.major_id == School_class.major_id
            )
        )
        .filter(
            School_class.class_id == class_id
        )
        .first()
    )
    if not req_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="subject data not found",
        )

    total_updated = 0
    for item in payload:
        rows = (
            db.query(Score)
            .filter(
                Score.nis == item.nis,
                Score.subject_req_id == req_info.subject_req_id,
                Score.academic_year_id == req_info.academic_year_id,
                Score.semester == semester,
            )
            .update(
                {
                    "uts": item.uts,
                    "uas": item.uas,
                    "tugas": item.tugas,
                    "teacher_note": item.teacher_note,
                },
                synchronize_session=False,
            )
        )
        print(
            f"nis={item.nis}, req_id={req_info.subject_req_id}, "
            f"ay_id={req_info.academic_year_id}, sem={semester} -> updated={rows}"
        )
        total_updated += rows

    db.commit()
    return {"updated_rows": total_updated}




@router.get("/me/homeroom", response_model=ClassDetailOut)
def homeroom(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):
    
    now_academic_year = get_current_academic_year(datetime.now(SCHOOL_TZ).date())
    class_id = (
        db.query(
            School_class.class_id
        )
        .join(Academic_year, School_class.academic_year_id == Academic_year.academic_year_id)
        .filter(School_class.homeroom_teacher == current_user.nip, 
                Academic_year.academic_year == now_academic_year).scalar()
    )

    if class_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="you are not assigned as a homeroom teacher"
        )

    return get_class_detail(db, class_id)





@router.get("/me/subjects", 
            response_model=list[TeacherSubjectOut],
            status_code=status.HTTP_200_OK)
def get_my_tought_subjects(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher)
):

    now_academic_year = get_current_academic_year(datetime.now(SCHOOL_TZ).date())

    rows = (
        db.query(
            Subject.subject_id,
            Subject.subject_name
        )
        .select_from(Teacher_assignment)
        .join(Subject, Teacher_assignment.subject_id == Subject.subject_id)
        .join(School_class, Teacher_assignment.class_id == School_class.class_id)
        .join(Academic_year, School_class.academic_year_id == Academic_year.academic_year_id)
        .filter(
            Teacher_assignment.nip == current_user.nip,
            Academic_year.academic_year == now_academic_year
        )
        .distinct()
        .order_by(Subject.subject_name.asc())
        .all()

    )

    return [
        TeacherSubjectOut(
            subject_id=row.subject_id,
            subject_name=row.subject_name
        )
        for row in rows
    ]





@router.get("/me/subjects/{subject_id}/classes",
            response_model=list[TeacherSubjectClassOut],
            status_code=status.HTTP_200_OK)
def get_my_tought_class(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_teacher),
):

    now_academic_year = get_current_academic_year(datetime.now(SCHOOL_TZ).date())

    rows = (
        db.query(
            School_class.class_id.label("class_id"),
            School_class.class_name.label("class_name")
        )
        .select_from(Teacher_assignment)
        .join(School_class, Teacher_assignment.class_id == School_class.class_id)
        .join(Academic_year, School_class.academic_year_id == Academic_year.academic_year_id)
        .filter(
            Teacher_assignment.nip == current_user.nip,
            Teacher_assignment.subject_id == subject_id,
            Academic_year.academic_year == now_academic_year,
        )
        .distinct()
        .order_by(School_class.class_name.asc())
        .all()
    )

    return [
        TeacherSubjectClassOut(
            class_id=row.class_id,
            class_name=row.class_name
        )
        for row in rows
    ]


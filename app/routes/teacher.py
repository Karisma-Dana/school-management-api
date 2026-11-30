from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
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
    



from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.schemas import *
from app.database import get_db
from app.models import *
from app.core import *
from app.services import *
from datetime import date


router = APIRouter(prefix="/admin", tags=["admin_session"])


@router.post("/me/student/register", status_code=status.HTTP_200_OK)
def student_register(
    payload: StudentRegister,
    db:Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    
    # check if student allready exists
    
    






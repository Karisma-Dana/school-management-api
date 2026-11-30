from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import *
from app.core.security import verify_password, create__access_token, hash_password
from app.schemas.auth import TokenResponse, RegisterResponse, StudentResgisterRequest

from app.core.dependencies import get_current_user, require_student  


router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/login", response_model=TokenResponse)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db:Session = Depends(get_db)
):
    user = db.query(User).filter(User.username == form_data.username).first()

    if not user or not verify_password(form_data.password, user.password_hash):
         raise HTTPException(
              status_code=status.HTTP_401_UNAUTHORIZED,
              detail="wrong username and password", 
              headers={"WWW-Authenticate" : "Bearer"}
         )

    if not user.is_active:
         raise HTTPException(
              status_code=status.HTTP_403_FORBIDDEN,
              detail="account disabled"
         )

    token_payload = {
         "sub": str(user.user_id),
         "role": user.role,
         "nis": user.nis,
         "nip": user.nip
    }
    access_token = create__access_token(data=token_payload)

    return TokenResponse(
         access_token=access_token,
         token_type="bearer",
         role=user.role,
         nis=user.nis,
         nip=user.nip
    )


@router.post(
          "/register",
          response_model=RegisterResponse,
          status_code=status.HTTP_201_CREATED)
def register_student(
          payload: StudentResgisterRequest,
          db:Session = Depends(get_db)
):

     #check apakah terdaftar jadi siswa:
     student_exists = db.query(Student).filter(Student.nis == payload.nis_nip).first()

     teacher_exists = db.query(Teacher).filter(Teacher.nip == payload.nis_nip).first()
     
     if not student_exists and not teacher_exists:
          raise HTTPException(
               status_code=status.HTTP_404_NOT_FOUND,
               detail="NIS or NIP not found"
          )

     account_exists = db.query(User).filter(User.username == payload.nis_nip).first()
     if account_exists:
          raise HTTPException(
               status_code=status.HTTP_409_CONFLICT,
               detail="account allready exists"
          )


     if student_exists:
          new_user = User(
               username=payload.nis_nip,
               password_hash=hash_password(payload.password),
               role="student", 
               nis=payload.nis_nip,
          )

          
          db.add(new_user)
          db.commit()
          db.refresh(new_user)

          return RegisterResponse(
               message="Resgistration Accepted", 
               user_id=new_user.user_id,
               username=new_user.username,
               role=new_user.role,
               nis=new_user.nis
          )
     else:
          new_user = User(
               username=payload.nis_nip,
               password_hash=hash_password(payload.password),
               role="teacher", 
               nip=payload.nis_nip
          )

          db.add(new_user)
          db.commit()
          db.refresh(new_user)

          return RegisterResponse(
               message="Resgistration Accepted", 
               user_id=new_user.user_id,
               username=new_user.username,
               role=new_user.role,
               nip=new_user.nip
          )      


@router.get("/me")
def test_current_user(current_user: User = Depends(get_current_user)):
    return {
        "status": "Token valid!",
        "user_id": current_user.user_id,
        "username": current_user.username,
        "role": current_user.role,
        "nis": current_user.nis,
        "nip": current_user.nip,
    }

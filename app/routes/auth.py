from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.core.security import verify_password, create__access_token
from app.schemas.auth import TokenResponse

from app.core.dependencies import get_current_user, require_student  
from app.models.user import User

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

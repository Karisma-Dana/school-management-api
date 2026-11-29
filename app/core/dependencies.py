from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.security import decode_access_token
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login",)



#for getting basic information from payload (didapatkan dari header)
def get_current_user(
        token: str = Depends(oauth2_scheme),
        db: Session = Depends(get_db)
)-> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token tidak valid atau sudah kedaluwarsa",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_access_token(token)
    
    user_id: str | None = payload.get("sub")
    if user_id is None:
        raise credentials_exception

    user = db.query(User).filter(User.user_id == int(user_id)).first()
    if user is None or not user.is_active:
        raise credentials_exception

    return user


def require_admin(current_user:User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="access denied: only for Admin"
        )

    return current_user

def require_teacher(current_user:User = Depends(get_current_user)) -> User:
    if current_user.role != "teacher":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="access denied: only for Teacher"
        )

    return current_user

def require_student(current_user:User = Depends(get_current_user)) -> User:
    if current_user.role != "student" or not current_user.nis:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="access denied: only for studnet"
        )

    return current_user

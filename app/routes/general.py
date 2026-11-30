from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.schemas import *
from app.database import get_db
from app.models.user import User
from app.models.people import Student
from app.core import *

from app.services import *

router = APIRouter(prefix="/general", tags=["general"])


@router.patch(
        "/me/upload_photo", 
        response_model=ProfilePicResponse, 
        status_code=status.HTTP_200_OK)
async def student_upload_photo(
    photo: UploadFile = File(...), 
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    if current_user.nis:
        target = db.query(Student).filter(Student.nis == current_user.nis).one()
        identifier = current_user.nis
    elif current_user.nip:
        target = db.query(Teacher).filter(Teacher.nip == current_user.nip).one()
        identifier = current_user.nip
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="only student or teaccher can upload a photo profile"
        )

    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="profile data now found"
        )


    old_object_key = target.profile_pic
    is_replacing = old_object_key is not None

    new_object_key = await upload_photo(photo, identifier)
    target.profile_pic = new_object_key
    db.commit()
    db.refresh(target)

    if is_replacing:
        delate_photo(old_object_key)

    return ProfilePicResponse(
        message="Photo profile have done change" if is_replacing else "photo submited",
        profile_pic_url=generate_presigned_url(new_object_key)
    )
    
    
from app.database import get_db
from sqlalchemy.orm import session
from fastapi import Depends
from app.models import *

def CreateNis(entry_year: int, major_id: int, db: session = Depends(get_db)) -> str:
    
    prefix = f"{entry_year}{major_id}"
    
    expected_length = len(prefix) + 4
    last_nis = (
        db.query(Student.nis)
        .filter(
            Student.nis.like(f"{prefix}%"),
            Student.major_id == major_id,
        )
        .order_by(Student.nis.desc())
        .scalar()
    )
    
    if last_nis and len(last_nis) == expected_length:
        last_urutan = int(last_nis[-4:])
        next_urutan = last_urutan + 1
    else:    
        next_urutan = 1
        
    return f"{prefix}{next_urutan:04d}"
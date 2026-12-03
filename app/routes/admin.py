from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from websockets import route
from app.schemas import *
from app.database import get_db
from app.models import *
from app.core import *
from app.services import *
from datetime import date


router = APIRouter(prefix="/admin", tags=["admin_session"])


@router.patch("/me/student/{nis}/update", status_code=status.HTTP_200_OK)
def update_student(
    nis: str,
    payload: StudentUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    # 1. Tambahkan filter deleted_at.is_(None)
    student = (
        db.query(Student)
        .filter(Student.nis == nis, Student.deleted_at.is_(None))
        .first()
    )
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="student not found",
        )

    # 2. Abaikan field yang tidak dikirim maupun yang bernilai None
    update_data = {
        k: v
        for k, v in payload.model_dump(exclude_unset=True).items()
        if v is not None
    }
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="no data to update",
        )

    # 3. Langsung timpa kolom model (sudah cocok dengan StudentUpdate)
    for field, value in update_data.items():
        if hasattr(value, "value"):
            value = value.value
        setattr(student, field, value)

    try:
        db.commit()
        db.refresh(student)
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database integrity error: {str(e)}",
        )

    # 4. Wajib return agar tidak null
    return {
        "nis": student.nis,
        "student_name": student.student_name,
        "major_id": student.major_id,
        "phone_num": student.phone_num,
        "sex": student.sex,
        "faith": student.faith,
        "address": student.address,
        "dob": student.dob,
        "pob": student.pob,
    }



@router.delete("/me/student/{nis}/delete", status_code=status.HTTP_200_OK)
def soft_delete_student(
    nis: str,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    student = db.query(Student).filter(Student.nis == nis).first()
    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="student not found"
        )
    
    student.deleted_at = datetime.now(SCHOOL_TZ)
    try:
        db.commit()
        db.refresh(student)
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database integrity error: {str(e)}"
        )

@router.delete("/me/teacher/{nip}/delete", status_code=status.HTTP_200_OK)
def soft_delete_teacher(
    nip: str,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    teacher = db.query(Teacher).filter(Teacher.nip == nip).first()
    if not teacher:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="teacher not found"
        )
    
    teacher.deleted_at = datetime.now(SCHOOL_TZ)
    try:
        db.commit()
        db.refresh(teacher)
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database integrity error: {str(e)}"
        )


@router.get("/me/teachers", status_code=status.HTTP_200_OK)
def get_all_teachers(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    teachers = db.query(Teacher).filter(Teacher.deleted_at.is_(None)).all()
    return teachers



@router.get("/me/students", status_code=status.HTTP_200_OK)
def get_all_students(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    students = db.query(Student).filter(Student.deleted_at.is_(None)).all()
    return students



@router.get("/me/rooms", status_code=status.HTTP_200_OK)
def get_all_rooms(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    rooms = (
        db.query(
            ClassRoom,
            Room_type.room_type.label("room_type_name")
        )
        .select_from(ClassRoom)
        .join(Room_type, ClassRoom.room_type_id == Room_type.room_type_id)
        .all()
    )

    return [
    {
        "room_id": room.room_id,
        "room_name": room.room_name,
        "room_type": room_type_name,  # Nama tipe ruangan hasil join
        "capacity": room.capacity,
        "building": room.building,
        "floor": room.floor,
    }
    for room, room_type_name in rooms
]


@router.post("/me/student/register", status_code=status.HTTP_200_OK)
def student_register(
    payload: StudentRegister,
    db:Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):


    # range registration student
    month = date.today().month


    if month < 4 and month > 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="student registration only open on april and may, come back letter"
        )
    now_year = datetime.now().year
    # check if student allready exists
    check = (db.query(Student).filter(Student.student_name == payload.name, Student.entry_year == now_year)).scalar()
    if check:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="data allready register in this year"
        )
    
    
    new_nis = CreateNis(now_year, payload.major_id, db)
    new_student = Student(nis=new_nis,
                          student_name=payload.name,
                          entry_year=now_year,
                          major_id=payload.major_id,
                          sex=payload.sex,
                          dob=payload.dob,
                          pob=payload.pob,
                          faith=payload.faith,
                          address=payload.address,
                          phone_num=payload.phone_number
                          )

    db.add(new_student)
    db.commit()
    db.refresh(new_student)
   
   
   

@router.post("/me/teacher/register", status_code=status.HTTP_201_CREATED)
def teacher_register(
    payload: TeacherRegister,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):

    check = db.query(Teacher).filter(Teacher.email == payload.email).scalar()
    if check:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email guru sudah terdaftar.",
        )

    requested_ids = set(payload.spesialization)
    existing_rows = (
        db.query(Subject.subject_id)
        .filter(Subject.subject_id.in_(requested_ids))
        .all()
    )
    existing_ids = {row.subject_id for row in existing_rows}
    invalid_ids = requested_ids - existing_ids
    if invalid_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid subject IDs: {', '.join(map(str, invalid_ids))}",
        )
    new_nip = CreateNip(db)

    new_teacher = Teacher(
        nip=new_nip,
        teacher_name=payload.name,
        email=payload.email,
        sex=payload.sex.value if hasattr(payload.sex, "value") else payload.sex,
        dob=payload.dob,
        pob=payload.pob,
        faith=payload.faith.value if hasattr(payload.faith, "value") else payload.faith,
        address=payload.address,
        phone_num=payload.phone_number,
    )

    new_specs = [
        Subject_specialization(nip=new_nip, subject_id=sub_id)
        for sub_id in requested_ids
    ]

    try:
        db.add(new_teacher)
        db.flush()
        db.add_all(new_specs)
        db.commit()
        db.refresh(new_teacher)
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database integrity error: {str(e)}",
        )

    # 5. Kembalikan data guru yang baru terdaftar
    return {
        "nip": new_teacher.nip,
        "name": new_teacher.teacher_name,
        "email": new_teacher.email,
        "phone_number": new_teacher.phone_num,
        "sex": new_teacher.sex,
        "faith": new_teacher.faith,
        "address": new_teacher.address,
        "dob": new_teacher.dob,
        "pob": new_teacher.pob,
        "specializations": list(requested_ids),
    }

@router.get("/capacity")
def get_admission_capacity(
    min_classes_per_major: int = Query(0, ge=0, description="Minimal kelas wajib dibuka per jurusan"),
    db: Session = Depends(get_db),
    # current_admin: User = Depends(require_admin)
):
    return calculate_school_admission_capacity(
        db=db,
        min_classes_per_major=min_classes_per_major,
    )



@router.get("/me/dashbord", status_code=status.HTTP_200_OK)
def get_dashbord_info(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    
    now_academic_year = get_current_academic_year(datetime.now(SCHOOL_TZ).date())
    
    result = (
        db.query(
            func.count(func.distinct(Class_enrol.nis)).label("total_student"),
            func.count(func.distinct(Class_enrol.class_id)).label("total_class")
        )
        .select_from(Class_enrol)
        .join(Student, Class_enrol.nis == Student.nis)
        .join(School_class, Class_enrol.class_id == School_class.class_id)
        .join(Academic_year, School_class.academic_year_id == Academic_year.academic_year_id)
        .filter(
            Academic_year.academic_year == now_academic_year,
            
        )
    )
    








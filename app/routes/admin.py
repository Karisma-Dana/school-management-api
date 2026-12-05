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


MIN_CLASSES_PER_MAJOR = 3

router = APIRouter(prefix="/admin", tags=["admin_session"])


CURRICULUM_ID = 1 #kurikulum merdeka


@router.post("/timetables/auto-generate", status_code=status.HTTP_201_CREATED)
def generate_class_timetables(
    academic_year_id: int | None = Query(
        default=None,
        description="Opsional. Kosongkan untuk otomatis memakai tahun ajaran aktif saat ini.",
    ),
    curriculum_id: int = Query(default=1),
    overwrite_existing: bool = Query(
        default=False,
        description="Set True untuk menghapus jadwal lama pada tahun ajaran target dan menyusun ulang.",
    ),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    return auto_generate_timetable(
        db=db,
        academic_year_id=academic_year_id,
        curriculum_id=curriculum_id,
        overwrite_existing=overwrite_existing,
    )

@router.post("/me/classes/run-enrolment", status_code=status.HTTP_200_OK)
def trigger_annual_enrolment(
    prev_academic_year_id: int = Query(..., description="ID tahun ajaran sebelumnya"),
    target_academic_year_id: int = Query(..., description="ID tahun ajaran target/baru"),
    entry_year: int = Query(..., description="Tahun angkatan siswa baru kelas 10"),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):

    capacity_data = calculate_school_admission_capacity(
        db=db,
        min_classes_per_major=MIN_CLASSES_PER_MAJOR,
    )
    return run_annual_enrolment_and_promotion(
        db=db,
        prev_academic_year_id=prev_academic_year_id,
        target_academic_year_id=target_academic_year_id,
        entry_year=entry_year,
        # ============================================
    )


@router.post("/me/classes/run-auto-teacher-assignment", status_code=status.HTTP_200_OK)
def trigger_auto_teacher_assignment(
    academic_year_id: int = Query(..., description="ID tahun ajaran target/baru"),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    return auto_map_teacher_assignments(
        db=db,
        academic_year_id=academic_year_id,
    )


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
    if month not in [4, 5]:  # April
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="student registration only open on april and may, come back letter"
        )


    now_year = datetime.now().year
    check = (db.query(Student).filter(Student.student_name == payload.name, Student.entry_year == now_year)).scalar()
    if check:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="data allready register in this year"
        )


 #==========check if quota for major is full or not=========================
    capacity_data = calculate_school_admission_capacity(
        db=db,
        min_classes_per_major=MIN_CLASSES_PER_MAJOR,
    )
    major_quota = next(
        (m for m in capacity_data["quota_by_major"] if m["major_id"] == payload.major_id),
        None,
    )
    if not major_quota:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Major not found.",
        )

    max_quota = major_quota["max_classes_grade_10"] * major_quota["students_per_class"]
    registered_count = (
        db.query(func.count(Student.nis))
        .filter(
            Student.entry_year == now_year,
            Student.major_id == payload.major_id,
            Student.deleted_at.is_(None),
        )
        .scalar()
        or 0
    )
    available_students = max_quota - registered_count

    if available_students <= 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Quota for {major_quota['major_name']} is already full ({registered_count}/{max_quota}).",
        )

     #==========check if quota for major is full or not END ==================

    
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
    
    total_student= (
        db.query(
            func.count(func.distinct(Class_enrol.nis)),
        )
        .select_from(Class_enrol)
        .join(Student, Class_enrol.nis == Student.nis)
        .join(School_class, Class_enrol.class_id == School_class.class_id)
        .join(Academic_year, School_class.academic_year_id == Academic_year.academic_year_id)
        .filter(
            Academic_year.academic_year == now_academic_year,
            Student.deleted_at.is_(None),
        ).scalar()
    )
    
    total_class = (
        db.query(
            func.count(func.distinct(School_class.class_id))
        )
        .select_from(School_class)
        .join(Academic_year, School_class.academic_year_id == Academic_year.academic_year_id)
        .filter(
            Academic_year.academic_year == now_academic_year
        )
        .scalar()
    )
    
    total_teacher = (
        db.query(
            func.count(func.distinct(Teacher.nip))
            )
        .select_from(Teacher)
        .filter(
            Teacher.deleted_at.is_(None)
        )
        .scalar()
    )
    
    total_rooms = (
        db.query(
            func.count(ClassRoom.room_id)
        )
        .select_from(ClassRoom)
        .filter(
            ClassRoom.deleted_at.is_(None)
        )
        .scalar()
    )
    curriculum_name = (
        db.query(Curriculum.curriculum_name)
        .order_by(Curriculum.curriculum_id.desc())
        .limit(1)
        .scalar()
    )
    rooms_by_type = (
        db.query(
            Room_type.room_type.label("room_type"),
            func.count(ClassRoom.room_id).label("total")
        )
        .outerjoin(
            ClassRoom,
            and_(
                Room_type.room_type_id == ClassRoom.room_type_id,
                ClassRoom.deleted_at.is_(None)
            )
        )
        .group_by(
            Room_type.room_type_id,
            Room_type.room_type
        ).all()
    )
    
    student_per_year = (
        db.query(
            Student.entry_year.label("entry_year"),
            func.count(Student.nis).label("total")
        )
        .group_by(Student.entry_year)
        .order_by(Student.entry_year.asc())
        .all()
    )
    
    now_academic_year = get_current_academic_year(datetime.now(SCHOOL_TZ).date())
    list_major_info  =  (
        db.query(
            func.count(func.distinct(Class_enrol.nis)).label("total_student"),
            Academic_year.academic_year.label("academic_year"),
            Major.major_name.label("major_name"),
            Grade_level.grade_level.label("grade_level"),
            func.count(func.distinct(Class_enrol.class_id)).label("total_class"),
        )
        .select_from(Class_enrol)
        .join(School_class, Class_enrol.class_id == School_class.class_id)
        .join(Student, Class_enrol.nis == Student.nis)
        .join(Major, School_class.major_id == Major.major_id)
        .join(Academic_year, School_class.academic_year_id == Academic_year.academic_year_id)
        .join(Grade_level, School_class.grade_level_id == Grade_level.grade_level_id)
        .filter(
            Academic_year.academic_year == now_academic_year,
            Student.deleted_at.is_(None),
        )
        .group_by(
            Academic_year.academic_year,
            Major.major_id, 
            Major.major_name, 
            Grade_level.grade_level_id, 
            Grade_level.grade_level)
        .order_by(Major.major_id.asc(), Grade_level.grade_level_id.asc())
        .all()
    )
        
    return {
        "total_student": total_student,
        "total_class": total_class,
        "total_teacher": total_teacher,
        "total_rooms": total_rooms,
        "curriculum_name": curriculum_name,
        "student_per_year":[{
            "entry_year": s.entry_year,
            "total_student": int(s.total),
        } for s in student_per_year
        ],
        "rooms_by_type": [
            {
                "room_type": r.room_type,
                "total": r.total,
            }
            for r in rooms_by_type
        ],
        "data_summary": [
            {
                "academic_year": d.academic_year,
                "major": d.major_name,
                "grade": d.grade_level,
                "total_class": d.total_class,
                "total_student": d.total_student,
            } for d in list_major_info
        ]
        
    }
    
      
@router.get("/me/dropdown", response_model=GetDropdown ,status_code=status.HTTP_200_OK)
def get_dropdown(
    db: Session = Depends(get_db), 
    current_user: User = Depends(require_admin)
    ):
    
    majors_choice = (
        db.query(Major.major_id, Major.major_name)
        .order_by(Major.major_id.asc())
        .all()
    )
    
    subjects_choice = (
        db.query(
            Subject.subject_id,
            Subject.subject_name,
        )
        .order_by(Subject.subject_id.asc())
        .all()
    )

    rooms_type = (
        db.query(
            Room_type.room_type_id,
            Room_type.room_type,
        )
        .order_by(Room_type.room_type_id.asc())
        .all()
    )
    
    #get jurusan kelas(grade) total siswa total kelas 
    
    return {
        "major": [
            {
                "id": m.major_id,
                "name": m.major_name
            }for m in majors_choice
        ],
        "subject":[
            {
                "id": s.subject_id,
                "name": s.subject_name
            }for s in subjects_choice
        ],
        "room_type":[
            {
                "id": r.room_type_id,
                "name": r.room_type
            }for r in rooms_type
        ],
        "faith": [f.value for f in Faith],
        "sex": [s.value for s in Sex]
    }
    
    
    
    

    
    








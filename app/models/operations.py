from sqlalchemy import Column, Integer, String, ForeignKey, Enum, SmallInteger, CheckConstraint, Time, UniqueConstraint, Text, Date, PrimaryKeyConstraint,ForeignKeyConstraint, Numeric
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.mysql import YEAR
from app.database import Base
import enum




class School_class(Base):
    __tablename__ = "class"

    class_id = Column(Integer, primary_key=True, nullable=False, autoincrement=True)
    class_name = Column(String(50), nullable=False)
    grade_level_id = Column(
        Integer, 
        ForeignKey("grade_level.grade_level_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )
    major_id = Column(
        Integer,
        ForeignKey("major.major_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )
    homeroom_teacher = Column(
        String(25),
        ForeignKey("teacher.nip", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True
    )
    default_room_id = Column(
        Integer,
        ForeignKey("classroom.room_id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True
    )
    academic_year_id = Column(
        Integer,
        ForeignKey("academic_year.academic_year_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )

    #new (for master)
    teacher_assignment = relationship("Teacher_assignment", back_populates="school_class")
    class_enrolments = relationship("Class_enrol", back_populates="school_class")
    timetables = relationship("Class_TimeTable", back_populates="classroom")

    #new (for foreignKey)
    grade_level = relationship("Grade_level", back_populates="school_classes")
    major = relationship("Major", back_populates="school_classes")
    teacher_homeroom = relationship("Teacher", back_populates="school_classes")
    classroom = relationship("ClassRoom", back_populates="school_classes")
    academic_year = relationship("Academic_year", back_populates="school_classes")


    __table_args__ = (
        UniqueConstraint("class_name", "academic_year_id", name="uq_class_name_year"),
        UniqueConstraint("homeroom_teacher", "academic_year_id", name="uq_homeroom_teacher_year"),
        UniqueConstraint("default_room_id", "academic_year_id", name="uq_default_room_year"),
    )



class Class_enrol(Base):
    __tablename__ = "class_enrolment"

    nis = Column(
        String(20),
        ForeignKey("student.nis", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )
    class_id = Column(
        Integer,
        ForeignKey("class.class_id", ondelete="RESTRICT", onupdate="CASCADE")
    )

    __table_args__ = (
        
        PrimaryKeyConstraint("nis", "class_id",),
    )

    #new (for foreignKey)
    student = relationship("Student", back_populates="class_enrolments")
    school_class = relationship("School_class", back_populates="class_enrolments")


class Teacher_assignment(Base):
    __tablename__ = "teacher_assignment"

    nip = Column(
        String(25),
        ForeignKey("teacher.nip", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )
    subject_id = Column(
        Integer,
        ForeignKey("subject.subject_id",ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )
    class_id = Column(
        Integer,
        ForeignKey("class.class_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )

    #new (for foreignKey)
    teacher = relationship("Teacher", back_populates="teacher_assignments")#
    subject = relationship("Subject", back_populates="teacher_assignments")
    school_class = relationship("School_class", back_populates="teacher_assignment")

    #new (for master)
    timetables = relationship("Class_TimeTable", back_populates="assignment")
    __table_args__ = (
        PrimaryKeyConstraint("nip", "subject_id", "class_id"),
    )


class day (str, enum.Enum):
    Senin = "Senin"
    Selasa = "Selasa"
    Rabu = "Rabu"
    Kamis = "Kamis"
    Jumat = "Jumat"
    Sabtu = "Sabtu"


#timetable
class Class_TimeTable(Base):
    __tablename__ = "class_timetable"

    nip = Column(String(25), nullable=False)
    subject_id = Column(Integer, nullable=False)
    class_id = Column(
            Integer,
            ForeignKey("class.class_id", ondelete="RESTRICT", onupdate="CASCADE"),
            nullable=False
    )
    room_id = Column(
        Integer,
        ForeignKey("classroom.room_id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True
    )
    day = Column(Enum(day), nullable=False)
    time_slot_id = Column(
        String(5),
        ForeignKey("time_slot.time_slot_id",ondelete="SET NULL", onupdate="CASCADE" ),
        nullable=False
    )


    __table_args__ = (
        PrimaryKeyConstraint("class_id", "day", "time_slot_id"),
        UniqueConstraint("room_id","day","time_slot_id", name="uq_room_schedule"),
        UniqueConstraint("nip", "day", "time_slot_id", name="uq_teacher_schedule"),
        ForeignKeyConstraint(
            ["nip", "subject_id", "class_id"],
            [
                "teacher_assignment.nip",
                "teacher_assignment.subject_id",
                "teacher_assignment.class_id",
            ],
            ondelete="RESTRICT",
            onupdate="CASCADE",
            name="fk_timetable_assignment",
        ),
    )

    assignment = relationship("Teacher_assignment", back_populates="timetables")
    classroom = relationship("School_class", back_populates="timetables")
    time_slot = relationship("TimeSlot", back_populates="timetables")


class Status(str, enum.Enum):
    Hadir = "Hadir"
    Izin = "Izin"
    Sakit = "Sakit"
    Alpa = "Alpa"

#attendence 
class Attendance(Base):
    __tablename__ = "attendance_sheet"

    nis = Column(
        String(20),
        ForeignKey("student.nis", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )
    attendance_date = Column(Date, nullable=False)
    status = Column(Enum(Status), nullable=False, default=Status.Hadir)

    __table_args__ = (
        PrimaryKeyConstraint("nis", "attendance_date"),
    )

    #new (for foreignKey)
    student = relationship("Student", back_populates="attendances")



#score
class Score(Base):
    __tablename__ = "score"

    nis = Column(
        String(20),
        ForeignKey("student.nis", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    subject_req_id = Column(
        Integer,
        ForeignKey("subject_requirement.subject_req_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    academic_year_id = Column(
        Integer,
        ForeignKey("academic_year.academic_year_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    semester = Column(SmallInteger, nullable=False)

    uts = Column(Numeric(5, 2), nullable=True)
    uas = Column(Numeric(5, 2), nullable=True)
    tugas = Column(Numeric(5, 2), nullable=True)
    teacher_note = Column(Text, nullable=True)

    #new (for foreignKey)
    student = relationship("Student", back_populates="scores")
    subject_requirement = relationship("Subject_requirement", back_populates="scores")
    academic_year = relationship("Academic_year", back_populates="scores")


    __table_args__ = (
        PrimaryKeyConstraint(
            "nis",
            "subject_req_id",
            "academic_year_id",
            "semester",
            name="pk_score",
        ),
        CheckConstraint("semester IN (1, 2)", name="chk_score_semester"),
        CheckConstraint("uts BETWEEN 0 AND 100", name="chk_score_uts"),
        CheckConstraint("uas BETWEEN 0 AND 100", name="chk_score_uas"),
        CheckConstraint("tugas BETWEEN 0 AND 100", name="chk_score_tugas"),
    )








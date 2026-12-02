from sqlalchemy import Column, Integer, String, ForeignKey, Enum, SmallInteger, CheckConstraint, Time, UniqueConstraint, Text, Date, DateTime, PrimaryKeyConstraint, ForeignKeyConstraint, Numeric
from sqlalchemy.orm import relationship, mapped_column, Mapped
from sqlalchemy.dialects.mysql import YEAR
from app.database import Base
import enum
from datetime import date, datetime

class Sex(str, enum.Enum):
    M = "M"
    F = "F"

class Faith(str, enum.Enum):
    Islam = "Islam"
    Kristen = "Kristen"
    Hindu = "Hindu"
    Buddha = "Buddha"
    Konghucu = "Konghucu"
    Katolik = "Katolik"

#student 
class Student(Base):
    __tablename__ = "student"

    nis: Mapped[str] = mapped_column(String(20), primary_key=True, nullable=False)
    student_name: Mapped[str] = mapped_column(String(100), nullable=False)
    major_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("major.major_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    entry_year: Mapped[int] = mapped_column(YEAR, nullable=False)
    phone_num: Mapped[str | None] = mapped_column(String(15), nullable=True)
    sex: Mapped[Sex] = mapped_column(Enum(Sex), nullable=False)
    faith: Mapped[Faith | None] = mapped_column(Enum(Faith), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    profile_pic: Mapped[str | None] = mapped_column(String(255), nullable=True)
    dob: Mapped[date] = mapped_column(Date, nullable=False)
    pob: Mapped[str] = mapped_column(String(50), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=None)


    #new (for foreignKey)
    major = relationship("Major", back_populates="majors")
    #new (for master)
    class_enrolments = relationship("Class_enrol", back_populates="student")
    attendances = relationship("Attendance", back_populates="student")
    scores = relationship("Score", back_populates="student")

#teacher
class Teacher(Base):
    __tablename__ = "teacher"

    nip = Column(String(255), primary_key=True, nullable=False)
    teacher_name = Column(String(100), nullable=False)
    profile_pic = Column(String(255), nullable=True)
    phone_num = Column(String(15), nullable=True)
    email = Column(String(100), nullable=False, unique=True) # Sudah diperbaiki
    sex = Column(Enum(Sex), nullable=False)
    faith = Column(Enum(Faith), nullable=True)
    address = Column(Text)
    dob = Column(Date, nullable=False)
    pob = Column(String(50), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=None)

    #new (for master)
    teacher_assignments = relationship("Teacher_assignment", back_populates="teacher")
    school_classes = relationship("School_class", back_populates="teacher_homeroom")
    subject_specializations = relationship("Subject_specialization", back_populates="teacher")


from sqlalchemy import Column, Integer, String, ForeignKey, Enum, SmallInteger, CheckConstraint, Time, UniqueConstraint, Text, Date, PrimaryKeyConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.mysql import YEAR
from app.database import Base
import enum



#subject type 
class Subject_type(Base):
    __tablename__ = "subject_type"

    subject_type_id = Column(Integer, primary_key=True, nullable=False, autoincrement=False)
    subject_type_name = Column(String(45), unique=True)

    #new (for master)
    subjects = relationship("Subject", back_populates="subject_type")

#subject category 

class Subject_category(Base):
    __tablename__ = "subject_category"

    id_subject_category = Column(Integer, primary_key=True, nullable=False, autoincrement=False)
    subject_category_name = Column(String(45),unique=True, nullable=False)

    #new (for master)
    subjects = relationship("Subject", back_populates="subject_category")


#subject 
class Subject(Base):
    __tablename__ = "subject"

    subject_id = Column(Integer, primary_key=True, nullable=False, autoincrement=True)
    subject_name = Column(String(100), unique=True,  nullable=False)
    subject_type_id = Column(
        Integer, 
        ForeignKey(
            "subject_type.subject_type_id",
            ondelete="RESTRICT",
            onupdate="CASCADE"
        ),
        nullable=False
    )
    subject_category_id = Column(
        Integer,
        ForeignKey("subject_category.id_subject_category", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )

    #new (for foreignKey)
    subject_type = relationship("Subject_type", back_populates="subjects")
    subject_category = relationship("Subject_category", back_populates="subjects")

    #new (for master)
    teacher_assignments = relationship("Teacher_assignment", back_populates="subject")
    subject_specializations = relationship("Subject_specialization", back_populates="subject")
    subject_requirements = relationship("Subject_requirement", back_populates="subject")



#subject requirment 
class Subject_requirement(Base):
    __tablename__ = "subject_requirement"

    subject_req_id = Column(Integer, primary_key=True, nullable=False, autoincrement=True)
    major_id = Column(
        Integer,
        ForeignKey("major.major_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )
    grade_level_id = Column(
        Integer,
        ForeignKey("grade_level.grade_level_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )
    subject_id = Column(
        Integer,
        ForeignKey("subject.subject_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )
    curriculum_id = Column(
        Integer,
        ForeignKey("curriculum.curriculum_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )
    time_per_week = Column(SmallInteger, nullable=False)
    kkm = Column(SmallInteger, nullable=False, default=75)

    #new (for foreignKey)
    major = relationship("Major", back_populates="subject_requirements")
    grade_level = relationship("Grade_level", back_populates="subject_requirements")
    subject = relationship("Subject", back_populates="subject_requirements")
    curriculum = relationship("Curriculum", back_populates="subject_requirements")

    #new (for master)
    scores = relationship("Score", back_populates="subject_requirement")


    __table_args__ = (
        CheckConstraint("kkm between 0 and 100", name="chk_kkm"),
        CheckConstraint("time_per_week > 0", name="chk_time_per_week"), 
        UniqueConstraint("major_id", "grade_level_id", "subject_id", "curriculum_id", name="uq_subject_requirement"),
    )

#subject speliziation
class Subject_specialization(Base):
    __tablename__ = "subject_specialization"

    nip = Column(
        String(25), 
        ForeignKey("teacher.nip", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )
    subject_id = Column(
        Integer,
        ForeignKey("subject.subject_id", ondelete="RESTRICT", onupdate="CASCADE")
    )

    #new (for foreignKey)
    teacher = relationship("Teacher", back_populates="subject_specializations")
    subject = relationship("Subject", back_populates="subject_specializations")

    __table_args__ = (
        PrimaryKeyConstraint("nip", "subject_id"),
    )
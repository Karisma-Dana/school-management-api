from sqlalchemy import Column, Integer, String, ForeignKey, Enum
from sqlalchemy.orm import relationship
from app.database import Base





#major 
class Major(Base):
    __tablename__ = "major"

    major_id = Column(Integer, primary_key=True, nullable=False, autoincrement=False)
    major_name = Column(String(20), nullable=False, unique=True)

    #new (for master)
    school_classes = relationship("School_class", back_populates="major")
    subject_requirements = relationship("Subject_requirement", back_populates="major")
    majors = relationship("Student", back_populates="major")

#curiculum 
class Curriculum(Base):
    __tablename__ = "curriculum"

    curriculum_id = Column(Integer, primary_key=True, nullable=False, autoincrement=False)
    curriculum_name = Column(String(45), unique=True, nullable=False)

    #new (for foreignKye)
    subject_requirements = relationship("Subject_requirement", back_populates="curriculum")


#grade level
class Grade_level(Base):
    __tablename__ = "grade_level"

    grade_level_id = Column(Integer, primary_key=True, nullable=False, autoincrement=False)
    grade_level = Column(Enum("10","11","12"), unique=True, nullable=False)

    #new(for master)
    school_classes = relationship("School_class", back_populates="grade_level")
    subject_requirements = relationship("Subject_requirement", back_populates="grade_level")

#academic year 
class Academic_year(Base):
    __tablename__ = "academic_year"

    academic_year_id = Column(Integer, primary_key=True, nullable=False, autoincrement=False)
    academic_year = Column(String(9), unique=True, nullable=False)

    #new (for master)
    school_classes = relationship("School_class", back_populates="academic_year")
    scores = relationship("Score", back_populates="academic_year")





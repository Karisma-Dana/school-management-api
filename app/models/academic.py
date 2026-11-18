from sqlalchemy import Column, Integer, String, ForeignKey, Enum
from sqlalchemy.orm import relationship
from app.database import Base



#major 
class Major(Base):
    __tablename__ = "major"

    major_id = Column(Integer, primary_key=True, nullable=False)
    major_name = Column(String(20), nullable=False, unique=True)

#curiculum 
class Curriculum(Base):
    __tablename__ = "curriculum"

    curriculum_id = Column(Integer, primary_key=True, nullable=False)
    curriculum_name = Column(String(45), unique=True, nullable=False)

#grade level
class Grade_level(Base):
    __tablename__ = "grade_level"

    grade_level_id = Column(Integer, primary_key=True, nullable=False)
    grade_level = Column(Enum("10","11","12"), unique=True, nullable=False)

#academic year 
class Academic_year(Base):
    __tablename__ = "academic_year"

    academic_year_id = Column(Integer, primary_key=True, nullable=False)
    academic_year = Column(String(9), unique=True, nullable=False)





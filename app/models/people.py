from sqlalchemy import Column, Integer, String, ForeignKey, Enum, SmallInteger, CheckConstraint, Time, UniqueConstraint, Text
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.mysql import YEAR
from app.database import Base
import enum


class Sex(str, enum.Enum):
    M = "M"
    F = "F"

class Faith(str, enum.Enum):
    Islam = "Islam"
    Kristen = "Kristen"
    Hindu = "Hindu"
    Buddha = "Buddha"
    Konghucu = "Konghucu"

#student 
class Student(Base):
    __tablename__ = "student"

    nis = Column(String(20), primary_key=True, nullable=False)
    student_name = Column(String(100), nullable=False)
    major_id = Column(
        Integer, 
        ForeignKey("major.major_id", ondelete="RESTRICT", onupdate="CASCADE"), 
        nullable=False
    )
    entry_year = Column(YEAR, nullable=False)
    phone_num = Column(String(15), nullable=True)
    sex = Column(Enum(Sex), nullable=False)
    faith = Column(Enum(Faith), nullable=True)
    address = Column(Text)
    



#teacher
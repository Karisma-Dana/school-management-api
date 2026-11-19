from sqlalchemy import Column, Integer, String, ForeignKey, Enum
from sqlalchemy.orm import relationship
from app.database import Base


#room type
class Room_type(Base):
    __tablename__ = "room_type"

    room_type_id = Column(Integer,primary_key=True)
    room_type = Column(String(45), unique=True, nullable=False)
    
    classRoom = relationship("ClassRoom", back_populates="classroom ")


class ClassRoom(Base):
    __tablename__ = "classroom"

    room_id = Column(Integer, primary_key=True, autoincrement=True, nullable=False)
    room_name = Column(String(50), nullable=False, unique=True, )
    room_type_id = Column(
        Integer,
        ForeignKey("room_type.room_type_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )
    
    room_type = relationship("Room_type", back_populates="classroom")
    


#classroom 

#timeslot
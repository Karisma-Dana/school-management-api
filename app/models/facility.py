from sqlalchemy import Column, Integer, String, ForeignKey, SmallInteger, CheckConstraint, Time, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base


#room type
class Room_type(Base):
    __tablename__ = "room_type"

    room_type_id = Column(Integer,primary_key=True)
    room_type = Column(String(45), unique=True, nullable=False)
    
    classRoom = relationship("ClassRoom", back_populates="classroom")

#classroom 
class ClassRoom(Base):
    __tablename__ = "classroom"

    room_id = Column(Integer, primary_key=True, autoincrement=True, nullable=False)
    room_name = Column(String(50), nullable=False, unique=True, )
    room_type_id = Column(
        Integer,
        ForeignKey("room_type.room_type_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )
    capacity = Column(Integer, nullable=False)
    building = Column(String(50), nullable=True)
    floor = Column(SmallInteger, nullable=True)
    
    room_type = relationship("Room_type", back_populates="classroom")

    __table_args__ = (
        CheckConstraint("capacity > 0", name="chk_classroom_capacity")
    )
    

#timeslot
class TimeSlot(Base):
    __tablename__ = "time_slot"

    time_slot_id = Column(String(5), primary_key=True, nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    is_break = Column(SmallInteger(1), nullable=False, default=0)

    __table_args__ = (
        UniqueConstraint("start_time", "end_time", name="uq_time_slot_interval"),
        CheckConstraint("end_time > start_time", name="chk_timeslot_startend")
    )

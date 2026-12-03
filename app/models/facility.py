from sqlalchemy import Column, Integer, String, ForeignKey, SmallInteger, CheckConstraint, Time, UniqueConstraint, Boolean, DateTime
from sqlalchemy.orm import relationship, Mapped, mapped_column
from datetime import date, datetime
from app.database import Base



#room type
class Room_type(Base):
    __tablename__ = "room_type"

    room_type_id = Column(Integer,primary_key=True, autoincrement=False)
    room_type = Column(String(45), unique=True, nullable=False)

    #new (for master)
    classrooms = relationship("ClassRoom", back_populates="room_type")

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
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=None)

    capacity = Column(Integer, nullable=False)
    building = Column(String(50), nullable=True)
    floor = Column(SmallInteger, nullable=True)

    #new (for foreignKey)
    room_type = relationship("Room_type", back_populates="classrooms")

    #new (for master)
    school_classes = relationship("School_class", back_populates="classroom")

    __table_args__ = (
        CheckConstraint("capacity > 0", name="chk_classroom_capacity"),
    )
    

#timeslot
class TimeSlot(Base):
    __tablename__ = "time_slot"

    time_slot_id = Column(String(5), primary_key=True, nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    is_break = Column(Boolean, nullable=False, default=0)

    __table_args__ = (
        UniqueConstraint("start_time", "end_time", name="uq_time_slot_interval"),
        CheckConstraint("end_time > start_time", name="chk_timeslot_startend"),
    )

    #new (for master)
    timetables = relationship("Class_TimeTable", back_populates="time_slot")

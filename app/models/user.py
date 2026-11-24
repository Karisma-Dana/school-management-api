from sqlalchemy import Column, Integer, String, Enum, Boolean, ForeignKey
from app.database import Base


class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(Enum("admin", "teacher", "student", name="user_role"), nullable=False)
    nis = Column(String(20), ForeignKey("student.nis", ondelete="CASCADE", onupdate="CASCADE"), unique=True, nullable=True)
    nip = Column(String(25), ForeignKey("teacher.nip", ondelete="CASCADE", onupdate="CASCADE"), unique=True, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
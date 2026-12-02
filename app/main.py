from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.database import get_db
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.routes import auth, student, teacher, general, admin
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.services import auto_mark_alpa, SCHOOL_TZ

scheduler = BackgroundScheduler(timezone=SCHOOL_TZ)

@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler.add_job(
        auto_mark_alpa,
        trigger=CronTrigger(day_of_week="mon-fri", hour=8, minute=31, timezone=SCHOOL_TZ),
        id="auto_mark_alpa",
        replace_existing=True,
    )
    scheduler.start()
    yield
    scheduler.shutdown()

app = FastAPI(
    title="school app",
    version="1.0.0",
    lifespan=lifespan
)
# "http://100.108.48.61:5173",
#         "http://100.108.48.61:3000",
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(student.router)
app.include_router(teacher.router)
app.include_router(general.router)
app.include_router(admin.router)



@app.get("/")
def root_check():
    return {"message": "Selamat datang di Todo List API! Buka /docs untuk dokumentasi Interaktif."}

@app.get("/health-db")
def check_database_connection(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "success", "message": "Database MySQL berhasil terhubung!"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gagal terhubung ke database: {str(e)}")
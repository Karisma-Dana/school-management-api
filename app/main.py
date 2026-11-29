from fastapi import FastAPI, Depends, HTTPException
from app.database import get_db
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.routes import auth, student



app = FastAPI(
    title="school app",
    version="1.0.0"
)

app.include_router(auth.router)
app.include_router(student.router)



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
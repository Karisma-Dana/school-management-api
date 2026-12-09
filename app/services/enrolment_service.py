from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session




MAX_IPA_CLASS = 4
MAX_IPS_CLASS = 3
MAX_BAHASA_CLASS = 3



# def reset_target_academic_year_data(db: Session, target_academic_year_id:int) -> None:




def run_annual_enrolment_and_promotion(
    db: Session,
    prev_academic_year_id: int | None,
    target_academic_year_id: int,
    entry_year: int,
    capacity: int = 25,
    max_classes_ipa: int = MAX_IPA_CLASS,
    max_classes_ips: int = MAX_IPS_CLASS,
    max_classes_bhs: int = MAX_BAHASA_CLASS,
) -> dict:
    """
    Menjalankan proses kenaikan kelas (SP 1) dan penempatan siswa baru kelas 10
    (SP 2: sp_enroll_new_grade10) dalam satu transaksi database.
    """
    try:
        promotion_summary = {
            "total_graduated": 0,
            "promoted_classes_created": 0,
            "total_students_promoted": 0,
            "skipped_reason": None,
        }

        # 1. Jalankan SP Kenaikan Kelas jika ada tahun ajaran sebelumnya & sudah ada kelasnya
        if prev_academic_year_id is not None:
            has_old_classes = db.execute(
                text("SELECT 1 FROM `class` WHERE academic_year_id = :prev_id LIMIT 1"),
                {"prev_id": prev_academic_year_id},
            ).first()

            if has_old_classes:
                promo_result = db.execute(
                    text("CALL sp_promote_existing_students(:prev_year_id, :target_year_id)"),
                    {
                        "prev_year_id": prev_academic_year_id,
                        "target_year_id": target_academic_year_id,
                    },
                )
                promo_row = promo_result.mappings().first()
                if promo_row:
                    promotion_summary.update(dict(promo_row))
                promo_result.close()
            else:
                promotion_summary["skipped_reason"] = (
                    f"Tidak ada kelas pada academic_year_id={prev_academic_year_id} (kondisi perdana)."
                )
        else:
            promotion_summary["skipped_reason"] = "Tidak ada tahun ajaran sebelumnya (kondisi perdana)."

        # 2. Jalankan SP Penempatan Siswa Baru ke Kelas 10 (6 parameter)
        new_student_result = db.execute(
            text(
                "CALL sp_enroll_new_grade10("
                ":target_year_id, "
                ":entry_year, "
                ":capacity, "
                ":max_classes_ipa, "
                ":max_classes_ips, "
                ":max_classes_bhs"
                ")"
            ),
            {
                "target_year_id": target_academic_year_id,
                "entry_year": entry_year,
                "capacity": capacity,
                "max_classes_ipa": max_classes_ipa,
                "max_classes_ips": max_classes_ips,
                "max_classes_bhs": max_classes_bhs,
            },
        )
        new_student_row = new_student_result.mappings().first()
        new_students_summary = dict(new_student_row) if new_student_row else {}
        new_student_result.close()

        db.commit()

        return {
            "message": "Proses kenaikan kelas dan penempatan siswa baru kelas 10 berhasil.",
            "prev_academic_year_id": prev_academic_year_id,
            "target_academic_year_id": target_academic_year_id,
            "promotion": promotion_summary,
            "new_student_enrolment": new_students_summary,
        }

    except SQLAlchemyError as exc:
        db.rollback()
        orig_msg = getattr(getattr(exc, "orig", None), "args", [str(exc)])[-1]
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Gagal menjalankan proses kelas: {orig_msg}",
        )
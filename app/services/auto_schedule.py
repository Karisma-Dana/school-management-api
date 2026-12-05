import random
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

# Sesuaikan path & nama model dengan proyekmu
from app.core import *
from app.models import *


def auto_map_teacher_assignments(
    db: Session,
    academic_year_id: int | None = None,
    curriculum_id: int = 1,
    default_max_weekly_hours: int = 24,
) -> dict:

    
    # 1. Tentukan tahun ajaran target
    if academic_year_id is None:
        current_ay_str = get_current_academic_year()
        ay_obj = (
            db.query(Academic_year)
            .filter(Academic_year.academic_year == current_ay_str)
            .first()
        )
        if not ay_obj:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Tahun ajaran aktif ({current_ay_str}) tidak ditemukan di database.",
            )
        academic_year_id = int(ay_obj.academic_year_id)

    else:
        ay_obj = (
            db.query(Academic_year)
            .filter(Academic_year.academic_year_id == academic_year_id)
            .first()
        )
        if not ay_obj:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Academic year ID {academic_year_id} tidak ditemukan.",
            )

    # 2. Ambil seluruh kelas pada tahun ajaran tersebut
    classes = (
        db.query(School_class)
        .filter(School_class.academic_year_id == academic_year_id)
        .order_by(
            School_class.grade_level_id.asc(),
            School_class.major_id.asc(),
            School_class.class_id.asc(),
        )
        .all()
    )
    if not classes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Belum ada kelas yang terbentuk pada tahun ajaran ini.",
        )

    class_map = {int(c.class_id): c for c in classes}
    class_ids = list(class_map.keys())

    # 3. Ambil kebutuhan mata pelajaran (subject_requirement)
    cur_col = getattr(
        Subject_requirement,
        "curriculum_id",
        getattr(Subject_requirement, "curriculum_id", None),
    )
    req_rows = (
        db.query(Subject_requirement)
        .filter(cur_col == curriculum_id)
        .all()
    )
    req_by_major_grade: dict[tuple[int, int], list[tuple[int, int]]] = {}
    jp_lookup: dict[tuple[int, int, int], int] = {}

    for r in req_rows:
        key = (int(r.major_id), int(r.grade_level_id))
        s_id = int(r.subject_id)
        jp = int(r.time_per_week)
        req_by_major_grade.setdefault(key, []).append((s_id, jp))
        jp_lookup[(int(r.major_id), int(r.grade_level_id), s_id)] = jp

    # 4. Ambil guru aktif & spesialisasinya
    active_teachers = (
        db.query(Teacher)
        .filter(Teacher.deleted_at.is_(None))
        .all()
    )
    teacher_info: dict[str, dict] = {}
    for t in active_teachers:
        raw_max = getattr(t, "max_weekly_hours", None)
        teacher_info[t.nip] = {
            "nip": t.nip,
            "teacher_name": t.teacher_name,
            "max_hours": int(raw_max) if raw_max is not None else default_max_weekly_hours,
            "current_hours": 0,
            "subjects": set(),
        }

    spec_rows = (
        db.query(Subject_specialization)
        .join(Teacher, Subject_specialization.nip == Teacher.nip)
        .filter(Teacher.deleted_at.is_(None))
        .all()
    )
    teachers_by_subject: dict[int, list[str]] = {}
    for sp in spec_rows:
        s_id = int(sp.subject_id)
        if sp.nip in teacher_info:
            teacher_info[sp.nip]["subjects"].add(s_id)
            teachers_by_subject.setdefault(s_id, []).append(sp.nip)

    # 5. Cek assignment yang sudah ada agar idempoten & catat guru pengajar per kelas
    existing_rows = (
        db.query(Teacher_assignment)
        .filter(Teacher_assignment.class_id.in_(class_ids))
        .all()
    )
    already_assigned_pairs: set[tuple[int, int]] = set()
    teachers_teaching_in_class: dict[int, set[str]] = {c_id: set() for c_id in class_ids}

    for row in existing_rows:
        c_id = int(row.class_id)
        s_id = int(row.subject_id)
        already_assigned_pairs.add((c_id, s_id))
        teachers_teaching_in_class[c_id].add(row.nip)

        cls_obj = class_map.get(c_id)
        if cls_obj and row.nip in teacher_info:
            jp = jp_lookup.get(
                (int(cls_obj.major_id), int(cls_obj.grade_level_id), s_id),
                0,
            )
            teacher_info[row.nip]["current_hours"] += jp

    # 6. Susun daftar tugas (class_id, subject_id, jp) yang belum punya guru
    subject_names = {int(s.subject_id): s.subject_name for s in db.query(Subject).all()}
    pending_tasks: list[dict] = []

    for cls in classes:
        c_id = int(cls.class_id)
        m_id = int(cls.major_id)
        g_id = int(cls.grade_level_id)

        for s_id, jp in req_by_major_grade.get((m_id, g_id), []):
            if (c_id, s_id) in already_assigned_pairs:
                continue
            eligible_nips = teachers_by_subject.get(s_id, [])
            pending_tasks.append({
                "class_id": c_id,
                "class_name": cls.class_name,
                "subject_id": s_id,
                "subject_name": subject_names.get(s_id, f"Subject {s_id}"),
                "jp": jp,
                "eligible_count": len(eligible_nips),
            })

    # Urutkan: mapel dengan kandidat guru paling sedikit dulu, lalu JP terbesar dulu
    pending_tasks.sort(key=lambda t: (t["eligible_count"], -t["jp"], t["class_id"]))

    # 7. Alokasikan guru berdasarkan spesialisasi & pemerataan jam
    new_assignments: list[Teacher_assignment] = []
    created_summary: list[dict] = []
    unassigned_tasks: list[dict] = []

    for task in pending_tasks:
        s_id = task["subject_id"]
        jp = task["jp"]

        candidates = [
            teacher_info[nip]
            for nip in teachers_by_subject.get(s_id, [])
            if teacher_info[nip]["current_hours"] + jp <= teacher_info[nip]["max_hours"]
        ]

        if not candidates:
            unassigned_tasks.append({
                "class_id": task["class_id"],
                "class_name": task["class_name"],
                "subject_id": s_id,
                "subject_name": task["subject_name"],
                "required_jp": jp,
                "reason": "Tidak ada guru dengan spesialisasi ini yang memiliki sisa jam cukup.",
            })
            continue

        # Pilih guru: spesialis tunggal dulu, lalu beban jam paling rendah
        # Tambahkan random.random() sebagai tie-breaker agar sebaran antar kelas lebih bervariasi
        candidates.sort(
            key=lambda g: (
                len(g["subjects"]),
                g["current_hours"],
                random.random(),
            )
        )

        chosen = candidates[0]
        chosen["current_hours"] += jp
        teachers_teaching_in_class[task["class_id"]].add(chosen["nip"])

        new_assignments.append(
            Teacher_assignment(
                nip=chosen["nip"],
                subject_id=s_id,
                class_id=task["class_id"],
            )
        )
        created_summary.append({
            "class_id": task["class_id"],
            "class_name": task["class_name"],
            "subject_id": s_id,
            "subject_name": task["subject_name"],
            "nip": chosen["nip"],
            "teacher_name": chosen["teacher_name"],
            "weekly_hours": jp,
        })

    if new_assignments:
        db.add_all(new_assignments)
        db.flush()

    # 8. Pilih wali kelas secara acak dari guru yang mengajar >= 1 JP di kelas tersebut
    #    (hanya untuk kelas yang homeroom_teacher-nya masih NULL)
    assigned_homerooms: set[str] = {
        cls.homeroom_teacher
        for cls in classes
        if cls.homeroom_teacher is not None
    }
    homeroom_summary: list[dict] = []

    # Urutkan kelas dari yang jumlah guru pengajarnya paling sedikit agar tidak kehabisan kandidat unik
    classes_needing_homeroom = [
        cls for cls in classes if cls.homeroom_teacher is None
    ]
    classes_needing_homeroom.sort(
        key=lambda c: len(teachers_teaching_in_class.get(int(c.class_id), set()))
    )

    for cls in classes_needing_homeroom:
        c_id = int(cls.class_id)
        class_teacher_nips = list(teachers_teaching_in_class.get(c_id, set()))

        if not class_teacher_nips:
            homeroom_summary.append({
                "class_id": c_id,
                "class_name": cls.class_name,
                "homeroom_nip": None,
                "homeroom_name": None,
                "note": "Belum ada guru yang mengajar di kelas ini.",
            })
            continue

        # Utamakan guru yang mengajar di kelas ini DAN belum menjadi wali kelas di kelas lain
        unique_candidates = [
            nip for nip in class_teacher_nips if nip not in assigned_homerooms
        ]
        pool = unique_candidates if unique_candidates else class_teacher_nips

        selected_nip = random.choice(pool)
        cls.homeroom_teacher = selected_nip
        assigned_homerooms.add(selected_nip)

        homeroom_summary.append({
            "class_id": c_id,
            "class_name": cls.class_name,
            "homeroom_nip": selected_nip,
            "homeroom_name": teacher_info.get(selected_nip, {}).get("teacher_name"),
        })

    db.commit()

    # 9. Rekap beban mengajar akhir setiap guru
    workload_summary = sorted(
        [
            {
                "nip": g["nip"],
                "teacher_name": g["teacher_name"],
                "assigned_weekly_hours": g["current_hours"],
                "max_weekly_hours": g["max_hours"],
            }
            for g in teacher_info.values()
            if g["current_hours"] > 0
        ],
        key=lambda x: (-x["assigned_weekly_hours"], x["nip"]),
    )

    return {
        "academic_year": ay_obj.academic_year,
        "total_classes_processed": len(classes),
        "already_assigned_count": len(already_assigned_pairs),
        "newly_assigned_count": len(created_summary),
        "unassigned_count": len(unassigned_tasks),
        "unassigned_tasks": unassigned_tasks,
        "homeroom_assignments": homeroom_summary,
        "teacher_workloads": workload_summary,
        "assignments": created_summary,
    }


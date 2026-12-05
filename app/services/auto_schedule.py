import random
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from collections import defaultdict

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



import pulp

DAYS = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat"]


def _resolve_required_room_type(subject: Subject) -> int:
    """
    Menentukan room_type_id yang dibutuhkan mata pelajaran:
    1 = Ruang Kelas Reguler, 2..7 = Ruangan Khusus / Laboratorium / Lapangan.
    """
    explicit_rt = getattr(subject, "required_room_type_id", None)
    if explicit_rt is not None:
        return int(explicit_rt)

    if int(subject.subject_type_id) == 1:
        return 1

    name = subject.subject_name.lower()
    if "fisika" in name:
        return 2
    if "biologi" in name:
        return 3
    if "kimia" in name:
        return 4
    if "komputer" in name or "informatika" in name or "tik" in name:
        return 5
    if "bahasa" in name or "sastra" in name:
        return 6
    if "jasmani" in name or "olahraga" in name or "pjok" in name:
        return 7

    return 1


def _build_consecutive_slot_blocks(
    slots: list[TimeSlot],
) -> tuple[list[str], dict[int, list[list[str]]]]:
    """
    Mengelompokkan time_slot aktif (is_break == False) menjadi blok 1, 2, dan 3 JP
    yang berurutan secara waktu tanpa terpotong jam istirahat.
    """
    ordered = sorted(slots, key=lambda s: s.start_time)
    active_slot_ids: list[str] = []

    segments: list[list[str]] = []
    current_seg: list[str] = []
    for s in ordered:
        if bool(s.is_break):
            if current_seg:
                segments.append(current_seg)
                current_seg = []
        else:
            active_slot_ids.append(s.time_slot_id)
            current_seg.append(s.time_slot_id)
    if current_seg:
        segments.append(current_seg)

    blocks_by_len: dict[int, list[list[str]]] = {1: [], 2: [], 3: []}
    for seg in segments:
        for length in (1, 2, 3):
            for i in range(len(seg) - length + 1):
                blocks_by_len[length].append(seg[i : i + length])

    return active_slot_ids, blocks_by_len


def _split_jp_into_sessions(total_jp: int, is_special_room: bool) -> list[int]:
    """
    Memecah kebutuhan JP mingguan menjadi blok sesi pertemuan.
    """
    if is_special_room and total_jp == 3:
        return [3]

    sessions: list[int] = []
    remaining = total_jp
    while remaining > 0:
        if remaining >= 2:
            sessions.append(2)
            remaining -= 2
        else:
            sessions.append(1)
            remaining -= 1
    return sessions


def auto_generate_timetable(
    db: Session,
    academic_year_id: int | None = None,
    curriculum_id: int | None = None,
    overwrite_existing: bool = False,
) -> dict:
    # 1. Validasi Tahun Ajaran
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
                detail=f"Tahun ajaran aktif ({current_ay_str}) tidak ditemukan.",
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

    # 2. Ambil seluruh kelas & assignment guru pada tahun ajaran target
    classes = (
        db.query(School_class)
        .filter(School_class.academic_year_id == academic_year_id)
        .all()
    )
    if not classes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Belum ada kelas pada tahun ajaran ini.",
        )

    class_map = {int(c.class_id): c for c in classes}
    class_ids = list(class_map.keys())

    assignments = (
        db.query(Teacher_assignment)
        .filter(Teacher_assignment.class_id.in_(class_ids))
        .all()
    )
    if not assignments:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Belum ada data teacher_assignment.",
        )

    # 3. Bersihkan jadwal lama jika overwrite_existing=True
    if overwrite_existing:
        db.query(Class_TimeTable).delete(synchronize_session=False)
        db.flush()

    # 4. Muat master slots, rooms, subjects, dan subject_requirement
    all_slots = db.query(TimeSlot).all()
    active_slot_ids, blocks_by_len = _build_consecutive_slot_blocks(all_slots)
    if not active_slot_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Data time_slot aktif (is_break = 0) masih kosong.",
        )

    rooms = db.query(ClassRoom).all()
    rooms_by_type: dict[int, list[int]] = defaultdict(list)
    for r in rooms:
        rooms_by_type[int(r.room_type_id)].append(int(r.room_id))

    subjects_map = {int(s.subject_id): s for s in db.query(Subject).all()}

    if curriculum_id is not None:
        req_rows = (
            db.query(Subject_requirement)
            .filter(Subject_requirement.curriculum_id == curriculum_id)
            .all()
        )
    else:
        latest_cur_subq = (
            db.query(
                Subject_requirement.major_id,
                Subject_requirement.grade_level_id,
                func.max(Subject_requirement.curriculum_id).label("max_cur_id"),
            )
            .group_by(
                Subject_requirement.major_id,
                Subject_requirement.grade_level_id,
            )
            .subquery()
        )
        req_rows = (
            db.query(Subject_requirement)
            .join(
                latest_cur_subq,
                (Subject_requirement.major_id == latest_cur_subq.c.major_id)
                & (Subject_requirement.grade_level_id == latest_cur_subq.c.grade_level_id)
                & (Subject_requirement.curriculum_id == latest_cur_subq.c.max_cur_id),
            )
            .all()
        )

    jp_lookup: dict[tuple[int, int, int], int] = {
        (int(r.major_id), int(r.grade_level_id), int(r.subject_id)): int(r.time_per_week)
        for r in req_rows
    }

    # 5. Susun daftar sesi pertemuan per kelas dan validasi kelengkapan data
    assignments_by_class: dict[int, list[Teacher_assignment]] = defaultdict(list)
    for ta in assignments:
        assignments_by_class[int(ta.class_id)].append(ta)

    missing_class_info: list[str] = []
    sessions_list: list[dict] = []

    for c_id, cls_obj in class_map.items():
        cls_tas = assignments_by_class.get(c_id, [])
        if not cls_tas:
            missing_class_info.append(f"{cls_obj.class_name}: belum ada teacher_assignment")
            continue

        class_total_jp = 0
        for ta in cls_tas:
            s_id = int(ta.subject_id)
            subj_obj = subjects_map.get(s_id)
            if not subj_obj:
                continue

            total_jp = jp_lookup.get(
                (int(cls_obj.major_id), int(cls_obj.grade_level_id), s_id),
                0,
            )
            if total_jp <= 0:
                continue

            class_total_jp += total_jp
            req_rt = _resolve_required_room_type(subj_obj)
            candidate_rooms = rooms_by_type.get(req_rt, []) if req_rt > 1 else []
            uses_special_room = len(candidate_rooms) > 0

            if not uses_special_room:
                if cls_obj.default_room_id is None:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Kelas {cls_obj.class_name} belum memiliki default_room_id.",
                    )
                room_ids = [int(cls_obj.default_room_id)]
            else:
                room_ids = candidate_rooms

            for b_len in _split_jp_into_sessions(total_jp, uses_special_room):
                sessions_list.append({
                    "session_id": len(sessions_list),
                    "nip": ta.nip,
                    "subject_id": s_id,
                    "subject_name": subj_obj.subject_name,
                    "class_id": c_id,
                    "class_name": cls_obj.class_name,
                    "block_len": b_len,
                    "room_ids": room_ids,
                })

        if class_total_jp == 0:
            missing_class_info.append(
                f"{cls_obj.class_name}: tagihan JP = 0 (grade_level_id={cls_obj.grade_level_id}, major_id={cls_obj.major_id})"
            )

    if missing_class_info:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Sebagian kelas belum memiliki data assignment/requirement yang lengkap.",
                "incomplete_classes": missing_class_info,
            },
        )

    # 6. Bangun Model ILP (PuLP 2.x)
    prob = pulp.LpProblem("School_Timetable_Solver", pulp.LpMinimize)

    x_vars: dict[tuple[int, str, int, int], pulp.LpVariable] = {}
    session_choices: dict[int, list[tuple[str, int, int, list[str]]]] = defaultdict(list)

    class_slot_vars: dict[tuple[int, str, str], list[pulp.LpVariable]] = defaultdict(list)
    teacher_slot_vars: dict[tuple[str, str, str], list[pulp.LpVariable]] = defaultdict(list)
    room_slot_vars: dict[tuple[int, str, str], list[pulp.LpVariable]] = defaultdict(list)
    class_subj_day_vars: dict[tuple[int, int, str], list[pulp.LpVariable]] = defaultdict(list)

    for sess in sessions_list:
        sid = sess["session_id"]
        b_len = sess["block_len"]
        valid_blocks = blocks_by_len.get(b_len, [])
        if not valid_blocks:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Tidak ada blok waktu berurutan sepanjang {b_len} JP di time_slot.",
            )

        for day in DAYS:
            for b_idx, slot_group in enumerate(valid_blocks):
                for r_id in sess["room_ids"]:
                    var = pulp.LpVariable(
                        f"x_{sid}_{day}_{b_idx}_{r_id}",
                        lowBound=0,
                        upBound=1,
                        cat=pulp.LpBinary,
                    )
                    x_vars[(sid, day, b_idx, r_id)] = var
                    session_choices[sid].append((day, b_idx, r_id, slot_group))

                    class_subj_day_vars[(sess["class_id"], sess["subject_id"], day)].append(var)
                    for sl in slot_group:
                        class_slot_vars[(sess["class_id"], day, sl)].append(var)
                        teacher_slot_vars[(sess["nip"], day, sl)].append(var)
                        room_slot_vars[(r_id, day, sl)].append(var)

    # Kendala A: Setiap sesi pertemuan ditempatkan tepat 1 kali
    for sess in sessions_list:
        sid = sess["session_id"]
        prob += (
            pulp.lpSum(
                x_vars[(sid, day, b_idx, r_id)]
                for (day, b_idx, r_id, _) in session_choices[sid]
            )
            == 1
        )

    # Kendala B: Satu kelas maksimal 1 pelajaran per (hari, jam)
    for vars_list in class_slot_vars.values():
        if len(vars_list) > 1:
            prob += pulp.lpSum(vars_list) <= 1

    # Kendala C: Satu guru maksimal 1 kelas per (hari, jam)
    for vars_list in teacher_slot_vars.values():
        if len(vars_list) > 1:
            prob += pulp.lpSum(vars_list) <= 1

    # Kendala D: Satu ruangan maksimal 1 kelas per (hari, jam)
    for vars_list in room_slot_vars.values():
        if len(vars_list) > 1:
            prob += pulp.lpSum(vars_list) <= 1

    # Kendala E (Soft): Hindari penumpukan mata pelajaran yang sama pada hari yang sama
    overflow_penalties = []
    for key, vars_list in class_subj_day_vars.items():
        if len(vars_list) > 1:
            slack = pulp.LpVariable(
                f"over_{key[0]}_{key[1]}_{key[2]}",
                lowBound=0,
                cat=pulp.LpContinuous,
            )
            prob += pulp.lpSum(vars_list) <= 1 + slack
            overflow_penalties.append(slack)

    prob += pulp.lpSum(overflow_penalties)

    # 7. Jalankan CBC Solver
    solver = pulp.PULP_CBC_CMD(msg=False, timeLimit=30)
    solve_status = prob.solve(solver)

    first_var_val = None
    for sid in session_choices:
        if session_choices[sid]:
            day, b_idx, r_id, _ = session_choices[sid][0]
            first_var_val = pulp.value(x_vars[(sid, day, b_idx, r_id)])
            break

    if pulp.LpStatus[solve_status] not in ("Optimal", "Not Solved") or first_var_val is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Solver tidak menemukan jadwal yang feasible (status: {pulp.LpStatus[solve_status]}). "
                "Periksa kapasitas jam guru, jumlah slot hari Senin-Jumat, atau jumlah ruangan khusus."
            ),
        )

    # 8. Simpan hasil penjadwalan ke class_timetable
    new_orm_objects: list[Class_TimeTable] = []
    for sess in sessions_list:
        sid = sess["session_id"]
        for day, b_idx, r_id, slot_group in session_choices[sid]:
            val = pulp.value(x_vars[(sid, day, b_idx, r_id)])
            if val is not None and round(val) == 1:
                for sl in slot_group:
                    new_orm_objects.append(
                        Class_TimeTable(
                            nip=sess["nip"],
                            subject_id=sess["subject_id"],
                            class_id=sess["class_id"],
                            room_id=r_id,
                            day=day,
                            time_slot_id=sl,
                        )
                    )
                break

    if new_orm_objects:
        db.add_all(new_orm_objects)

    db.commit()

    return {
        "academic_year": ay_obj.academic_year,
        "total_classes": len(classes),
        "newly_scheduled_slots": len(new_orm_objects),
        "unscheduled_count": 0,
        "unscheduled_details": [],
    }
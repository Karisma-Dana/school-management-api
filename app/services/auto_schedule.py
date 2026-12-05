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


DAYS = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat"]


def _resolve_required_room_type(subject: Subject) -> int:
    """
    Menentukan room_type_id yang dibutuhkan mata pelajaran:
    1 = Ruang Kelas Reguler, 2 = Lab Fisika, 3 = Lab Biologi,
    4 = Lab Kimia, 5 = Lab Komputer, 6 = Lab Bahasa, 7 = Lapangan Olahraga.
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


def _build_consecutive_slot_blocks(slots: list[TimeSlot]) -> dict[int, list[list[str]]]:
    """
    Mengelompokkan time_slot aktif (is_break == False) menjadi blok 1 JP dan 2 JP
    yang berurutan secara waktu tanpa melompati jam istirahat.
    Segmen harian: Pagi [A, B, C, D], Siang [F, G], Sore [I, J].
    """
    ordered = sorted(slots, key=lambda s: s.start_time)

    segments: list[list[str]] = []
    current_seg: list[str] = []
    for s in ordered:
        if bool(s.is_break):
            if current_seg:
                segments.append(current_seg)
                current_seg = []
        else:
            current_seg.append(s.time_slot_id)
    if current_seg:
        segments.append(current_seg)

    blocks_by_len: dict[int, list[list[str]]] = {1: [], 2: []}
    for seg in segments:
        for length in (1, 2):
            for i in range(len(seg) - length + 1):
                blocks_by_len[length].append(seg[i : i + length])

    return blocks_by_len


def _split_jp_into_sessions(total_jp: int) -> list[int]:
    """
    Memecah kebutuhan JP mingguan agar pas mengisi segmen (4 JP, 2 JP, 2 JP):
    4 JP -> [2, 2], 3 JP -> [2, 1], 2 JP -> [2].
    """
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
    curriculum_id: int = 1,
    overwrite_existing: bool = False,
    max_attempts: int = 15,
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
            detail="Belum ada data teacher_assignment. Jalankan pemetaan guru terlebih dahulu.",
        )

    # 3. Tangani jadwal lama
    if overwrite_existing:
        (
            db.query(Class_TimeTable)
            .filter(Class_TimeTable.class_id.in_(class_ids))
            .delete(synchronize_session=False)
        )
        db.flush()
        existing_timetables = []
    else:
        existing_timetables = (
            db.query(Class_TimeTable)
            .filter(Class_TimeTable.class_id.in_(class_ids))
            .all()
        )

    # 4. Muat master time_slot, classroom, subject, teacher, dan subject_requirement
    all_slots = db.query(TimeSlot).all()
    blocks_by_len = _build_consecutive_slot_blocks(all_slots)
    if not blocks_by_len[1]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Data time_slot aktif (is_break = 0) masih kosong.",
        )

    rooms = db.query(ClassRoom).all()
    rooms_by_type: dict[int, list[ClassRoom]] = defaultdict(list)
    for r in rooms:
        rooms_by_type[int(r.room_type_id)].append(r)

    subjects_map = {int(s.subject_id): s for s in db.query(Subject).all()}
    teachers_map = {t.nip: t.teacher_name for t in db.query(Teacher).all()}

    cur_col = getattr(
        Subject_requirement,
        "curiculum_id",
        getattr(Subject_requirement, "curriculum_id", None),
    )
    req_rows = (
        db.query(Subject_requirement)
        .filter(cur_col == curriculum_id)
        .all()
    )
    jp_lookup: dict[tuple[int, int, int], int] = {
        (int(r.major_id), int(r.grade_level_id), int(r.subject_id)): int(r.time_per_week)
        for r in req_rows
    }

    # 5. Siapkan kondisi awal pelacak bentrok dari jadwal yang sudah ada (jika tidak overwrite)
    base_busy_class: set[tuple[int, str, str]] = set()
    base_busy_teacher: set[tuple[str, str, str]] = set()
    base_busy_room: set[tuple[int, str, str]] = set()
    base_class_daily_load: dict[tuple[int, str], int] = defaultdict(int)
    base_class_subject_days: dict[tuple[int, int], set[str]] = defaultdict(set)
    scheduled_jp_per_assignment: dict[tuple[str, int, int], int] = defaultdict(int)

    for row in existing_timetables:
        c_id = int(row.class_id)
        s_id = int(row.subject_id)
        r_id = int(row.room_id)
        base_busy_class.add((c_id, row.day, row.time_slot_id))
        base_busy_teacher.add((row.nip, row.day, row.time_slot_id))
        base_busy_room.add((r_id, row.day, row.time_slot_id))
        base_class_daily_load[(c_id, row.day)] += 1
        base_class_subject_days[(c_id, s_id)].add(row.day)
        scheduled_jp_per_assignment[(row.nip, s_id, c_id)] += 1

    # 6. Susun daftar blok sesi yang harus dijadwalkan
    teacher_total_load: dict[str, int] = defaultdict(int)
    base_tasks: list[dict] = []

    for ta in assignments:
        c_id = int(ta.class_id)
        s_id = int(ta.subject_id)
        cls_obj = class_map[c_id]
        subj_obj = subjects_map.get(s_id)
        if not subj_obj:
            continue

        total_jp = jp_lookup.get(
            (int(cls_obj.major_id), int(cls_obj.grade_level_id), s_id),
            0,
        )
        already_jp = scheduled_jp_per_assignment.get((ta.nip, s_id, c_id), 0)
        remaining_jp = total_jp - already_jp
        if remaining_jp <= 0:
            continue

        req_rt = _resolve_required_room_type(subj_obj)
        candidate_rooms = rooms_by_type.get(req_rt, []) if req_rt > 1 else []
        uses_shared_special_room = len(candidate_rooms) > 0

        if not uses_shared_special_room:
            if cls_obj.default_room_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Kelas {cls_obj.class_name} belum memiliki default_room_id.",
                )
            candidate_room_ids = [int(cls_obj.default_room_id)]
        else:
            candidate_room_ids = [int(r.room_id) for r in candidate_rooms]

        teacher_total_load[ta.nip] += remaining_jp
        sessions = _split_jp_into_sessions(remaining_jp)

        for block_len in sessions:
            base_tasks.append({
                "nip": ta.nip,
                "subject_id": s_id,
                "subject_name": subj_obj.subject_name,
                "class_id": c_id,
                "class_name": cls_obj.class_name,
                "block_len": block_len,
                "uses_special_room": uses_shared_special_room,
                "room_scarcity": len(candidate_room_ids) if uses_shared_special_room else 999,
                "candidate_room_ids": candidate_room_ids,
            })

    # 7. Jalankan hingga max_attempts di memori dan ambil hasil dengan sisa slot terkecil (target = 0)
    best_entries: list[tuple[str, int, int, int, str, str]] = []
    best_unscheduled: list[dict] | None = None

    for _ in range(max_attempts):
        busy_class = set(base_busy_class)
        busy_teacher = set(base_busy_teacher)
        busy_room = set(base_busy_room)
        class_daily_load = defaultdict(int, base_class_daily_load)
        class_subject_days = defaultdict(
            set, {k: set(v) for k, v in base_class_subject_days.items()}
        )

        tasks = list(base_tasks)
        tasks.sort(
            key=lambda t: (
                0 if t["uses_special_room"] else 1,
                t["room_scarcity"],
                -t["block_len"],
                -teacher_total_load[t["nip"]],
                random.random(),
            )
        )

        attempt_entries: list[tuple[str, int, int, int, str, str]] = []
        attempt_unscheduled: list[dict] = []

        def try_place_block(
            task: dict,
            length: int,
            allow_same_day_repeat: bool,
        ) -> bool:
            c_id = task["class_id"]
            s_id = task["subject_id"]
            nip = task["nip"]

            ordered_days = sorted(
                DAYS,
                key=lambda d: (class_daily_load[(c_id, d)], random.random()),
            )
            slot_candidates = list(blocks_by_len.get(length, []))
            random.shuffle(slot_candidates)

            for day in ordered_days:
                if not allow_same_day_repeat and day in class_subject_days[(c_id, s_id)]:
                    continue

                for slot_group in slot_candidates:
                    if any((c_id, day, sl) in busy_class for sl in slot_group):
                        continue
                    if any((nip, day, sl) in busy_teacher for sl in slot_group):
                        continue

                    chosen_room_id: int | None = None
                    room_pool = list(task["candidate_room_ids"])
                    if len(room_pool) > 1:
                        random.shuffle(room_pool)

                    for r_id in room_pool:
                        if all((r_id, day, sl) not in busy_room for sl in slot_group):
                            chosen_room_id = r_id
                            break

                    if chosen_room_id is None:
                        continue

                    for sl in slot_group:
                        busy_class.add((c_id, day, sl))
                        busy_teacher.add((nip, day, sl))
                        busy_room.add((chosen_room_id, day, sl))
                        attempt_entries.append(
                            (nip, s_id, c_id, chosen_room_id, day, sl)
                        )

                    class_daily_load[(c_id, day)] += length
                    class_subject_days[(c_id, s_id)].add(day)
                    return True

            return False

        for task in tasks:
            b_len = task["block_len"]

            placed = try_place_block(task, b_len, allow_same_day_repeat=False)
            if not placed:
                placed = try_place_block(task, b_len, allow_same_day_repeat=True)

            if not placed and b_len > 1:
                sub_placed = 0
                for _ in range(b_len):
                    if try_place_block(task, 1, allow_same_day_repeat=False) or try_place_block(
                        task, 1, allow_same_day_repeat=True
                    ):
                        sub_placed += 1
                if sub_placed == b_len:
                    placed = True
                elif sub_placed > 0:
                    attempt_unscheduled.append({
                        "class_name": task["class_name"],
                        "subject_name": task["subject_name"],
                        "teacher_name": teachers_map.get(task["nip"], task["nip"]),
                        "missing_jp": b_len - sub_placed,
                        "reason": "Sebagian slot tidak menemukan kombinasi guru/kelas/ruangan yang bebas.",
                    })
                    continue

            if not placed:
                attempt_unscheduled.append({
                    "class_name": task["class_name"],
                    "subject_name": task["subject_name"],
                    "teacher_name": teachers_map.get(task["nip"], task["nip"]),
                    "missing_jp": b_len,
                    "reason": "Tidak ditemukan slot guru, kelas, dan ruangan yang bebas secara bersamaan.",
                })

        if best_unscheduled is None or len(attempt_unscheduled) < len(best_unscheduled):
            best_entries = attempt_entries
            best_unscheduled = attempt_unscheduled

        if len(best_unscheduled) == 0:
            break

    # 8. Simpan hasil terbaik ke database dalam satu transaksi
    new_orm_rows = [
        Class_TimeTable(
            nip=nip,
            subject_id=s_id,
            class_id=c_id,
            room_id=r_id,
            day=day,
            time_slot_id=sl,
        )
        for (nip, s_id, c_id, r_id, day, sl) in best_entries
    ]

    if new_orm_rows:
        db.add_all(new_orm_rows)

    db.commit()

    return {
        "academic_year": ay_obj.academic_year,
        "total_classes": len(classes),
        "newly_scheduled_slots": len(new_orm_rows),
        "unscheduled_count": len(best_unscheduled or []),
        "unscheduled_details": best_unscheduled or [],
    }

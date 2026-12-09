from app.database import get_db
from sqlalchemy.orm import session
from fastapi import Depends
from app.models import *
from collections import deque
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

# Sesuaikan nama import model jika di file models-mu menggunakan PascalCase/snake_case berbeda

def CreateNis(entry_year: int, major_id: int, db: Session) -> str:
    prefix = f"{entry_year}{major_id}"
    expected_length = len(prefix) + 4

    last_nis_row = (
        db.query(Student.nis)
        .filter(
            Student.nis.like(f"{prefix}%"),
            Student.major_id == major_id,
        )
        .order_by(Student.nis.desc())
        .first()
    )

    last_nis = last_nis_row[0] if last_nis_row else None

    if last_nis and len(last_nis) == expected_length:
        last_urutan = int(last_nis[-4:])
        next_urutan = last_urutan + 1
    else:
        next_urutan = 1

    return f"{prefix}{next_urutan:04d}"

def CreateNip(db: Session = Depends(get_db)) -> str:
    year = datetime.now().year
    prefix = f"{year}"
    expected_length = len(prefix) + 4

    rows = (
        db.query(Teacher.nip)
        .filter(Teacher.nip.like(f"{prefix}%"))
        .all()
    )

    max_urutan = 0
    for (nip,) in rows:
        if nip and len(nip) == expected_length and nip[-4:].isdigit():
            max_urutan = max(max_urutan, int(nip[-4:]))

    next_urutan = max_urutan + 1
    return f"{prefix}{next_urutan:04d}"


def _resolve_required_room_type(subject: Subject) -> int:
    """
    Menentukan room_type_id eksklusif yang menjadi pembatas (bottleneck) jadwal & kapasitas:
    1 = Ruang Reguler / Area Bersama Non-Bottleneck (termasuk PJOK/Lapangan),
    2 = Lab Fisika, 3 = Lab Biologi, 4 = Lab Kimia, 5 = Lab Komputer.
    """
    explicit_rt = getattr(subject, "required_room_type_id", None)
    if explicit_rt is not None:
        return int(explicit_rt)

    # Semua mapel Teori menggunakan ruang kelas reguler
    if subject.subject_type_id == 1:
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

    # Praktikum non-lab seperti PJOK memakai area bersama yang muat banyak kelas sekaligus,
    # sehingga tidak dihitung sebagai bottleneck ruang eksklusif.
    return 1


def _check_teacher_allocation_max_flow(
    teacher_max_hours: dict[str, int],
    specializations: list[tuple[str, int]],
    subject_demands: dict[int, int],
) -> tuple[bool, list[dict]]:
    """
    Algoritma Edmonds-Karp Max-Flow untuk memastikan jam guru multi-mapel
    mampu memenuhi kebutuhan seluruh mata pelajaran tanpa melebihi batas jam tiap guru.
    """
    active_subjects = [s_id for s_id, dem in subject_demands.items() if dem > 0]
    total_demand = sum(subject_demands[s_id] for s_id in active_subjects)
    if total_demand == 0:
        return True, []

    active_subj_set = set(active_subjects)
    relevant_specs = [
        (nip, s_id)
        for (nip, s_id) in specializations
        if nip in teacher_max_hours and s_id in active_subj_set
    ]
    relevant_teachers = sorted({nip for (nip, _) in relevant_specs})

    if not relevant_teachers:
        return False, []

    # Indexing node graf: Source -> Teachers -> Subjects -> Sink
    source = 0
    teacher_nodes = {nip: idx + 1 for idx, nip in enumerate(relevant_teachers)}
    offset = len(relevant_teachers) + 1
    subject_nodes = {s_id: idx + offset for idx, s_id in enumerate(active_subjects)}
    sink = offset + len(active_subjects)

    adj: list[list[list]] = [[] for _ in range(sink + 1)]

    def add_edge(u: int, v: int, cap: float) -> int:
        fwd_idx = len(adj[u])
        rev_idx = len(adj[v])
        adj[u].append([v, cap, rev_idx])
        adj[v].append([u, 0.0, fwd_idx])
        return rev_idx

    # Source -> Guru aktif (kapasitas = max_weekly_hours)
    for nip in relevant_teachers:
        add_edge(source, teacher_nodes[nip], float(teacher_max_hours[nip]))

    # Guru -> Mapel keahliannya
    spec_edges: list[tuple[str, int, int, int]] = []
    for nip, s_id in relevant_specs:
        u = teacher_nodes[nip]
        v = subject_nodes[s_id]
        rev_idx = add_edge(u, v, float(teacher_max_hours[nip]))
        spec_edges.append((nip, s_id, v, rev_idx))

    # Mapel -> Sink (kapasitas = total kebutuhan JP 3 angkatan)
    for s_id in active_subjects:
        add_edge(subject_nodes[s_id], sink, float(subject_demands[s_id]))

    # Jalankan BFS Edmonds-Karp
    total_flow = 0.0
    while True:
        parent: list[tuple[int, int] | None] = [None] * (sink + 1)
        parent[source] = (-1, -1)
        queue = deque([source])

        while queue and parent[sink] is None:
            u = queue.popleft()
            for idx, (v, cap, _) in enumerate(adj[u]):
                if cap > 1e-9 and parent[v] is None:
                    parent[v] = (u, idx)
                    queue.append(v)

        if parent[sink] is None:
            break

        pushed = float("inf")
        curr = sink
        while curr != source:
            p_node, edge_idx = parent[curr]  # type: ignore[misc]
            pushed = min(pushed, adj[p_node][edge_idx][1])
            curr = p_node

        curr = sink
        while curr != source:
            p_node, edge_idx = parent[curr]  # type: ignore[misc]
            rev_idx = adj[p_node][edge_idx][2]
            adj[p_node][edge_idx][1] -= pushed
            adj[curr][rev_idx][1] += pushed
            curr = p_node

        total_flow += pushed

    if total_flow + 1e-6 < total_demand:
        return False, []

    allocation_plan = []
    for nip, s_id, subj_node, rev_idx in spec_edges:
        allocated = adj[subj_node][rev_idx][1]
        if allocated > 1e-6:
            allocation_plan.append({
                "nip": nip,
                "subject_id": s_id,
                "allocated_weekly_hours": round(allocated, 2),
            })

    return True, allocation_plan

def calculate_school_admission_capacity(
    db: Session,
    curriculum_id: int = 1,
    reference_grade_level_id: int = 1,  # 1 = Kelas 10 sebagai acuan beban 3 angkatan
    school_days_per_week: int = 5,      # Senin - Jumat
    default_teacher_max_hours: int = 24,
    lab_utilization_buffer: float = 0.90,
    min_classes_per_major: int = 0,
) -> dict:
    # 1. Ambil Master Jurusan
    majors = db.query(Major).order_by(Major.major_id.asc()).all()
    if not majors:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Data master jurusan (major) masih kosong.",
        )

    # 2. Hitung slot aktif per hari dari time_slot (is_break = False)
    active_slots_per_day = (
        db.query(func.count(TimeSlot.time_slot_id))
        .filter(TimeSlot.is_break == False)
        .scalar()
        or 0
    )
    if active_slots_per_day == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Data time_slot aktif tidak ditemukan.",
        )

    weekly_slots_per_special_room = (
        school_days_per_week * active_slots_per_day * lab_utilization_buffer
    )

    # 3. Agregasi jumlah ruangan aktif & kapasitas minimum per room_type_id
    room_stats = (
        db.query(
            ClassRoom.room_type_id,
            func.count(ClassRoom.room_id).label("room_count"),
            func.min(ClassRoom.capacity).label("min_capacity"),
        )
        .filter(ClassRoom.deleted_at.is_(None))
        .group_by(ClassRoom.room_type_id)
        .all()
    )
    room_counts_by_type = {int(r.room_type_id): int(r.room_count) for r in room_stats}
    room_min_cap_by_type = {int(r.room_type_id): int(r.min_capacity) for r in room_stats}

    total_regular_rooms = room_counts_by_type.get(1, 0)
    regular_room_cap = room_min_cap_by_type.get(1, 25)
    max_total_classes_grade_10 = total_regular_rooms // 3

    # 4. Ambil Data Guru Aktif (deleted_at IS NULL) & Spesialisasi Mapelnya
    teachers = (
        db.query(Teacher)
        .filter(Teacher.deleted_at.is_(None))
        .all()
    )
    teacher_max_hours: dict[str, int] = {}
    for t in teachers:
        raw_hours = getattr(t, "max_weekly_hours", None)
        teacher_max_hours[t.nip] = (
            int(raw_hours) if raw_hours is not None else default_teacher_max_hours
        )

    spec_rows = (
        db.query(Subject_specialization)
        .join(Teacher, Subject_specialization.nip == Teacher.nip)
        .filter(Teacher.deleted_at.is_(None))
        .all()
    )
    specializations = sorted({(s.nip, int(s.subject_id)) for s in spec_rows})

    # Total stok jam semua guru aktif yang bisa mengajar tiap mapel (untuk bound tightening)
    total_supply_by_subject: dict[int, int] = {}
    for nip, s_id in specializations:
        if nip in teacher_max_hours:
            total_supply_by_subject[s_id] = (
                total_supply_by_subject.get(s_id, 0) + teacher_max_hours[nip]
            )

    # 5. Ambil Kebutuhan Mapel per Jurusan & Mapel Ruangan Wajibnya
    subjects = db.query(Subject).all()
    subject_room_types = {int(s.subject_id): _resolve_required_room_type(s) for s in subjects}

    cur_col = getattr(
        Subject_requirement,
        "curiculum_id",
        getattr(Subject_requirement, "curriculum_id", None),
    )
    req_rows = (
        db.query(Subject_requirement)
        .filter(
            cur_col == curriculum_id,
            Subject_requirement.grade_level_id == reference_grade_level_id,
        )
        .all()
    )

    requirements: dict[tuple[int, int], int] = {
        (int(r.major_id), int(r.subject_id)): int(r.time_per_week)
        for r in req_rows
    }
    all_required_subjects = sorted({int(r.subject_id) for r in req_rows})

    # =========================================================================
    # 6. TAHAP 1: BOUND TIGHTENING (Menghitung tagihan 3 angkatan & batas tiap jurusan)
    # =========================================================================
    major_profiles = []
    for m in majors:
        m_id = int(m.major_id)
        eff_cap = regular_room_cap
        subj_demand_per_class: dict[int, int] = {}
        special_room_demand_per_class: dict[int, int] = {}

        for (req_m_id, s_id), jp in requirements.items():
            if req_m_id == m_id and jp > 0:
                demand_3_grades = 3 * jp
                subj_demand_per_class[s_id] = demand_3_grades

                rt_id = subject_room_types.get(s_id, 1)
                if rt_id != 1:
                    special_room_demand_per_class[rt_id] = (
                        special_room_demand_per_class.get(rt_id, 0) + demand_3_grades
                    )
                    if rt_id in room_min_cap_by_type:
                        eff_cap = min(eff_cap, room_min_cap_by_type[rt_id])

        upper = max_total_classes_grade_10
        for rt_id, room_jp_needed in special_room_demand_per_class.items():
            max_rt_slots = room_counts_by_type.get(rt_id, 0) * weekly_slots_per_special_room
            upper = min(upper, int(max_rt_slots // room_jp_needed))

        for s_id, subj_jp_needed in subj_demand_per_class.items():
            max_teacher_jp = total_supply_by_subject.get(s_id, 0)
            upper = min(upper, max_teacher_jp // subj_jp_needed)

        major_profiles.append({
            "major_id": m_id,
            "major_name": m.major_name,
            "eff_cap": eff_cap,
            "upper_bound": upper,
            "subj_demand": subj_demand_per_class,
            "room_demand": special_room_demand_per_class,
        })

    major_profiles.sort(key=lambda item: item["eff_cap"], reverse=True)
    num_majors = len(major_profiles)

    max_special_room_slots = {
        rt_id: count * weekly_slots_per_special_room
        for rt_id, count in room_counts_by_type.items()
        if rt_id != 1
    }

    # =========================================================================
    # 7. TAHAP 2-4: BRANCH-AND-BOUND + MAX-FLOW OPTIMIZATION
    # =========================================================================
    best_students = -1
    best_classes_map: dict[int, int] = {}
    best_teacher_plan: list[dict] = []

    def branch_and_bound(
        idx: int,
        current_classes: dict[int, int],
        current_students: int,
        used_total_classes: int,
        used_room_slots: dict[int, int],
        used_subject_jp: dict[int, int],
    ) -> None:
        nonlocal best_students, best_classes_map, best_teacher_plan

        if idx == num_majors:
            if current_students <= best_students:
                return
            feasible, plan = _check_teacher_allocation_max_flow(
                teacher_max_hours=teacher_max_hours,
                specializations=specializations,
                subject_demands=used_subject_jp,
            )
            if feasible:
                best_students = current_students
                best_classes_map = current_classes.copy()
                best_teacher_plan = plan
            return

        prof = major_profiles[idx]
        rem_room_classes = max_total_classes_grade_10 - used_total_classes
        max_c = min(prof["upper_bound"], rem_room_classes)

        if max_c < min_classes_per_major:
            return

        max_rem_cap = prof["eff_cap"]
        if current_students + (rem_room_classes * max_rem_cap) <= best_students:
            return

        for c in range(max_c, min_classes_per_major - 1, -1):
            room_ok = True
            next_room_slots = used_room_slots.copy()
            for rt_id, jp_per_c in prof["room_demand"].items():
                new_val = next_room_slots.get(rt_id, 0) + (c * jp_per_c)
                if new_val > max_special_room_slots.get(rt_id, 0) + 1e-9:
                    room_ok = False
                    break
                next_room_slots[rt_id] = new_val
            if not room_ok:
                continue

            subj_ok = True
            next_subject_jp = used_subject_jp.copy()
            for s_id, jp_per_c in prof["subj_demand"].items():
                new_val = next_subject_jp.get(s_id, 0) + (c * jp_per_c)
                if new_val > total_supply_by_subject.get(s_id, 0):
                    subj_ok = False
                    break
                next_subject_jp[s_id] = new_val
            if not subj_ok:
                continue

            current_classes[prof["major_id"]] = c
            branch_and_bound(
                idx=idx + 1,
                current_classes=current_classes,
                current_students=current_students + (c * prof["eff_cap"]),
                used_total_classes=used_total_classes + c,
                used_room_slots=next_room_slots,
                used_subject_jp=next_subject_jp,
            )

    branch_and_bound(
        idx=0,
        current_classes={},
        current_students=0,
        used_total_classes=0,
        used_room_slots={},
        used_subject_jp={s_id: 0 for s_id in all_required_subjects},
    )

    if best_students < 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Sumber daya ruangan, lab, atau guru tidak mencukupi syarat minimal kelas.",
        )

    quota_breakdown = []
    total_classes_grade_10 = 0
    cap_lookup = {p["major_id"]: p["eff_cap"] for p in major_profiles}

    for m in majors:
        m_id = int(m.major_id)
        opened = best_classes_map.get(m_id, 0)
        cap = cap_lookup[m_id]
        total_classes_grade_10 += opened
        quota_breakdown.append({
            "major_id": m_id,
            "major_name": m.major_name,
            "max_classes_grade_10": opened,
            "students_per_class": cap,
            "max_applicants": opened * cap,
        })

    return {
        "total_max_applicants_grade_10": best_students,
        "total_classes_grade_10": total_classes_grade_10,
        "total_classes_all_grades": total_classes_grade_10 * 3,
        "total_regular_rooms_available": total_regular_rooms,
        "active_slots_per_week_per_lab": weekly_slots_per_special_room,
        "quota_by_major": quota_breakdown,
        "teacher_hour_plan": best_teacher_plan,
    }
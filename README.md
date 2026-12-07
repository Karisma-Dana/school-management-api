# School App Backend API (SIAKAD)

Sistem Informasi Akademik (SIAKAD) berbasis RESTful API yang dibangun menggunakan **FastAPI**, **SQLAlchemy**, dan **MySQL**. Aplikasi ini dirancang untuk mengelola operasional sekolah menengah secara terintegrasi untuk tiga peran utama: **Administrator**, **Guru (Teacher)**, dan **Siswa (Student)**.

---

## Daftar Isi
1. [Arsitektur & Teknologi](#1-arsitektur--teknologi)
2. [Fitur Utama & Algoritma Inti](#2-fitur-utama--algoritma-inti)
3. [Struktur Direktori Proyek](#3-struktur-direktori-proyek)
4. [Instalasi & Konfigurasi Lokal](#4-instalasi--konfigurasi-lokal)
5. [Daftar Endpoint API](#5-daftar-endpoint-api)

---

## 1. Arsitektur & Teknologi

Proyek ini menerapkan pola arsitektur berlapis (*Layered Architecture*) dengan pemisahan tanggung jawab (*Separation of Concerns*) antara lapisan rute HTTP, validasi skema, model ORM, serta logika bisnis (*Service Layer*).

* **Framework Web:** FastAPI (Python 3.10+)
* **Database & ORM:** MySQL & SQLAlchemy ORM (`PyMySQL`)
* **Validasi Data:** Pydantic v2
* **Autentikasi & Keamanan:** OAuth2 Password Bearer, JWT (`python-jose`), Hashing Password (`passlib[bcrypt]`)
* **Optimasi & Penjadwalan:**
  * `PuLP` (Mixed-Integer Linear Programming / MILP) untuk *auto-generate* jadwal pelajaran bebas bentrok.
  * *Branch-and-Bound* & *Edmonds-Karp Max-Flow* untuk kalkulasi kuota kapasitas penerimaan siswa baru.
* **Background Task Scheduler:** `APScheduler` (CronJob otomatis presensi siswa pada zona waktu `Asia/Makassar`).
* **Object Storage:** S3-Compatible Storage / RustFS (`boto3`) dengan mekanisme *Presigned URL* untuk manajemen foto profil.

---

## 2. Fitur Utama & Algoritma Inti

### A. Keamanan & Kontrol Akses Berbasis Peran (RBAC)
* Autentikasi menggunakan **JWT Bearer Token** yang menyematkan identitas pengguna (`sub`, `role`, `nis`, atau `nip`).
* Perlindungan terhadap celah keamanan **IDOR (*Insecure Direct Object Reference*)** melalui pola *endpoint* `/me/...` serta pengecekan kepemilikan kelas/mata pelajaran (*ownership check*).

### B. Manajemen Akademik & Otomasi Administrator
* **Kalkulasi Kapasitas Penerimaan Siswa (`GET /admin/capacity`):** Mengombinasikan *Bound Tightening*, algoritma *Branch-and-Bound*, dan graf aliran maksimum (*Edmonds-Karp Max-Flow*) untuk menghitung daya tampung maksimal siswa baru kelas 10 berdasarkan ketersediaan ruang reguler, laboratorium, dan beban jam mengajar guru.
* **Kenaikan Kelas & Penempatan Siswa Otomatis (`POST /admin/me/classes/run-enrolment`):** Mengeksekusi *Stored Procedure* MySQL (`sp_promote_existing_students` dan `sp_enroll_new_grade10`) dalam satu transaksi atomik untuk meluluskan kelas 12, menaikkan kelas 10 & 11, serta membagi siswa baru ke rombongan belajar secara merata.
* **Pemetaan Pengajar & Wali Kelas (`POST /admin/me/classes/run-auto-teacher-assignment`):** Memetakan guru ke kelas berdasarkan spesialisasi mata pelajaran, pemerataan beban jam mingguan, serta penetapan wali kelas.
* **Auto-Generate Jadwal Pelajaran (`POST /admin/timetables/auto-generate`):** Menyusun jadwal pelajaran seluruh kelas (Senin–Jumat) secara otomatis menggunakan pemrograman linear (`PuLP`) dengan batasan keras (*hard constraints*) anti-bentrok guru, kelas, ruangan khusus/laboratorium, dan jam istirahat.

### C. Layanan Siswa & Presensi Otomatis
* **Dashboard & Rapor Akademik:** Menampilkan ringkasan profil, persentase kehadiran, jadwal pelajaran mingguan beserta informasi pengajar, ringkasan nilai per semester, dan detail rapor lengkap.
* **Presensi Mandiri & CronJob Auto-Alpa:** Siswa melakukan *check-in* kehadiran antara pukul `07:00 - 08:30 WITA`. Sistem menjalankan penjadwalan latar belakang setiap Senin–Jumat pukul `08:31 WITA` untuk menandai status `Alpa` secara otomatis bagi siswa yang belum melakukan presensi.

### D. Layanan Guru
* **Dashboard Pengajar & Perwalian:** Melihat ringkasan total kelas, total siswa, beban jam mengajar, jadwal mengajar mingguan, serta detail kelas perwalian.
* **Manajemen Penilaian:** Melihat daftar mata pelajaran dan kelas yang diampu pada tahun ajaran aktif, serta menginput dan memperbarui nilai **Tugas**, **UTS**, **UAS**, dan **Catatan Guru** secara massal (*bulk update*).

---

## 3. Struktur Direktori Proyek

```text
school-app-backend/
├── app/
│   ├── __init__.py
│   ├── main.py                   # Inisialisasi aplikasi FastAPI, CORS, lifespan scheduler, & router
│   ├── database.py               # Konfigurasi koneksi SQLAlchemy ke MySQL
│   │
│   ├── core/                     # Utilitas inti, keamanan, dan dependency injection
│   │   ├── __init__.py
│   │   ├── dependencies.py       # Guard otorisasi (get_current_user, require_admin/teacher/student)
│   │   ├── security.py           # Hashing bcrypt & pembuatan/dekode JWT token
│   │   └── utils.py              # Helper tahun ajaran, semester, rekap nilai, & detail kelas
│   │
│   ├── models/                   # Definisi skema tabel SQLAlchemy (ORM)
│   │   ├── __init__.py
│   │   ├── academic.py           # Major, Curriculum, Grade_level, Academic_year
│   │   ├── facility.py           # Room_type, ClassRoom, TimeSlot
│   │   ├── operations.py         # School_class, Class_enrol, Teacher_assignment, Class_TimeTable, Attendance, Score
│   │   ├── people.py             # Student, Teacher
│   │   ├── subject.py            # Subject, Subject_type, Subject_category, Subject_requirement, Subject_specialization
│   │   └── user.py               # User (kredensial login & role)
│   │
│   ├── schemas/                  # Skema validasi request/response Pydantic
│   │   ├── __init__.py
│   │   ├── admin.py
│   │   ├── auth.py
│   │   ├── operations.py
│   │   ├── student.py
│   │   └── teacher.py
│   │
│   ├── routes/                   # Definisi endpoint HTTP berdasarkan modul peran
│   │   ├── __init__.py
│   │   ├── admin.py
│   │   ├── auth.py
│   │   ├── general.py
│   │   ├── student.py
│   │   └── teacher.py
│   │
│   └── services/                 # Logika bisnis kompleks & integrasi eksternal
│       ├── __init__.py
│       ├── admiission_service.py # Algoritma Branch-and-Bound & Max-Flow kuota penerimaan
│       ├── auto_schedule.py      # Auto-mapping guru & solver jadwal MILP (PuLP)
│       ├── enrolment_service.py  # Eksekusi Stored Procedure kenaikan kelas & siswa baru
│       ├── storage.py            # Integrasi S3/RustFS untuk upload & presigned URL foto
│       ├── student_services.py   # Logika check-in presensi & scheduler auto-mark Alpa
│       └── teacher_service.py    # Agregasi statistik mengajar & pengambilan nilai siswa
│
├── .env                          # Variabel lingkungan (tidak disertakan dalam repositori)
└── requirements.txt              # Daftar dependensi Python
```

---

## 4. Instalasi & Konfigurasi Lokal

### Prasyarat
* Python **3.10** atau lebih baru
* Server Database **MySQL 8.0+** (beserta skema tabel dan *Stored Procedure* `sp_promote_existing_students` & `sp_enroll_new_grade10`)
* S3-Compatible Object Storage (seperti RustFS / MinIO) untuk fitur unggah foto profil

### Langkah Instalasi

1. **Clone repositori dan masuk ke direktori proyek:**
   ```bash
   git clone <url-repositori-anda>
   cd school-app-backend
   ```

2. **Buat dan aktifkan Virtual Environment (`.venv`):**
   * **Linux / macOS:**
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```
   * **Windows:**
     ```cmd
     python -m venv .venv
     .venv\Scripts\activate
     ```

3. **Instal seluruh dependensi:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Konfigurasi Environment Variables (`.env`):**
   Buat file `.env` pada direktori utama proyek dan sesuaikan nilainya:
   ```env
   # Konfigurasi Database MySQL
   DB_HOST=127.0.0.1
   DB_PORT=3306
   DB_USER=root
   DB_PASSWORD=password_mysql_anda
   DB_NAME=school_app

   # Konfigurasi Keamanan JWT
   JWT_SECRET_KEY=ganti_dengan_secret_key_acak_yang_kuat
   JWT_ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=60

   # Konfigurasi S3 / RustFS Object Storage
   S3_ENDPOINT=http://127.0.0.1:9000
   S3_ACCESS_KEY=access_key_anda
   S3_SECRET_KEY=secret_key_anda
   S3_BUCKET_NAME=school-app
   ```

5. **Jalankan Server Aplikasi:**
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

6. **Akses Dokumentasi Interaktif (Swagger UI):**
   Buka peramban (*browser*) dan kunjungi:
   * Swagger UI: `http://127.0.0.1:8000/docs`
   * Cek Koneksi Database: `http://127.0.0.1:8000/health-db`

---

## 5. Daftar Endpoint API

### System & Health Check
| Method | Endpoint | Akses | Deskripsi |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Publik | Pemeriksaan status dasar API |
| `GET` | `/health-db` | Publik | Verifikasi koneksi aktif ke database MySQL |

### Authentication (`/auth`)
| Method | Endpoint | Akses | Deskripsi |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/login` | Publik | Autentikasi pengguna (`username` & `password`) untuk mendapatkan JWT Token |
| `POST` | `/auth/register` | Publik | Aktivasi akun login aplikasi menggunakan NIS (Siswa) atau NIP (Guru) yang terdaftar |

### General (`/general`)
| Method | Endpoint | Akses | Deskripsi |
| :--- | :--- | :--- | :--- |
| `PATCH` | `/general/me/upload_photo` | Siswa / Guru | Unggah atau perbarui foto profil (`JPG`, `PNG`, `WEBP`, maks. 2 MB) ke S3 Storage |

### Student (`/student`)
| Method | Endpoint | Akses | Deskripsi |
| :--- | :--- | :--- | :--- |
| `GET` | `/student/me/dashboard` | Siswa | Mengambil biodata, status absensi hari ini, jadwal pelajaran, dan ringkasan rapor |
| `GET` | `/student/me/class` | Siswa | Melihat detail kelas aktif, wali kelas, dan daftar teman sekelas |
| `GET` | `/student/me/report` | Siswa | Melihat rapor lengkap dan rekap presensi berdasarkan tahun ajaran dan semester |
| `POST` | `/student/check-in` | Siswa | Mencatat presensi harian (`Hadir`, `Izin`, `Sakit`) sebelum pukul 08:30 WITA |

### Teacher (`/teacher`)
| Method | Endpoint | Akses | Deskripsi |
| :--- | :--- | :--- | :--- |
| `GET` | `/teacher/me/dashboard` | Guru | Mengambil profil guru, statistik beban mengajar, dan jadwal mengajar mingguan |
| `GET` | `/teacher/me/homeroom` | Guru | Melihat detail kelas dan daftar siswa yang diampu sebagai wali kelas |
| `GET` | `/teacher/me/subjects` | Guru | Melihat daftar mata pelajaran yang diajar pada tahun ajaran aktif |
| `GET` | `/teacher/me/subjects/{subject_id}/classes` | Guru | Melihat daftar kelas yang diajar untuk mata pelajaran tertentu |
| `GET` | `/teacher/me/classes/{class_id}/subjects/{subject_id}/scores` | Guru | Mengambil daftar nilai siswa pada kelas, mata pelajaran, dan semester tertentu |
| `PUT` | `/teacher/me/classes/{class_id}/subjects/{subject_id}/scores` | Guru | Menyimpan pembaruan nilai (`tugas`, `uts`, `uas`, `teacher_note`) secara massal |

### Administrator (`/admin`)
| Method | Endpoint | Akses | Deskripsi |
| :--- | :--- | :--- | :--- |
| `GET` | `/admin/me/dashbord` | Admin | Statistik agregat sekolah (total siswa, kelas, guru, ruangan, dan sebaran per jurusan) |
| `GET` | `/admin/me/dropdown` | Admin | Data referensi master (`major`, `subject`, `room_type`, `academic_year`, `list_class_id`, dll.) |
| `GET` | `/admin/capacity` | Admin | Menghitung kapasitas kuota penerimaan siswa baru per jurusan menggunakan optimasi graf |
| `POST` | `/admin/me/classes/run-enrolment` | Admin | Menjalankan proses kelulusan, kenaikan kelas, dan penempatan siswa baru kelas 10 |
| `POST` | `/admin/me/classes/run-auto-teacher-assignment` | Admin | Memetakan guru pengampu mata pelajaran dan wali kelas secara otomatis |
| `POST` | `/admin/timetables/auto-generate` | Admin | Menyusun jadwal pelajaran seluruh kelas secara otomatis menggunakan solver MILP (`PuLP`) |
| `GET` | `/admin/me/class-detail/{class_id}` | Admin | Melihat detail informasi kelas, wali kelas, dan daftar siswa di dalamnya |
| `GET` | `/admin/me/students` | Admin | Mengambil seluruh daftar siswa aktif |
| `GET` | `/admin/me/student/no_enroll` | Admin | Melihat daftar siswa baru tahun berjalan yang belum ditempatkan ke dalam kelas |
| `POST` | `/admin/me/student/register` | Admin | Mendaftarkan data induk siswa baru beserta pembuatan NIS otomatis |
| `PATCH` | `/admin/me/student/{nis}/update` | Admin | Memperbarui data induk siswa |
| `DELETE` | `/admin/me/student/{nis}/delete` | Admin | Menghapus data siswa secara lunak (*soft delete*) |
| `GET` | `/admin/me/teachers` | Admin | Mengambil seluruh daftar guru aktif |
| `POST` | `/admin/me/teacher/register` | Admin | Mendaftarkan data induk guru baru beserta spesialisasi mata pelajaran dan NIP otomatis |
| `PATCH` | `/admin/me/teacher/{nip}/update` | Admin | Memperbarui data induk guru |
| `DELETE` | `/admin/me/teacher/{nip}/delete` | Admin | Menghapus data guru secara lunak (*soft delete*) |
| `GET` | `/admin/me/rooms` | Admin | Mengambil daftar seluruh ruangan beserta tipe dan kapasitasnya |
| `POST` | `/admin/me/add/rooms` | Admin | Menambahkan data ruangan baru |
| `PATCH` | `/admin/me/rooms/{room_id}/update` | Admin | Memperbarui data ruangan |
| `PATCH` | `/admin/me/rooms/{room_id}/delete` | Admin | Menghapus data ruangan secara lunak (*soft delete*) |

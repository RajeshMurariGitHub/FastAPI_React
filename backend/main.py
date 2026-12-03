from contextlib import asynccontextmanager
from datetime import date, datetime
import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

load_dotenv()

AttendanceStatus = Literal["present", "absent", "late"]


def get_database_url() -> str:
    """Return the configured PostgreSQL connection string."""
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("DATABASE_URL environment variable is not set")
    return url


def get_connection() -> psycopg.Connection:
    """Open a PostgreSQL connection returning dict rows."""
    return psycopg.connect(get_database_url(), row_factory=dict_row)


def init_db() -> None:
    """Create students and attendance tables if missing and seed sample students."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS students (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(120) NOT NULL,
                    roll_number VARCHAR(40) NOT NULL UNIQUE,
                    grade VARCHAR(40) NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS attendance (
                    id SERIAL PRIMARY KEY,
                    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                    attendance_date DATE NOT NULL,
                    status VARCHAR(20) NOT NULL CHECK (status IN ('present', 'absent', 'late')),
                    notes VARCHAR(255) NOT NULL DEFAULT '',
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    UNIQUE (student_id, attendance_date)
                )
                """
            )
            cur.execute("SELECT COUNT(*) AS count FROM students")
            row = cur.fetchone()
            if row and row["count"] == 0:
                cur.executemany(
                    "INSERT INTO students (name, roll_number, grade) VALUES (%s, %s, %s)",
                    [
                        ("Aarav Sharma", "101", "Grade 10-A"),
                        ("Diya Patel", "102", "Grade 10-A"),
                        ("Rohan Verma", "103", "Grade 10-B"),
                    ],
                )
        conn.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="School Attendance API", version="1.0.0", lifespan=lifespan)

_default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
_extra_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_default_origins + _extra_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class StudentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    roll_number: str = Field(..., min_length=1, max_length=40)
    grade: str = Field(..., min_length=1, max_length=40)


class StudentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    roll_number: str | None = Field(default=None, min_length=1, max_length=40)
    grade: str | None = Field(default=None, min_length=1, max_length=40)


class Student(BaseModel):
    id: int
    name: str
    roll_number: str
    grade: str
    created_at: datetime


class AttendanceMark(BaseModel):
    student_id: int
    attendance_date: date
    status: AttendanceStatus
    notes: str = Field(default="", max_length=255)


class BulkAttendanceMark(BaseModel):
    attendance_date: date
    status: AttendanceStatus
    grade: str | None = None


class AttendanceRow(BaseModel):
    student_id: int
    name: str
    roll_number: str
    grade: str
    attendance_date: date
    status: AttendanceStatus | None = None
    notes: str = ""


class AttendanceSummary(BaseModel):
    total: int
    present: int
    absent: int
    late: int
    unmarked: int


class AttendanceSheet(BaseModel):
    attendance_date: date
    summary: AttendanceSummary
    records: list[AttendanceRow]


def _resolve_frontend_dir() -> Path | None:
    """Locate built React static assets if available."""
    base = Path(__file__).resolve().parent
    for candidate in (base / "static", base.parent / "frontend" / "dist"):
        if (candidate / "index.html").is_file():
            return candidate
    return None


FRONTEND_DIR = _resolve_frontend_dir()


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Return service and database health status."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
    return {
        "status": "ok",
        "service": "school-attendance-api",
        "database": "connected",
    }


@app.get("/api/students", response_model=list[Student])
def list_students(grade: str | None = Query(default=None)) -> list[Student]:
    """List students, optionally filtered by grade."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            if grade and grade.strip():
                cur.execute(
                    """
                    SELECT id, name, roll_number, grade, created_at
                    FROM students
                    WHERE grade = %s
                    ORDER BY roll_number ASC, name ASC
                    """,
                    (grade.strip(),),
                )
            else:
                cur.execute(
                    """
                    SELECT id, name, roll_number, grade, created_at
                    FROM students
                    ORDER BY grade ASC, roll_number ASC, name ASC
                    """
                )
            rows = cur.fetchall()
    return [Student(**row) for row in rows]


@app.post("/api/students", response_model=Student, status_code=201)
def create_student(payload: StudentCreate) -> Student:
    """Register a new student."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO students (name, roll_number, grade)
                    VALUES (%s, %s, %s)
                    RETURNING id, name, roll_number, grade, created_at
                    """,
                    (
                        payload.name.strip(),
                        payload.roll_number.strip(),
                        payload.grade.strip(),
                    ),
                )
                row = cur.fetchone()
            conn.commit()
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=409,
            detail=f"Roll number '{payload.roll_number.strip()}' already exists",
        ) from exc
    return Student(**row)


@app.patch("/api/students/{student_id}", response_model=Student)
def update_student(student_id: int, payload: StudentUpdate) -> Student:
    """Update an existing student's name, roll number, or grade."""
    updates = payload.model_dump(exclude_unset=True)
    set_clauses: list[str] = []
    values: list[object] = []

    for field in ("name", "roll_number", "grade"):
        if field in updates and updates[field] is not None:
            set_clauses.append(f"{field} = %s")
            values.append(updates[field].strip())

    if not set_clauses:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, name, roll_number, grade, created_at FROM students WHERE id = %s",
                    (student_id,),
                )
                row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Student not found")
        return Student(**row)

    values.append(student_id)
    query = (
        f"UPDATE students SET {', '.join(set_clauses)} "
        "WHERE id = %s RETURNING id, name, roll_number, grade, created_at"
    )
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, values)
                row = cur.fetchone()
            conn.commit()
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=409,
            detail="Roll number already exists",
        ) from exc
    if not row:
        raise HTTPException(status_code=404, detail="Student not found")
    return Student(**row)


@app.delete("/api/students/{student_id}", status_code=204)
def delete_student(student_id: int) -> None:
    """Remove a student and their attendance records."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM students WHERE id = %s RETURNING id", (student_id,)
            )
            deleted = cur.fetchone()
        conn.commit()
    if not deleted:
        raise HTTPException(status_code=404, detail="Student not found")


@app.get("/api/attendance", response_model=AttendanceSheet)
def get_attendance_sheet(
    attendance_date: date = Query(default_factory=date.today),
    grade: str | None = Query(default=None),
) -> AttendanceSheet:
    """Get attendance sheet and summary counts for a date (and optional grade)."""
    grade_filter = grade.strip() if grade and grade.strip() else None
    with get_connection() as conn:
        with conn.cursor() as cur:
            if grade_filter:
                cur.execute(
                    """
                    SELECT
                        s.id AS student_id,
                        s.name,
                        s.roll_number,
                        s.grade,
                        a.status,
                        COALESCE(a.notes, '') AS notes
                    FROM students s
                    LEFT JOIN attendance a
                        ON a.student_id = s.id AND a.attendance_date = %s
                    WHERE s.grade = %s
                    ORDER BY s.roll_number ASC, s.name ASC
                    """,
                    (attendance_date, grade_filter),
                )
            else:
                cur.execute(
                    """
                    SELECT
                        s.id AS student_id,
                        s.name,
                        s.roll_number,
                        s.grade,
                        a.status,
                        COALESCE(a.notes, '') AS notes
                    FROM students s
                    LEFT JOIN attendance a
                        ON a.student_id = s.id AND a.attendance_date = %s
                    ORDER BY s.grade ASC, s.roll_number ASC, s.name ASC
                    """,
                    (attendance_date,),
                )
            rows = cur.fetchall()

    records = [
        AttendanceRow(
            student_id=r["student_id"],
            name=r["name"],
            roll_number=r["roll_number"],
            grade=r["grade"],
            attendance_date=attendance_date,
            status=r["status"],
            notes=r["notes"],
        )
        for r in rows
    ]

    present = sum(1 for r in records if r.status == "present")
    absent = sum(1 for r in records if r.status == "absent")
    late = sum(1 for r in records if r.status == "late")
    unmarked = sum(1 for r in records if r.status is None)

    return AttendanceSheet(
        attendance_date=attendance_date,
        summary=AttendanceSummary(
            total=len(records),
            present=present,
            absent=absent,
            late=late,
            unmarked=unmarked,
        ),
        records=records,
    )


@app.post("/api/attendance", response_model=AttendanceRow)
def mark_attendance(payload: AttendanceMark) -> AttendanceRow:
    """Create or update a student's attendance for a given date."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, roll_number, grade FROM students WHERE id = %s",
                (payload.student_id,),
            )
            student = cur.fetchone()
            if not student:
                raise HTTPException(status_code=404, detail="Student not found")

            cur.execute(
                """
                INSERT INTO attendance (student_id, attendance_date, status, notes, updated_at)
                VALUES (%s, %s, %s, %s, NOW())
                ON CONFLICT (student_id, attendance_date)
                DO UPDATE SET
                    status = EXCLUDED.status,
                    notes = EXCLUDED.notes,
                    updated_at = NOW()
                """,
                (
                    payload.student_id,
                    payload.attendance_date,
                    payload.status,
                    payload.notes.strip(),
                ),
            )
        conn.commit()

    return AttendanceRow(
        student_id=student["id"],
        name=student["name"],
        roll_number=student["roll_number"],
        grade=student["grade"],
        attendance_date=payload.attendance_date,
        status=payload.status,
        notes=payload.notes.strip(),
    )


@app.post("/api/attendance/bulk")
def mark_bulk_attendance(payload: BulkAttendanceMark) -> dict[str, int]:
    """Mark all students (or all in a grade) with a single status for a date."""
    grade_filter = payload.grade.strip() if payload.grade and payload.grade.strip() else None
    with get_connection() as conn:
        with conn.cursor() as cur:
            if grade_filter:
                cur.execute(
                    """
                    INSERT INTO attendance (student_id, attendance_date, status, notes, updated_at)
                    SELECT id, %s, %s, '', NOW()
                    FROM students
                    WHERE grade = %s
                    ON CONFLICT (student_id, attendance_date)
                    DO UPDATE SET status = EXCLUDED.status, updated_at = NOW()
                    """,
                    (payload.attendance_date, payload.status, grade_filter),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO attendance (student_id, attendance_date, status, notes, updated_at)
                    SELECT id, %s, %s, '', NOW()
                    FROM students
                    ON CONFLICT (student_id, attendance_date)
                    DO UPDATE SET status = EXCLUDED.status, updated_at = NOW()
                    """,
                    (payload.attendance_date, payload.status),
                )
            updated_count = cur.rowcount
        conn.commit()
    return {"updated": updated_count}


if FRONTEND_DIR is not None:
    assets_dir = FRONTEND_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_react_app(full_path: str):
        """Serve the React SPA for root and client-side routes."""
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = FRONTEND_DIR / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIR / "index.html")
else:
    @app.get("/")
    def root() -> dict[str, str]:
        """Return API info when no frontend build is present."""
        return {
            "message": "School Attendance API is running",
            "docs": "/docs",
            "health": "/api/health",
        }

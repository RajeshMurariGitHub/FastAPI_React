import { useEffect, useState } from "react";

const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");

function getTodayISO() {
  const now = new Date();
  const offsetMs = now.getTimezoneOffset() * 60000;
  return new Date(now.getTime() - offsetMs).toISOString().slice(0, 10);
}

export default function App() {
  const [status, setStatus] = useState("checking...");
  const [attendanceDate, setAttendanceDate] = useState(getTodayISO);
  const [selectedGrade, setSelectedGrade] = useState("");
  const [grades, setGrades] = useState([]);
  const [records, setRecords] = useState([]);
  const [summary, setSummary] = useState({
    total: 0,
    present: 0,
    absent: 0,
    late: 0,
    unmarked: 0,
  });

  const [studentName, setStudentName] = useState("");
  const [rollNumber, setRollNumber] = useState("");
  const [studentGrade, setStudentGrade] = useState("");

  const [loading, setLoading] = useState(true);
  const [savingId, setSavingId] = useState(null);
  const [bulkSaving, setBulkSaving] = useState(false);
  const [addingStudent, setAddingStudent] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [editName, setEditName] = useState("");
  const [editRoll, setEditRoll] = useState("");
  const [editGrade, setEditGrade] = useState("");
  const [error, setError] = useState("");

  async function fetchSheet(dateVal = attendanceDate, gradeVal = selectedGrade) {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ attendance_date: dateVal });
      if (gradeVal) params.set("grade", gradeVal);

      const [healthRes, sheetRes, studentsRes] = await Promise.all([
        fetch(`${API_BASE}/api/health`),
        fetch(`${API_BASE}/api/attendance?${params.toString()}`),
        fetch(`${API_BASE}/api/students`),
      ]);
      if (!healthRes.ok || !sheetRes.ok || !studentsRes.ok) {
        throw new Error("Backend returned an error");
      }

      const healthData = await healthRes.json();
      const sheetData = await sheetRes.json();
      const allStudents = await studentsRes.json();

      setStatus(healthData.status === "ok" ? "Connected" : "Unknown");
      setRecords(sheetData.records);
      setSummary(sheetData.summary);

      const uniqueGrades = Array.from(
        new Set(allStudents.map((s) => s.grade))
      ).sort();
      setGrades(uniqueGrades);
    } catch {
      setStatus("Disconnected");
      setError("Could not reach the School Attendance API.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchSheet(attendanceDate, selectedGrade);
  }, [attendanceDate, selectedGrade]);

  async function handleMark(studentId, newStatus) {
    setSavingId(studentId);
    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/attendance`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          student_id: studentId,
          attendance_date: attendanceDate,
          status: newStatus,
        }),
      });
      if (!res.ok) throw new Error("Failed to save attendance");
      await fetchSheet(attendanceDate, selectedGrade);
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingId(null);
    }
  }

  async function handleMarkAllPresent() {
    if (records.length === 0) return;
    setBulkSaving(true);
    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/attendance/bulk`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          attendance_date: attendanceDate,
          status: "present",
          grade: selectedGrade || null,
        }),
      });
      if (!res.ok) throw new Error("Failed to mark all present");
      await fetchSheet(attendanceDate, selectedGrade);
    } catch (err) {
      setError(err.message);
    } finally {
      setBulkSaving(false);
    }
  }

  async function handleAddStudent(e) {
    e.preventDefault();
    const name = studentName.trim();
    const roll = rollNumber.trim();
    const grade = studentGrade.trim();
    if (!name || !roll || !grade) {
      setError("Name, roll number, and grade are required.");
      return;
    }

    setAddingStudent(true);
    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/students`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, roll_number: roll, grade }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to add student");
      }
      setStudentName("");
      setRollNumber("");
      setStudentGrade("");
      await fetchSheet(attendanceDate, selectedGrade);
    } catch (err) {
      setError(err.message);
    } finally {
      setAddingStudent(false);
    }
  }

  async function handleDeleteStudent(studentId, name) {
    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/students/${studentId}`, {
        method: "DELETE",
      });
      if (!res.ok) throw new Error(`Failed to remove ${name}`);
      await fetchSheet(attendanceDate, selectedGrade);
    } catch (err) {
      setError(err.message);
    }
  }

  function startEditing(rec) {
    setEditingId(rec.student_id);
    setEditName(rec.name);
    setEditRoll(rec.roll_number);
    setEditGrade(rec.grade);
    setError("");
  }

  function cancelEditing() {
    setEditingId(null);
    setEditName("");
    setEditRoll("");
    setEditGrade("");
  }

  async function handleSaveEdit(e, studentId) {
    e.preventDefault();
    const name = editName.trim();
    const roll = editRoll.trim();
    const grade = editGrade.trim();
    if (!name || !roll || !grade) {
      setError("Name, roll number, and grade are required.");
      return;
    }

    setSavingId(studentId);
    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/students/${studentId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, roll_number: roll, grade }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to update student");
      }
      cancelEditing();
      await fetchSheet(attendanceDate, selectedGrade);
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingId(null);
    }
  }

  const attendanceRate =
    summary.total > 0
      ? Math.round(((summary.present + summary.late) / summary.total) * 100)
      : 0;

  return (
    <main className="container">
      <header className="header">
        <div>
          <h1>School Attendance</h1>
          <p className="subtitle">Daily Student Attendance Tracker</p>
        </div>
        <span
          className={`badge ${
            status === "Connected" ? "badge-ok" : "badge-err"
          }`}
        >
          API: {status}
        </span>
      </header>

      <section className="card controls-card">
        <div className="controls">
          <div className="control-group">
            <label htmlFor="attendance-date">Date</label>
            <input
              id="attendance-date"
              type="date"
              value={attendanceDate}
              onChange={(e) => setAttendanceDate(e.target.value)}
            />
          </div>

          <div className="control-group">
            <label htmlFor="grade-filter">Grade / Class</label>
            <select
              id="grade-filter"
              value={selectedGrade}
              onChange={(e) => setSelectedGrade(e.target.value)}
            >
              <option value="">All Grades</option>
              {grades.map((g) => (
                <option key={g} value={g}>
                  {g}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            className="primary-btn"
            onClick={handleMarkAllPresent}
            disabled={bulkSaving || records.length === 0}
          >
            {bulkSaving ? "Saving..." : "Mark All Present"}
          </button>
        </div>

        <div className="summary-grid">
          <div className="stat">
            <span className="stat-label">Total</span>
            <strong className="stat-value">{summary.total}</strong>
          </div>
          <div className="stat stat-present">
            <span className="stat-label">Present</span>
            <strong className="stat-value">{summary.present}</strong>
          </div>
          <div className="stat stat-absent">
            <span className="stat-label">Absent</span>
            <strong className="stat-value">{summary.absent}</strong>
          </div>
          <div className="stat stat-late">
            <span className="stat-label">Late</span>
            <strong className="stat-value">{summary.late}</strong>
          </div>
          <div className="stat">
            <span className="stat-label">Attendance</span>
            <strong className="stat-value">{attendanceRate}%</strong>
          </div>
        </div>

        {error && <p className="error">{error}</p>}
      </section>

      <section className="card section-gap">
        <h2 className="section-title">Student Roster ({attendanceDate})</h2>
        {loading ? (
          <p className="muted">Loading attendance sheet...</p>
        ) : records.length === 0 ? (
          <p className="muted">
            No students found. Add a student below to get started.
          </p>
        ) : (
          <div className="roster-list">
            {records.map((rec) => (
              <div key={rec.student_id} className="roster-row">
                {editingId === rec.student_id ? (
                  <form
                    className="edit-form"
                    onSubmit={(e) => handleSaveEdit(e, rec.student_id)}
                  >
                    <input
                      type="text"
                      value={editName}
                      onChange={(e) => setEditName(e.target.value)}
                      placeholder="Full name"
                      maxLength={120}
                      required
                    />
                    <input
                      type="text"
                      value={editRoll}
                      onChange={(e) => setEditRoll(e.target.value)}
                      placeholder="Roll No."
                      maxLength={40}
                      required
                    />
                    <input
                      type="text"
                      value={editGrade}
                      onChange={(e) => setEditGrade(e.target.value)}
                      placeholder="Grade"
                      maxLength={40}
                      required
                    />
                    <div className="edit-actions">
                      <button
                        type="submit"
                        className="primary-btn"
                        disabled={savingId === rec.student_id}
                      >
                        Save
                      </button>
                      <button
                        type="button"
                        className="status-btn"
                        onClick={cancelEditing}
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                ) : (
                  <>
                    <div className="student-info">
                      <div className="student-name">{rec.name}</div>
                      <div className="student-meta">
                        Roll #{rec.roll_number} · {rec.grade}
                      </div>
                    </div>

                    <div className="status-actions">
                      {["present", "absent", "late"].map((st) => (
                        <button
                          key={st}
                          type="button"
                          disabled={savingId === rec.student_id}
                          onClick={() => handleMark(rec.student_id, st)}
                          className={`status-btn status-${st} ${
                            rec.status === st ? "active" : ""
                          }`}
                        >
                          {st.charAt(0).toUpperCase() + st.slice(1)}
                        </button>
                      ))}
                      <button
                        type="button"
                        className="status-btn"
                        onClick={() => startEditing(rec)}
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        className="delete-btn"
                        onClick={() =>
                          handleDeleteStudent(rec.student_id, rec.name)
                        }
                        aria-label={`Remove ${rec.name}`}
                      >
                        Remove
                      </button>
                    </div>
                  </>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="card section-gap">
        <h2 className="section-title">Add Student</h2>
        <form className="student-form" onSubmit={handleAddStudent}>
          <input
            type="text"
            value={studentName}
            onChange={(e) => setStudentName(e.target.value)}
            placeholder="Student full name"
            maxLength={120}
            required
          />
          <input
            type="text"
            value={rollNumber}
            onChange={(e) => setRollNumber(e.target.value)}
            placeholder="Roll No. (e.g. 104)"
            maxLength={40}
            required
          />
          <input
            type="text"
            value={studentGrade}
            onChange={(e) => setStudentGrade(e.target.value)}
            placeholder="Grade (e.g. Grade 10-A)"
            maxLength={40}
            required
          />
          <button type="submit" className="primary-btn" disabled={addingStudent}>
            {addingStudent ? "Adding..." : "Add Student"}
          </button>
        </form>
      </section>
    </main>
  );
}

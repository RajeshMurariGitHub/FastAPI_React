import { useEffect, useState } from "react";

const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");

export default function App() {
  const [status, setStatus] = useState("checking...");
  const [items, setItems] = useState([]);
  const [newTitle, setNewTitle] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  async function fetchInitialData() {
    setLoading(true);
    setError("");
    try {
      const [healthRes, itemsRes] = await Promise.all([
        fetch(`${API_BASE}/api/health`),
        fetch(`${API_BASE}/api/items`),
      ]);
      if (!healthRes.ok || !itemsRes.ok) {
        throw new Error("Backend returned an error");
      }
      const healthData = await healthRes.json();
      const itemsData = await itemsRes.json();
      setStatus(healthData.status === "ok" ? "Connected" : "Unknown");
      setItems(itemsData);
    } catch {
      setStatus("Disconnected");
      setError("Could not reach FastAPI server. Make sure it is running on port 8000.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchInitialData();
  }, []);

  async function handleAddItem(e) {
    e.preventDefault();
    const title = newTitle.trim();
    if (!title) return;

    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/items`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title, completed: false }),
      });
      if (!res.ok) throw new Error("Failed to add item");
      const created = await res.json();
      setItems((prev) => [...prev, created]);
      setNewTitle("");
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleToggle(item) {
    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/items/${item.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ completed: !item.completed }),
      });
      if (!res.ok) throw new Error("Failed to update item");
      const updated = await res.json();
      setItems((prev) => prev.map((it) => (it.id === updated.id ? updated : it)));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDelete(id) {
    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/items/${id}`, { method: "DELETE" });
      if (!res.ok) throw new Error("Failed to delete item");
      setItems((prev) => prev.filter((it) => it.id !== id));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <main className="container">
      <header className="header">
        <div>
          <h1>My First Project</h1>
          <p className="subtitle">FastAPI Backend + React Frontend</p>
        </div>
        <span
          className={`badge ${
            status === "Connected" ? "badge-ok" : "badge-err"
          }`}
        >
          API: {status}
        </span>
      </header>

      <section className="card">
        <form className="add-form" onSubmit={handleAddItem}>
          <input
            type="text"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="Add a new item..."
            aria-label="New item title"
          />
          <button type="submit">Add</button>
        </form>

        {error && <p className="error">{error}</p>}

        {loading ? (
          <p className="muted">Loading items...</p>
        ) : items.length === 0 ? (
          <p className="muted">No items yet. Add one above!</p>
        ) : (
          <ul className="item-list">
            {items.map((item) => (
              <li key={item.id} className="item-row">
                <label className="item-label">
                  <input
                    type="checkbox"
                    checked={item.completed}
                    onChange={() => handleToggle(item)}
                  />
                  <span className={item.completed ? "done" : ""}>
                    {item.title}
                  </span>
                </label>
                <button
                  type="button"
                  className="delete-btn"
                  onClick={() => handleDelete(item.id)}
                  aria-label={`Delete ${item.title}`}
                >
                  Delete
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}

import { useEffect, useState } from "react";

const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");

export default function App() {
  const [status, setStatus] = useState("checking...");
  const [posts, setPosts] = useState([]);
  const [title, setTitle] = useState("");
  const [author, setAuthor] = useState("");
  const [content, setContent] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  async function fetchInitialData() {
    setLoading(true);
    setError("");
    try {
      const [healthRes, postsRes] = await Promise.all([
        fetch(`${API_BASE}/api/health`),
        fetch(`${API_BASE}/api/posts`),
      ]);
      if (!healthRes.ok || !postsRes.ok) {
        throw new Error("Backend returned an error");
      }
      const healthData = await healthRes.json();
      const postsData = await postsRes.json();
      setStatus(healthData.status === "ok" ? "Connected" : "Unknown");
      setPosts(postsData);
    } catch {
      setStatus("Disconnected");
      setError("Could not reach FastAPI server. Please try again in a moment.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchInitialData();
  }, []);

  async function handleCreatePost(e) {
    e.preventDefault();
    const trimmedTitle = title.trim();
    const trimmedContent = content.trim();
    if (!trimmedTitle || !trimmedContent) {
      setError("Title and content are required.");
      return;
    }

    setError("");
    setSubmitting(true);
    try {
      const res = await fetch(`${API_BASE}/api/posts`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: trimmedTitle,
          author: author.trim() || "Anonymous",
          content: trimmedContent,
        }),
      });
      if (!res.ok) throw new Error("Failed to publish post");
      const created = await res.json();
      setPosts((prev) => [created, ...prev]);
      setTitle("");
      setAuthor("");
      setContent("");
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDeletePost(id) {
    setError("");
    try {
      const res = await fetch(`${API_BASE}/api/posts/${id}`, {
        method: "DELETE",
      });
      if (!res.ok) throw new Error("Failed to delete post");
      setPosts((prev) => prev.filter((post) => post.id !== id));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <main className="container">
      <header className="header">
        <div>
          <h1>My First Project</h1>
          <p className="subtitle">FastAPI + Neon PostgreSQL + React</p>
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
        <h2 className="section-title">Create a Post</h2>
        <form className="post-form" onSubmit={handleCreatePost}>
          <div className="form-row">
            <label htmlFor="post-title">Title</label>
            <input
              id="post-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Enter post title..."
              maxLength={150}
              required
            />
          </div>

          <div className="form-row">
            <label htmlFor="post-author">Author (optional)</label>
            <input
              id="post-author"
              type="text"
              value={author}
              onChange={(e) => setAuthor(e.target.value)}
              placeholder="Your name (defaults to Anonymous)"
              maxLength={80}
            />
          </div>

          <div className="form-row">
            <label htmlFor="post-content">Content</label>
            <textarea
              id="post-content"
              rows={4}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="Write your post..."
              maxLength={2000}
              required
            />
          </div>

          <button type="submit" disabled={submitting}>
            {submitting ? "Publishing..." : "Publish Post"}
          </button>
        </form>

        {error && <p className="error">{error}</p>}
      </section>

      <section className="card posts-section">
        <h2 className="section-title">Live Posts</h2>
        {loading ? (
          <p className="muted">Loading posts...</p>
        ) : posts.length === 0 ? (
          <p className="muted">No posts yet. Publish the first one above!</p>
        ) : (
          <div className="post-list">
            {posts.map((post) => (
              <article key={post.id} className="post-card">
                <div className="post-header">
                  <div>
                    <h3 className="post-title">{post.title}</h3>
                    <p className="post-meta">
                      By {post.author} ·{" "}
                      {new Date(post.created_at).toLocaleString()}
                    </p>
                  </div>
                  <button
                    type="button"
                    className="delete-btn"
                    onClick={() => handleDeletePost(post.id)}
                    aria-label={`Delete ${post.title}`}
                  >
                    Delete
                  </button>
                </div>
                <p className="post-content">{post.content}</p>
              </article>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}

from contextlib import asynccontextmanager
from datetime import datetime
import os

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

load_dotenv()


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
    """Ensure the items table exists and seed starter rows when empty."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS items (
                    id SERIAL PRIMARY KEY,
                    title VARCHAR(120) NOT NULL,
                    completed BOOLEAN NOT NULL DEFAULT FALSE
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS posts (
                    id SERIAL PRIMARY KEY,
                    title VARCHAR(150) NOT NULL,
                    author VARCHAR(80) NOT NULL DEFAULT 'Anonymous',
                    content TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            cur.execute("SELECT COUNT(*) AS count FROM items")
            row = cur.fetchone()
            if row and row["count"] == 0:
                cur.executemany(
                    "INSERT INTO items (title, completed) VALUES (%s, %s)",
                    [
                        ("Explore FastAPI automatic docs at /docs", False),
                        ("Customize the React frontend", False),
                    ],
                )
        conn.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="My First Project API", version="0.2.0", lifespan=lifespan)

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


class ItemCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    completed: bool = False


class ItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    completed: bool | None = None


class Item(BaseModel):
    id: int
    title: str
    completed: bool


class PostCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=150)
    author: str = Field(default="Anonymous", max_length=80)
    content: str = Field(..., min_length=1, max_length=2000)


class Post(BaseModel):
    id: int
    title: str
    author: str
    content: str
    created_at: datetime


@app.get("/")
def root() -> dict[str, str]:
    """Return API info and helpful links."""
    return {
        "message": "My First Project API is running",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Return service and database health status."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
    return {
        "status": "ok",
        "service": "fastapi-backend",
        "database": "connected",
    }


@app.get("/api/items", response_model=list[Item])
def list_items() -> list[Item]:
    """List all items ordered by ID."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, title, completed FROM items ORDER BY id ASC")
            rows = cur.fetchall()
    return [Item(**row) for row in rows]


@app.post("/api/items", response_model=Item, status_code=201)
def create_item(payload: ItemCreate) -> Item:
    """Create a new item in PostgreSQL."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO items (title, completed) VALUES (%s, %s) RETURNING id, title, completed",
                (payload.title.strip(), payload.completed),
            )
            row = cur.fetchone()
        conn.commit()
    return Item(**row)


@app.patch("/api/items/{item_id}", response_model=Item)
def update_item(item_id: int, payload: ItemUpdate) -> Item:
    """Update an existing item in PostgreSQL."""
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, title, completed FROM items WHERE id = %s",
                    (item_id,),
                )
                row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Item not found")
        return Item(**row)

    set_clauses: list[str] = []
    values: list[object] = []
    if "title" in updates and updates["title"] is not None:
        set_clauses.append("title = %s")
        values.append(updates["title"].strip())
    if "completed" in updates and updates["completed"] is not None:
        set_clauses.append("completed = %s")
        values.append(updates["completed"])

    values.append(item_id)
    query = f"UPDATE items SET {', '.join(set_clauses)} WHERE id = %s RETURNING id, title, completed"

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, values)
            row = cur.fetchone()
        conn.commit()
    if not row:
        raise HTTPException(status_code=404, detail="Item not found")
    return Item(**row)


@app.delete("/api/items/{item_id}", status_code=204)
def delete_item(item_id: int) -> None:
    """Delete an item by ID from PostgreSQL."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM items WHERE id = %s RETURNING id", (item_id,))
            deleted = cur.fetchone()
        conn.commit()
    if not deleted:
        raise HTTPException(status_code=404, detail="Item not found")


@app.get("/api/posts", response_model=list[Post])
def list_posts() -> list[Post]:
    """List all posts newest first."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, title, author, content, created_at FROM posts ORDER BY created_at DESC, id DESC"
            )
            rows = cur.fetchall()
    return [Post(**row) for row in rows]


@app.post("/api/posts", response_model=Post, status_code=201)
def create_post(payload: PostCreate) -> Post:
    """Create a new post in PostgreSQL."""
    author = payload.author.strip() or "Anonymous"
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO posts (title, author, content)
                VALUES (%s, %s, %s)
                RETURNING id, title, author, content, created_at
                """,
                (payload.title.strip(), author, payload.content.strip()),
            )
            row = cur.fetchone()
        conn.commit()
    return Post(**row)


@app.delete("/api/posts/{post_id}", status_code=204)
def delete_post(post_id: int) -> None:
    """Delete a post by ID from PostgreSQL."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM posts WHERE id = %s RETURNING id", (post_id,))
            deleted = cur.fetchone()
        conn.commit()
    if not deleted:
        raise HTTPException(status_code=404, detail="Post not found")

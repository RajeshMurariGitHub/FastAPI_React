import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="My First Project API", version="0.1.0")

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


_items: list[Item] = [
    Item(id=1, title="Explore FastAPI automatic docs at /docs", completed=False),
    Item(id=2, title="Customize the React frontend", completed=False),
]
_next_id = 3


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
    """Return service health status."""
    return {"status": "ok", "service": "fastapi-backend"}


@app.get("/api/items", response_model=list[Item])
def list_items() -> list[Item]:
    """List all items."""
    return _items


@app.post("/api/items", response_model=Item, status_code=201)
def create_item(payload: ItemCreate) -> Item:
    """Create a new item."""
    global _next_id
    item = Item(id=_next_id, title=payload.title.strip(), completed=payload.completed)
    _next_id += 1
    _items.append(item)
    return item


@app.patch("/api/items/{item_id}", response_model=Item)
def update_item(item_id: int, payload: ItemUpdate) -> Item:
    """Update an existing item."""
    for idx, item in enumerate(_items):
        if item.id == item_id:
            updated = item.model_copy(
                update={
                    k: (v.strip() if isinstance(v, str) else v)
                    for k, v in payload.model_dump(exclude_unset=True).items()
                }
            )
            _items[idx] = updated
            return updated
    raise HTTPException(status_code=404, detail="Item not found")


@app.delete("/api/items/{item_id}", status_code=204)
def delete_item(item_id: int) -> None:
    """Delete an item by ID."""
    for idx, item in enumerate(_items):
        if item.id == item_id:
            _items.pop(idx)
            return
    raise HTTPException(status_code=404, detail="Item not found")

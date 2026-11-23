"""RAG over a small library of tested bpy examples (knowledge/*.py), stored in ChromaDB.

Each knowledge file is a working Blender script whose docstring holds:
    TITLE: ...   TAGS: ...   NOTES: ...
Only title + tags + notes are embedded (code is noisy for search); the full code is
returned so the Coder can reuse a technique that is known to work.

Embeddings: ChromaDB's default all-MiniLM-L6-v2 (ONNX, runs locally, free).
Plain Python with a clean signature so it can be wrapped as an MCP tool later.
"""

from __future__ import annotations

import ast
import hashlib
import re
from pathlib import Path

import chromadb

PROJECT_ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"
DB_DIR = PROJECT_ROOT / ".chroma"
COLLECTION = "bpy_examples"

_collection = None


def _parse(path: Path) -> dict:
    code = path.read_text(encoding="utf-8")
    doc = ast.get_docstring(ast.parse(code)) or ""

    def field(name):
        m = re.search(rf"{name}:\s*(.*?)(?=\n[A-Z]+:|\Z)", doc, re.DOTALL)
        return " ".join(m.group(1).split()) if m else ""

    return {"id": path.stem, "title": field("TITLE"), "tags": field("TAGS"),
            "notes": field("NOTES"), "code": code}


def _fingerprint(files: list[Path]) -> str:
    h = hashlib.sha1()
    for f in files:
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()


def get_collection(rebuild: bool = False):
    """Open the ChromaDB collection, (re)indexing knowledge/ when files changed."""
    global _collection
    if _collection is not None and not rebuild:
        return _collection
    files = sorted(KNOWLEDGE_DIR.glob("*.py"))
    fp = _fingerprint(files)
    client = chromadb.PersistentClient(path=str(DB_DIR))
    col = client.get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})
    if rebuild or col.metadata.get("fingerprint") != fp:
        client.delete_collection(COLLECTION)
        col = client.create_collection(COLLECTION, metadata={"hnsw:space": "cosine", "fingerprint": fp})
        docs = [_parse(f) for f in files]
        col.add(ids=[d["id"] for d in docs],
                documents=[f"{d['title']}. Tags: {d['tags']}. {d['notes']}" for d in docs],
                metadatas=[{"title": d["title"], "path": str(f.relative_to(PROJECT_ROOT))}
                           for d, f in zip(docs, files)])
    _collection = col
    return col


def retrieve(query: str, k: int = 2, max_distance: float = 0.75) -> list[dict]:
    """Return up to k examples relevant to `query`, best first.

    Each item: {id, title, notes, code, distance}. Results with cosine distance above
    max_distance are dropped (nothing relevant is better than something misleading).
    """
    col = get_collection()
    res = col.query(query_texts=[query], n_results=min(k, col.count()))
    out = []
    for id_, dist, meta in zip(res["ids"][0], res["distances"][0], res["metadatas"][0]):
        if dist > max_distance:
            continue
        d = _parse(PROJECT_ROOT / meta["path"])
        out.append({"id": id_, "title": d["title"], "notes": d["notes"], "code": d["code"],
                    "distance": round(dist, 3)})
    return out


if __name__ == "__main__":
    import sys
    for q in sys.argv[1:] or ["a mug", "a chair", "a bookshelf with books", "a wooden table",
                               "a car wheel", "a floor lamp", "a banana"]:
        hits = retrieve(q, k=2)
        print(q, "->", [(h["id"], h["distance"]) for h in hits])

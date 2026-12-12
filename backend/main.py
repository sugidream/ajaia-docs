import html
import io
import os
import sqlite3
from contextlib import closing
from typing import Literal

import mammoth
import markdown
import nh3
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from pydantic import BaseModel, Field

app = FastAPI()
USERS = ["alice", "bob", "carol"]
ACCESS = "(owner = ? OR id IN (SELECT doc_id FROM shares WHERE username = ?))"


def run(sql, values=()):
    with closing(sqlite3.connect("app.db")) as db:
        db.row_factory = sqlite3.Row
        with db:
            cursor = db.execute(sql, values)
            rows = [dict(row) for row in cursor.fetchall()]
        return rows, cursor.lastrowid


def add_column(table, name, definition):
    if name not in [c["name"] for c in run(f"PRAGMA table_info({table})")[0]]:
        run(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")


run("CREATE TABLE IF NOT EXISTS documents (id INTEGER PRIMARY KEY, title TEXT, content TEXT)")
run("CREATE TABLE IF NOT EXISTS shares (doc_id INTEGER, username TEXT, PRIMARY KEY (doc_id, username))")
run("CREATE TABLE IF NOT EXISTS comments (id INTEGER PRIMARY KEY, doc_id INTEGER, author TEXT, text TEXT)")
add_column("documents", "owner", "TEXT DEFAULT 'alice'")
add_column("documents", "version", "INTEGER DEFAULT 1")
add_column("documents", "reviewer", "TEXT DEFAULT ''")
add_column("documents", "review_note", "TEXT DEFAULT ''")
add_column("documents", "review_status", "TEXT DEFAULT ''")
add_column("shares", "role", "TEXT DEFAULT 'edit'")


class Document(BaseModel):
    title: str = Field("Untitled document", min_length=1)
    content: str = ""


class Update(Document):
    version: int


class Share(BaseModel):
    username: str
    role: Literal["edit", "view"] = "edit"


class ReviewRequest(BaseModel):
    reviewer: str
    note: str = Field("", max_length=300)


class Review(BaseModel):
    status: Literal["approved", "changes"]
    version: int


class Comment(BaseModel):
    text: str = Field(min_length=1, max_length=500)


def current_user(x_user: str = Header("")):
    if x_user not in USERS:
        raise HTTPException(401, "Unknown user")
    return x_user


def list_shares(doc_id):
    return run("SELECT username, role FROM shares WHERE doc_id = ? ORDER BY username", (doc_id,))[0]


def list_comments(doc_id):
    return run("SELECT id, author, text FROM comments WHERE doc_id = ? ORDER BY id", (doc_id,))[0]


def find(doc_id, user):
    rows = run(f"SELECT * FROM documents WHERE id = ? AND {ACCESS}", (doc_id, user, user))[0]
    if not rows:
        raise HTTPException(404, "Document not found")
    doc = rows[0]
    if doc["owner"] == user:
        doc["role"] = "owner"
        doc["shares"] = list_shares(doc_id)
    else:
        sql = "SELECT role FROM shares WHERE doc_id = ? AND username = ?"
        doc["role"] = run(sql, (doc_id, user))[0][0]["role"]
    doc["comments"] = list_comments(doc_id)
    return doc


def find_as_owner(doc_id, user):
    doc = find(doc_id, user)
    if doc["role"] != "owner":
        raise HTTPException(403, "Only the owner can do this")
    return doc


def insert(title, content, user):
    sql = "INSERT INTO documents (title, content, owner) VALUES (?, ?, ?)"
    return find(run(sql, (title, nh3.clean(content), user))[1], user)


@app.get("/api/documents")
def list_documents(user: str = Depends(current_user)):
    return run(f"SELECT * FROM documents WHERE {ACCESS}", (user, user))[0]


@app.post("/api/documents")
def create_document(doc: Document, user: str = Depends(current_user)):
    return insert(doc.title, doc.content, user)


@app.post("/api/documents/import")
def import_document(file: UploadFile = File(...), user: str = Depends(current_user)):
    name, ext = os.path.splitext(file.filename or "")
    ext = ext.lower()
    if ext not in (".txt", ".md", ".docx"):
        raise HTTPException(400, "Only .txt, .md and .docx files are allowed")
    data = file.file.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, "File is larger than 5 MB")
    try:
        if ext == ".docx":
            content = mammoth.convert_to_html(io.BytesIO(data)).value
        elif ext == ".md":
            content = markdown.markdown(data.decode("utf-8-sig"))
        else:
            lines = data.decode("utf-8-sig").splitlines()
            content = "".join(f"<p>{html.escape(line)}</p>" for line in lines)
    except Exception:
        raise HTTPException(400, "Could not read this file")
    return insert(name or "Untitled document", content, user)


@app.get("/api/documents/{doc_id}")
def get_document(doc_id: int, user: str = Depends(current_user)):
    return find(doc_id, user)


@app.put("/api/documents/{doc_id}")
def update_document(doc_id: int, doc: Update, user: str = Depends(current_user)):
    if find(doc_id, user)["role"] == "view":
        raise HTTPException(403, "You can only view this document")
    content = nh3.clean(doc.content)
    sql = """UPDATE documents SET
        review_status = CASE WHEN review_status != '' AND content != ? THEN 'pending' ELSE review_status END,
        title = ?, content = ?, version = version + 1
        WHERE id = ? AND version = ? RETURNING id"""
    if not run(sql, (content, doc.title, content, doc_id, doc.version))[0]:
        raise HTTPException(409, "Someone else changed this document. Copy your changes, then reopen it.")
    return find(doc_id, user)


@app.post("/api/documents/{doc_id}/share")
def share_document(doc_id: int, share: Share, user: str = Depends(current_user)):
    find_as_owner(doc_id, user)
    if share.username not in USERS or share.username == user:
        raise HTTPException(400, "Choose another user")
    sql = "INSERT OR REPLACE INTO shares (doc_id, username, role) VALUES (?, ?, ?)"
    run(sql, (doc_id, share.username, share.role))
    return {"shares": list_shares(doc_id)}


@app.delete("/api/documents/{doc_id}/share/{username}")
def remove_share(doc_id: int, username: str, user: str = Depends(current_user)):
    find_as_owner(doc_id, user)
    run("DELETE FROM shares WHERE doc_id = ? AND username = ?", (doc_id, username))
    sql = "UPDATE documents SET reviewer = '', review_note = '', review_status = '' WHERE id = ? AND reviewer = ?"
    run(sql, (doc_id, username))
    return find(doc_id, user)


@app.post("/api/documents/{doc_id}/comments")
def add_comment(doc_id: int, body: Comment, user: str = Depends(current_user)):
    find(doc_id, user)  # anyone with access can comment, including view-only users
    text = body.text.strip()
    if not text:
        raise HTTPException(400, "Write a comment first")
    run("INSERT INTO comments (doc_id, author, text) VALUES (?, ?, ?)", (doc_id, user, text))
    return {"comments": list_comments(doc_id)}


@app.post("/api/documents/{doc_id}/review-request")
def request_review(doc_id: int, body: ReviewRequest, user: str = Depends(current_user)):
    find_as_owner(doc_id, user)
    if not run("SELECT 1 FROM shares WHERE doc_id = ? AND username = ?", (doc_id, body.reviewer))[0]:
        raise HTTPException(400, "Share the document with this person first")
    sql = "UPDATE documents SET reviewer = ?, review_note = ?, review_status = 'pending' WHERE id = ?"
    run(sql, (body.reviewer, body.note, doc_id))
    return find(doc_id, user)


@app.post("/api/documents/{doc_id}/review")
def review_document(doc_id: int, body: Review, user: str = Depends(current_user)):
    doc = find(doc_id, user)
    if doc["reviewer"] != user:
        raise HTTPException(403, "You are not the reviewer")
    if doc["version"] != body.version:
        raise HTTPException(409, "The document changed. Reopen it before reviewing.")
    run("UPDATE documents SET review_status = ? WHERE id = ?", (body.status, doc_id))
    return find(doc_id, user)

from pathlib import Path
from fastapi.staticfiles import StaticFiles

dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
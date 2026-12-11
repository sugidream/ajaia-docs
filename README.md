# Ajaia Docs

A small collaborative document editor.

## Features
- Create, rename, edit and save documents
- Bold, italic, underline, headings, bullet and numbered lists
- Import .txt, .md and .docx files (up to 5 MB)
- Share a document with another user
- "My documents" and "Shared with me" lists
- Demo users: alice, bob, carol

## Run locally (Windows)
Backend:

    cd backend
    python -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe -m uvicorn main:app --reload

Frontend (second terminal):

    cd frontend
    npm install
    npm run dev

Open http://localhost:5173

## Test

    cd backend
    .venv\Scripts\python.exe -m pytest

## Architecture
- Frontend: React, Vite, TipTap
- Backend: Python, FastAPI
- Database: SQLite (documents and shares tables)
- The backend checks access on every document request and cleans HTML before saving.

I focused on the core flow first: edit, save, import and share.

## Limitations
- Demo login only: anyone can pick any user
- No view-only role or unshare
- If two people edit at once, the last save wins

## Future improvements
Real login, view/edit roles, overwrite protection, autosave.

## AI use
I used an AI assistant (Claude) to write most of the code and to fix errors.
I ran it on my computer and tested it step by step.
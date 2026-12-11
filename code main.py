from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def home():
    return {"message": "Backend is working"}
import html
import io
import os

import mammoth
import markdown
import nh3
from fastapi import File, UploadFile


@app.post("/api/documents/import")
def import_document(file: UploadFile = File(...)):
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
    return create_document(Document(title=name or "Untitled document", content=nh3.clean(content)))
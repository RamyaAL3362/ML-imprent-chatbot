from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.retriever import FAQRetriever


BASE_DIR = Path(__file__).resolve().parent.parent
FAQ_PATH = BASE_DIR / "backend" / "faq_data.json"

app = FastAPI(title="FAQ Assistant API", version="1.0.0")
retriever = FAQRetriever(FAQ_PATH)


class SearchRequest(BaseModel):
    query: str


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/bootstrap")
def bootstrap() -> dict[str, Any]:
    return {
        "categories": retriever.get_categories(),
        "faq_data": retriever.categories,
    }


@app.get("/api/categories")
def categories() -> dict[str, list[str]]:
    return {"categories": retriever.get_categories()}


@app.get("/api/categories/{category}/questions")
def questions(category: str) -> dict[str, Any]:
    items = retriever.get_questions(category)
    if not items:
        raise HTTPException(status_code=404, detail="Category not found")
    return {"category": category, "questions": items}


@app.post("/api/search")
def search(request: SearchRequest) -> dict[str, Any]:
    return retriever.search(request.query)


@app.post("/api/upload")
async def upload(file: UploadFile) -> dict[str, str]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Upload a JSON or DOCX FAQ file")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in {".json", ".docx"}:
        raise HTTPException(status_code=400, detail="Upload a JSON or DOCX FAQ file")

    content = await file.read()
    upload_path = FAQ_PATH.with_suffix(suffix)
    upload_path.write_bytes(content)
    retriever.faq_path = upload_path
    try:
        retriever.reload()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"message": "FAQ file uploaded and embeddings reloaded"}


app.mount("/static", StaticFiles(directory=BASE_DIR), name="static")


@app.get("/")
def root() -> FileResponse:
    return FileResponse(BASE_DIR / "index.html")

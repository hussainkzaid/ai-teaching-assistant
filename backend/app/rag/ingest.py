"""Document ingestion pipeline for the AI Teaching Assistant.

Author: Ahmed Moataz Saad
Description: Loads PDF, DOCX, and PPTX course materials, splits them into
chunks, generates embeddings via Gemini, and stores them in ChromaDB.
"""

import hashlib
import re
import time
from pathlib import Path

import docx
import fitz  # PyMuPDF
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pptx import Presentation

from app.core.config import settings

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".pptx"}


def get_collection_name(course_id: str | int) -> str:
    raw = str(course_id).strip()
    if not raw:
        raise ValueError("course_id cannot be empty")

    cleaned = re.sub(r"[^a-zA-Z0-9._-]", "_", raw).strip("._-")
    if not cleaned:
        cleaned = hashlib.md5(raw.encode("utf-8")).hexdigest()[:12]

    return f"course_{cleaned}"[:63].rstrip("._-")


def _load_pdf(path: Path, course_id: str) -> list[Document]:
    docs: list[Document] = []
    with fitz.open(path) as pdf:
        for page_num, page in enumerate(pdf, start=1):
            text = page.get_text("text").strip()
            if text:
                docs.append(
                    Document(
                        page_content=text,
                        metadata={
                            "course_id": course_id,
                            "source": path.name,
                            "page": page_num,
                        },
                    )
                )
    return docs


def _load_docx(path: Path, course_id: str) -> list[Document]:
    doc = docx.Document(str(path))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    if not paragraphs:
        return []
    return [
        Document(
            page_content="\n".join(paragraphs),
            metadata={"course_id": course_id, "source": path.name, "page": 1},
        )
    ]


def _load_pptx(path: Path, course_id: str) -> list[Document]:
    prs = Presentation(str(path))
    docs: list[Document] = []
    for slide_num, slide in enumerate(prs.slides, start=1):
        texts = [
            shape.text_frame.text.strip()
            for shape in slide.shapes
            if shape.has_text_frame and shape.text_frame.text.strip()
        ]
        if texts:
            docs.append(
                Document(
                    page_content="\n".join(texts),
                    metadata={
                        "course_id": course_id,
                        "source": path.name,
                        "page": slide_num,
                    },
                )
            )
    return docs


def ingest_file(
    file_path: str,
    course_id: str | int,
    file_id: str | int,
) -> dict:
    clean_course_id = str(course_id).strip()
    if not clean_course_id:
        raise ValueError("course_id is required")

    clean_file_id = str(file_id).strip()
    if not clean_file_id:
        raise ValueError("file_id is required")

    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")

    ext = path.suffix.lower()
    if ext == ".pdf":
        raw_docs = _load_pdf(path, clean_course_id)
    elif ext == ".docx":
        raw_docs = _load_docx(path, clean_course_id)
    elif ext == ".pptx":
        raw_docs = _load_pptx(path, clean_course_id)
    else:
        raise ValueError(f"Unsupported file type '{ext}'. Allowed: .pdf, .docx, .pptx")

    if not raw_docs:
        return {
            "status": "empty",
            "file": path.name,
            "course_id": clean_course_id,
            "chunks_added": 0,
            "message": "No extractable text found. If this is a scanned PDF, it needs OCR.",
        }

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=100,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(raw_docs)

    if not settings.GOOGLE_API_KEY:
        raise ValueError("GOOGLE_API_KEY is missing in .env settings")

    embeddings = GoogleGenerativeAIEmbeddings(
        model=settings.EMBEDDING_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
    )

    collection_name = get_collection_name(clean_course_id)

    chunk_ids: list[str] = []
    for idx, chunk in enumerate(chunks):
        chunk.metadata["course_id"] = clean_course_id
        chunk.metadata["file_id"] = clean_file_id
        chunk.metadata["source"] = path.name
        raw_id = (
            f"{collection_name}:{clean_file_id}:{chunk.metadata.get('page', 1)}:{idx}"
        )
        chunk_ids.append(hashlib.sha256(raw_id.encode("utf-8")).hexdigest()[:32])

    vectorstore = Chroma(
        collection_name=collection_name,
        embedding_function=embeddings,
        persist_directory=settings.CHROMA_PERSIST_DIRECTORY,
    )

    batch_size = 20
    for i in range(0, len(chunks), batch_size):
        vectorstore.add_documents(
            documents=chunks[i : i + batch_size],
            ids=chunk_ids[i : i + batch_size],
        )
        if i + batch_size < len(chunks):
            time.sleep(13)

    # Clean up any leftover chunks if the same file_id was re-uploaded with fewer pages
    existing = vectorstore.get(
        where={"$and": [{"course_id": clean_course_id}, {"file_id": clean_file_id}]},
        include=[],
    )
    new_ids = set(chunk_ids)
    stale_ids = [cid for cid in existing.get("ids", []) if cid not in new_ids]
    if stale_ids:
        vectorstore.delete(ids=stale_ids)

    return {
        "status": "success",
        "file": path.name,
        "file_id": clean_file_id,
        "course_id": clean_course_id,
        "collection": collection_name,
        "chunks_added": len(chunks),
    }


def delete_file_chunks(course_id: str | int, file_id: str | int) -> int:
    """Remove every chunk of one file from its course collection. Returns how many were removed.

    Called by the backend when a doctor/TA deletes a course file. No embeddings are needed to delete.
    """
    clean_course_id = str(course_id).strip()
    clean_file_id = str(file_id).strip()
    if not clean_course_id or not clean_file_id:
        raise ValueError("course_id and file_id are required")
    if not Path(settings.CHROMA_PERSIST_DIRECTORY).is_dir():
        return 0

    vectorstore = Chroma(
        collection_name=get_collection_name(clean_course_id),
        persist_directory=settings.CHROMA_PERSIST_DIRECTORY,
    )
    existing = vectorstore.get(
        where={"$and": [{"course_id": clean_course_id}, {"file_id": clean_file_id}]},
        include=[],
    )
    ids = existing.get("ids", [])
    if ids:
        vectorstore.delete(ids=ids)
    return len(ids)


if __name__ == "__main__":
    data_dir = Path("data")
    for file in sorted(data_dir.iterdir()):
        if file.is_file() and file.suffix.lower() in SUPPORTED_EXTENSIONS:
            print(f"Processing {file.name}...")
            print(ingest_file(str(file), course_id="db_101", file_id=file.name))

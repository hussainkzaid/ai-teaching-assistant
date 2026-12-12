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

ROOT_DIR = Path(__file__).resolve().parents[3]
CHROMA_DIR = str(ROOT_DIR / "chroma_db")


def get_collection_name(course_id: str) -> str:
    """Cleaning the material name to fit ChromaDB's requirements."""
    clean = re.sub(r"[^a-zA-Z0-9_-]", "_", str(course_id).strip())
    name = f"course_{clean}"
    return name[:63] if len(name) >= 3 else f"{name}_db"


def _load_pdf(path: Path, course_id: str) -> list[Document]:
    docs = []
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
    text = "\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip())
    if not text:
        return []
    return [
        Document(
            page_content=text,
            metadata={"course_id": course_id, "source": path.name, "page": 1},
        )
    ]


def _load_pptx(path: Path, course_id: str) -> list[Document]:
    prs = Presentation(str(path))
    docs = []
    for slide_num, slide in enumerate(prs.slides, start=1):
        texts = [
            s.text.strip()
            for s in slide.shapes
            if hasattr(s, "text") and s.text.strip()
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


def ingest_file(file_path: str, course_id: str = "db_101") -> dict:
    course_id = str(course_id)
    path = Path(file_path)
    ext = path.suffix.lower()

    # 1. Read the file according to its type
    if ext == ".pdf":
        raw_docs = _load_pdf(path, course_id)
    elif ext == ".docx":
        raw_docs = _load_docx(path, course_id)
    elif ext == ".pptx":
        raw_docs = _load_pptx(path, course_id)
    elif ext == ".txt":
        text = path.read_text(encoding="utf-8").strip()
        raw_docs = (
            [
                Document(
                    page_content=text,
                    metadata={"course_id": course_id, "source": path.name, "page": 1},
                )
            ]
            if text
            else []
        )
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    # Exit immediately if the file is empty and has no text
    if not raw_docs:
        return {"status": "empty", "chunks_added": 0}

    # 2. Splitting the text into small pieces (Chunks)
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
    chunks = splitter.split_documents(raw_docs)

    # 3. Converting pieces to vectors and storing them in batches
    embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")
    collection_name = get_collection_name(course_id)
    vectorstore = Chroma(
        collection_name=collection_name,
        embedding_function=embeddings,
        persist_directory=CHROMA_DIR,
    )

    for i in range(0, len(chunks), 20):
        vectorstore.add_documents(chunks[i : i + 20])
        time.sleep(13)

    return {
        "status": "success",
        "collection": collection_name,
        "chunks_added": len(chunks),
    }


# If backend called the function ingest either than ingest_file
ingest = ingest_file

# For Testing
if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv(ROOT_DIR / ".env")
    data_dir = ROOT_DIR / "data"

    for file in data_dir.iterdir():
        if file.suffix.lower() in {".pdf", ".docx", ".pptx", ".txt"}:
            print(f"Processing {file.name}...")
            print(ingest_file(str(file), course_id="db_101"))

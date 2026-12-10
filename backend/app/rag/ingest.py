from pathlib import Path
import docx
import fitz  # PyMuPDF
from pptx import Presentation
from langchain_core.documents import Document


ROOT_DIR = Path(__file__).resolve().parents[3]
CHROMA_DIR = str(ROOT_DIR / "chroma_db")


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

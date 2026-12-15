"""Tests for RAG retrieval and course Q&A (Role 5) with a fake Chroma store and a fake model.

No API key, no network, no Chroma files. Skipped when the RAG packages are not installed.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

pytest.importorskip("langchain_core")
pytest.importorskip("langchain_chroma")
pytest.importorskip("langchain_google_genai")
pytest.importorskip("pydantic_settings")

from langchain_core.documents import Document  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402
from langchain_core.runnables import RunnableLambda  # noqa: E402

from app.rag import course_qa, retrieve as r  # noqa: E402
from app.rag.schemas import RetrievedChunk  # noqa: E402


class FakeStore:
    """Behaves like Chroma: filters by course_id before returning results."""

    def __init__(self, docs):
        self.docs = docs
        self._collection = SimpleNamespace(count=lambda: len(docs))

    def similarity_search_with_score(self, query, k, filter):
        hits = [d for d in self.docs if d.metadata.get("course_id") == filter["course_id"]]
        return [(d, 0.1 * i) for i, d in enumerate(hits[:k])]


def _doc(course, text, page=1, source="lecture.pdf"):
    return Document(page_content=text, metadata={"course_id": course, "source": source, "page": page})


@pytest.fixture
def store(monkeypatch, tmp_path):
    docs = [
        _doc("1", "A primary key uniquely identifies each row.", 4),
        _doc("1", "المفتاح الأساسي بيميز كل صف في الجدول.", 5, "محاضرة.pdf"),
        _doc("2", "Operating systems schedule processes."),
    ]
    fake = FakeStore(docs)
    monkeypatch.setattr(r, "_store", lambda course_id: fake)
    monkeypatch.setattr(r.settings, "CHROMA_PERSIST_DIRECTORY", str(tmp_path))
    return fake


def test_retrieve_only_returns_the_course(store):
    chunks = r.retrieve("primary key", "1", k=5)
    assert chunks and all(c.course_id == "1" for c in chunks)
    assert {c.page for c in chunks} == {4, 5}


def test_retrieve_other_course_is_isolated(store):
    chunks = r.retrieve("primary key", "2", k=5)
    assert [c.content for c in chunks] == ["Operating systems schedule processes."]


def test_retrieve_arabic_question(store):
    chunks = r.retrieve("يعني إيه المفتاح الأساسي؟", "1", k=5)
    assert any("المفتاح" in c.content for c in chunks)


def test_retrieve_documents_shape_for_content_generation(store):
    docs = r.retrieve_documents(1, "primary key", 2)  # (course_id, query, k), course id may be a number
    assert all(isinstance(d, Document) for d in docs)
    assert docs[0].metadata["source"] == "lecture.pdf" and docs[0].metadata["page"] == 4


def test_retrieve_rejects_bad_input(store):
    with pytest.raises(ValueError):
        r.retrieve("", "1")
    with pytest.raises(ValueError):
        r.retrieve("q", "1", k=0)


def _llm(text):
    return RunnableLambda(lambda _: AIMessage(content=text))


def _chunks(*_args, **_kw):
    return [RetrievedChunk(content="A primary key uniquely identifies each row.", course_id="1",
                           source="lecture.pdf", page=4)]


def test_answer_with_citation():
    out = course_qa.answer_question("What is a primary key?", "1", llm=_llm("It identifies each row [S1]."),
                                    retriever=_chunks)
    assert out.status == "answered" and out.citations[0].page == 4


def test_unsupported_question_says_not_found():
    out = course_qa.answer_question("Who won the match?", "1", llm=_llm("INSUFFICIENT_EVIDENCE"),
                                    retriever=_chunks)
    assert out.status == "insufficient_evidence" and not out.citations


def test_made_up_citation_is_rejected():
    out = course_qa.answer_question("What is a primary key?", "1", llm=_llm("It is unique [S7]."),
                                    retriever=_chunks)
    assert out.status == "insufficient_evidence"


def test_no_chunks_means_not_found():
    out = course_qa.answer_question("anything", "1", llm=_llm("x [S1]"), retriever=lambda *a, **k: [])
    assert out.status == "insufficient_evidence" and out.retrieved_chunks_count == 0

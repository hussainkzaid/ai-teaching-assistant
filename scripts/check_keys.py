"""Check that the model keys in .env work: one Groq structured call and one Gemini embedding.
Run: python scripts/check_keys.py (or check_keys.bat on Windows)."""
import os
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend"))
from app.core.config import settings
print("provider:", settings.DEFAULT_LLM_PROVIDER, settings.GROQ_MODEL, "groq key:", bool(settings.GROQ_API_KEY), "google key:", bool(settings.GOOGLE_API_KEY), flush=True)
from app.agents.llm import get_llm
from pydantic import BaseModel
class A(BaseModel):
    answer: str
try:
    r = get_llm("grading").with_structured_output(A).invoke("Reply with answer='ok'")
    print("groq:", r, flush=True)
except Exception as e: print("groq ERR", type(e).__name__, str(e)[:300].replace("\n"," "), flush=True)
try:
    from langchain_google_genai import GoogleGenerativeAIEmbeddings
    v = GoogleGenerativeAIEmbeddings(model=settings.EMBEDDING_MODEL, google_api_key=settings.GOOGLE_API_KEY).embed_query("primary key")
    print("gemini embedding dims:", len(v), flush=True)
except Exception as e: print("gemini ERR", type(e).__name__, str(e)[:300].replace("\n"," "), flush=True)

"""Manual check from the terminal (asks you to type a question). Not a pytest test.

Run from the repo root:  python scripts/try_retrieval.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.rag.retrieve import retrieve


def main():

    print("=" * 60)
    print("DATABASE TEACHING ASSISTANT")
    print("RETRIEVAL TEST")
    print("=" * 60)

    course_id = "db_101"

    question = input("\nEnter your question: ").strip()

    if not question:
        print("Question cannot be empty.")
        return

    print("\nSearching course documents...\n")

    try:
        results = retrieve(
            query=question,
            course_id=course_id,
            k=5
        )

        print(f"Retrieved chunks: {len(results)}")

        if not results:
            print("\nNo matching course chunks were returned.")
            print("Check the course ID and Chroma collection.")
            return

        for index, chunk in enumerate(results, start=1):

            print("\n" + "=" * 60)
            print(f"CHUNK {index}")
            print("=" * 60)

            print(f"Course ID: {chunk.course_id}")
            print(f"Source: {chunk.source}")
            print(f"Page: {chunk.page}")
            print(f"Distance: {chunk.distance}")

            print("\nContent:")
            print(chunk.content)

    except Exception as error:
        print("\nRetrieval failed!")
        print(type(error).__name__)
        print(str(error))

        if error.__cause__:
            print("Underlying error:", error.__cause__)


if __name__ == "__main__":
    main()

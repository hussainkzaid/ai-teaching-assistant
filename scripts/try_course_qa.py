"""Manual check from the terminal (asks you to type a question). Not a pytest test.

Run from the repo root:  python scripts/try_course_qa.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.rag.course_qa import answer_question


def main():

    print("=" * 60)
    print("DATABASE TEACHING ASSISTANT")
    print("COURSE Q&A TEST")
    print("=" * 60)

    course_id = "db_101"

    while True:

        question = input(
            "\nAsk a question (or type exit): "
        ).strip()

        if question.lower() == "exit":
            break

        if not question:
            print("Please enter a question.")
            continue

        try:

            response = answer_question(
                question=question,
                course_id=course_id,
                k=5
            )

            print("\n" + "=" * 60)
            print("AI ANSWER")
            print("=" * 60)

            print(response.answer)

            print("\nStatus:", response.status)

            print(
                "Retrieved chunks:",
                response.retrieved_chunks_count
            )

            print("\nCITATIONS")

            if response.citations:

                for citation in response.citations:

                    print(f"\n[{citation.id}]")
                    print("Source:", citation.source)
                    print("Page:", citation.page)
                    print("Course:", citation.course_id)

            else:
                print("No citations available.")

        except Exception as error:

            print("\nQ&A failed!")
            print(type(error).__name__)
            print(str(error))

            if error.__cause__:
                print("Underlying error:", error.__cause__)


if __name__ == "__main__":
    main()

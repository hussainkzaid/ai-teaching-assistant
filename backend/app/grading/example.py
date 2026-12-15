"""Run a small SQL Judge example using a trusted in-memory fixture.

Run from the backend folder:  python -m app.grading.example
"""

from app.grading import SQLJudge, SQLTestCase


def main() -> None:
    """Demonstrate weighted, result-based grading."""
    test_cases = (
        SQLTestCase(
            name="department_counts",
            setup_sql="""
                CREATE TABLE students (
                    student_id INTEGER PRIMARY KEY,
                    department TEXT NOT NULL
                );
                INSERT INTO students (student_id, department) VALUES
                    (1, 'CS'),
                    (2, 'CS'),
                    (3, 'IS');
            """,
            expected_rows=(("CS", 2), ("IS", 1)),
            weight=2.0,
        ),
        SQLTestCase(
            name="department_sorting",
            setup_sql="""
                CREATE TABLE students (
                    student_id INTEGER PRIMARY KEY,
                    department TEXT NOT NULL
                );
                INSERT INTO students (student_id, department) VALUES
                    (1, 'CS'),
                    (2, 'CS'),
                    (3, 'IS');
            """,
            expected_rows=(("CS", 2), ("IS", 1)),
            ordered=True,
            weight=1.0,
        ),
    )

    judge = SQLJudge(test_cases)
    result = judge.grade(
        "SELECT department, COUNT(*) FROM students "
        "GROUP BY department ORDER BY department"
    )

    print(f"Suggested score: {result.score_percent:.2f}%")
    print(f"Passed tests: {result.passed_cases}/{result.total_cases}")
    print(f"Human review required: {result.requires_human_review}")
    for case in result.case_results:
        print(f"Test {case.case_number}: {case.status} - {case.feedback}")


if __name__ == "__main__":
    main()

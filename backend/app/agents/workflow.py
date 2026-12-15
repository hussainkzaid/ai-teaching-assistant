"""AI workflow (orchestrator)

Owner: Role 1 - Project Lead / Architect
Does: One entry point that runs any AI task and returns a result. No database access:
the API layer reads what is needed, calls run_task, and saves the result.

    run_task("create_content", ContentRequest dict)        -> ContentDraft dict      (Role 6)
    run_task("create_presentation", PresentationRequest)   -> PresentationDraft dict (Role 6)
    run_task("grade_text", {...})                          -> suggested grade        (Role 7)
    run_task("grade_sql", {...})                           -> suggested grade        (Role 7)
    run_task("grade_submission", {content, answers})       -> suggested grade for a whole submission

run_task is async (the Backend awaits it); the model calls run in a worker thread.
"generate_content" is accepted as another name for "create_content".

A suggested grade is always a suggestion: a doctor or TA must approve it.
"""

from __future__ import annotations

import asyncio
from typing import Any


class WorkflowError(RuntimeError):
    """An AI task could not run (model error, bad model output, missing module)."""


async def run_task(task: str, context: dict[str, Any]) -> dict[str, Any]:
    return await asyncio.to_thread(_run_task_sync, task, context)


def _run_task_sync(task: str, context: dict[str, Any]) -> dict[str, Any]:
    task = TASK_ALIASES.get(task, task)
    if task in ("create_content", "create_presentation") and "course_id" in context:
        context = {**context, "course_id": str(context["course_id"])}  # Role 6 schemas use a string id
    try:
        if task == "create_content":
            from app.agents.content_generation import run_content_task

            return run_content_task("content", context)
        if task == "create_presentation":
            from app.agents.content_generation import run_content_task

            return run_content_task("presentation", context)
        if task == "grade_text":
            return _grade_text(**context)
        if task == "grade_sql":
            return _grade_sql(**context)
        if task == "grade_submission":
            return _grade_submission(**context)
    except WorkflowError:
        raise
    except ImportError as err:
        raise WorkflowError(f"Module not available yet: {err.name}") from err
    except Exception as err:  # model / network / validation errors become one error type for the API
        raise WorkflowError(f"{type(err).__name__}: {err}") from err
    raise WorkflowError(f"Unknown task '{task}'")


TASK_ALIASES = {"generate_content": "create_content", "generate_presentation": "create_presentation"}


def _scale(percent: float, max_points: float) -> float:
    """Round to the nearest quarter point, inside 0..max_points."""
    value = round(max_points * max(0.0, min(100.0, percent)) / 100 * 4) / 4
    return min(value, max_points)


def _grade_text(question: str, answer: str, max_points: float,
                rubric: list[dict] | None = None) -> dict[str, Any]:
    if not (answer or "").strip():
        return {"score": 0.0, "feedback": "No answer.", "explanation": "Empty answer.",
                "details": {"criteria": []}, "grader": "ai_text", "model_name": None}

    from app.agents.llm import get_llm, model_name
    from app.grading import RubricCriterion, TextGrader, TextSubmission

    rubric = rubric or [{"criterion": "Correct and complete answer", "points": max_points}]
    criteria = tuple(
        RubricCriterion(criterion_id=f"c{i}", description=str(r["criterion"]), max_points=float(r["points"]))
        for i, r in enumerate(rubric, start=1)
    )
    result = TextGrader(get_llm("grading")).grade(TextSubmission(question=question, answer=answer, rubric=criteria))
    by_id = {c.criterion_id: c for c in criteria}
    breakdown = [
        {"criterion": by_id[c.criterion_id].description, "points": c.max_points,
         "awarded": c.awarded_points, "explanation": c.explanation}
        for c in result.criteria
    ]
    return {
        "score": _scale(result.score_percent, max_points),
        "feedback": result.reviewer_summary,
        "explanation": result.reviewer_summary,
        "details": {"criteria": breakdown},
        "grader": "ai_text",
        "model_name": model_name(),
    }


def _grade_sql(query: str, max_points: float, test_case: dict[str, Any]) -> dict[str, Any]:
    from app.grading import SQLJudge, SQLTestCase

    case = SQLTestCase(
        name=test_case["name"],
        setup_sql=test_case["setup_sql"],
        expected_rows=tuple(tuple(row) for row in test_case["expected_rows"]),
        ordered=bool(test_case.get("ordered", False)),
    )
    result = SQLJudge([case]).grade(query or "")
    feedback = "; ".join(c.feedback for c in result.case_results) or "No result."
    return {
        "score": _scale(result.score_percent, max_points),
        "feedback": feedback,
        "explanation": f"{result.passed_cases}/{result.total_cases} test cases passed.",
        "details": {"cases": [{"case": c.case_number, "status": c.status, "passed": c.passed,
                               "feedback": c.feedback} for c in result.case_results]},
        "grader": "ai_sql",
        "model_name": None,
    }


def _norm(text: Any) -> str:
    return " ".join(str(text or "").strip().casefold().split()).rstrip(".")


def _grade_submission(content: dict[str, Any], answers: list[dict[str, Any]],
                      sql_cases: dict[str, dict] | None = None) -> dict[str, Any]:
    """Suggested grade for one submission of a Role 6 draft.
    content = ContentDraft dict (questions with id, question_type, model_answer, rubric, points).
    answers = [{"question_id": ..., "answer": ...}].
    mcq / true_false are compared to the model answer; short_answer / essay go to the text grader;
    sql is graded with sql_cases[question_id] (expected rows saved when the content was approved);
    without a test case it gets 0 and needs_review for the doctor/TA."""
    given = {str(a.get("question_id")): a.get("answer", "") for a in answers}
    items, total = [], 0.0
    for q in content.get("questions", []):
        qid, qtype, mx = str(q.get("id")), q.get("question_type"), float(q.get("points") or 0)
        answer = given.get(qid, "")
        if qtype in ("mcq", "true_false"):
            ok = _norm(answer) != "" and _norm(answer) == _norm(q.get("model_answer"))
            item = {"question_id": qid, "score": mx if ok else 0.0, "max": mx,
                    "feedback": "Correct." if ok else "Not correct."}
        elif qtype in ("short_answer", "essay"):
            r = _grade_text(question=q.get("question_text", ""), answer=answer, max_points=mx,
                            rubric=q.get("rubric"))
            item = {"question_id": qid, "score": r["score"], "max": mx, "feedback": r["feedback"],
                    "breakdown": r["details"].get("criteria", [])}
        elif qtype == "sql" and (sql_cases or {}).get(qid):
            r = _grade_sql(query=answer, max_points=mx, test_case=sql_cases[qid])
            item = {"question_id": qid, "score": r["score"], "max": mx, "feedback": r["feedback"]}
        else:
            item = {"question_id": qid, "score": 0.0, "max": mx, "needs_review": True,
                    "feedback": "SQL answer: grade it by hand or with the course SQL tables."}
        total += item["score"]
        items.append(item)
    return {
        "score": total,
        "feedback": "\n".join(f"{i['question_id']}: {i['feedback']}" for i in items),
        "details": items,
    }

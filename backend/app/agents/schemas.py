"""
schemas.py
==========
Shared data contracts for the AI content-generation pipeline.

Ownership
---------
Role 6 (Content Generation) and Role 7 (Grading) share this file.
Any change here must be agreed by BOTH owners first.

Data flow
---------
    Doctor (UI / Role 2)
        -> ContentRequest
        -> generate_draft()          (Role 6)
        -> ContentDraft              (always status="draft")
        -> Question.to_grading_key() -> GradingKey   (Role 7)

Design notes
------------
* The LLM only ever sees GeneratedDraft / GeneratedQuestion.
  System fields (id, timestamps, warnings, status, enriched sources,
  difficulty, points) are added in code so the model can never invent
  or overwrite them.
* All enums are Literal so invalid values are rejected at validation.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, Field, computed_field, model_validator


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------
Difficulty = Literal["easy", "medium", "hard"]
QuestionType = Literal["mcq", "true_false", "short_answer", "essay", "sql"]
ContentType = Literal["quiz", "exam", "assignment"]
Language = Literal["auto", "en", "ar"]  # "auto" = same language as the course files


# ---------------------------------------------------------------------------
# Building blocks the LLM is allowed to fill
# ---------------------------------------------------------------------------
class SourceRef(BaseModel):
    """
    Source of a question.
    The model only fills `source_id` (exactly as it appears in the retrieved context).
    Our code later enriches file_name / page / snippet.
    """
    source_id: str = Field(
        description="Id of the context chunk, exactly as written in the context (e.g. 'S2')."
    )
    # Filled by our code, never by the model
    file_name: Optional[str] = Field(default=None, description="Leave empty.")
    page: Optional[int] = Field(default=None, description="Leave empty.")
    snippet: Optional[str] = Field(default=None, description="Leave empty.")


class RubricItem(BaseModel):
    """One checkable grading criterion. Role 7 grades criterion by criterion."""
    criterion: str = Field(
        min_length=3,
        description="A concrete, checkable statement a correct answer must satisfy.",
    )
    points: float = Field(gt=0, description="Points awarded for this criterion.")


class GeneratedQuestion(BaseModel):
    """
    Exactly what the LLM is asked to produce.
    No system-assigned fields (id, difficulty, points, timestamps, etc.).
    """
    question_text: str = Field(min_length=10, description="Self-contained question text.")
    question_type: QuestionType
    options: list[str] = Field(
        default_factory=list,
        description="Exactly 4 distinct choices for 'mcq'; empty for every other type.",
    )
    model_answer: str = Field(
        min_length=1,
        description=(
            "Reference answer. "
            "For mcq: the exact text of the correct option. "
            "For sql: the correct query only."
        ),
    )
    rubric: list[RubricItem] = Field(
        min_length=1,
        description="Grading criteria. Their points will be rescaled to the question total.",
    )
    # Optional — the system will override this with the shared sandbox if present
    sql_setup: Optional[str] = Field(
        default=None,
        description=(
            "Only for sql questions: optional CREATE TABLE + INSERT statements. "
            "If a shared sql_schema_ddl exists, this will be ignored."
        ),
    )
    sources: list[SourceRef] = Field(min_length=1)

    @model_validator(mode="after")
    def check_consistency(self) -> "GeneratedQuestion":
        """
        Structural rules only.

        NOTE: the rubric-points total is deliberately NOT checked here. LLMs
        often get this arithmetic wrong, and raising at parse time would throw
        away the WHOLE draft because of one question. The total is repaired
        afterwards by `normalize_rubric_points()` (called from content_generation).
        """
        # 1. MCQ rules
        if self.question_type == "mcq":
            if len(self.options) != 4 or len(set(self.options)) != 4:
                raise ValueError("mcq requires exactly 4 different options")
            if self.model_answer not in self.options:
                raise ValueError("mcq model_answer must be one of the options")

        # 2. true_false — relaxed so content_generation can fix options later
        elif self.question_type == "true_false":
            # Allow empty or ["True", "False"]. Anything else will be fixed downstream.
            if self.options and self.options != ["True", "False"]:
                # We no longer raise — just let the fixer handle it
                pass

        # 3. Other types must not have options
        elif self.options:
            raise ValueError("options are only allowed for mcq and true_false")

        return self

    def normalize_rubric_points(self, target_points: float) -> bool:
        """
        Make the rubric points add up to `target_points` by rescaling.

        Returns True if the rubric had to be changed (so the caller can warn).
        """
        total = sum(item.points for item in self.rubric)
        if math.isclose(total, target_points, abs_tol=1e-6):
            return False

        factor = target_points / total
        scaled = [round(item.points * factor, 2) for item in self.rubric]
        # Fix rounding gap on the last item
        scaled[-1] = round(scaled[-1] + (target_points - sum(scaled)), 2)
        for item, new_points in zip(self.rubric, scaled):
            item.points = new_points
        return True


class GeneratedDraft(BaseModel):
    """Structured output requested from the LLM."""
    title: str = Field(description="Short title for the quiz / exam / assignment.")
    questions: list[GeneratedQuestion] = Field(min_length=1)


# ---------------------------------------------------------------------------
# System-enriched objects
# ---------------------------------------------------------------------------
class GradingKey(BaseModel):
    """
    ROLE 7 CONTRACT: everything the grader needs to grade one question.
    """
    question_id: str
    question_type: QuestionType
    question_text: str
    model_answer: str
    rubric: list[RubricItem]
    max_points: float
    sql_setup: Optional[str] = None


class Question(GeneratedQuestion):
    """Validated question with system-owned fields."""
    id: str = Field(description="Stable identifier assigned by the system")
    difficulty: Difficulty
    points: float = Field(gt=0)

    @computed_field
    @property
    def total_points(self) -> float:
        return self.points

    def to_grading_key(self) -> GradingKey:
        return GradingKey(
            question_id=self.id,
            question_type=self.question_type,
            question_text=self.question_text,
            model_answer=self.model_answer,
            rubric=self.rubric,
            max_points=self.points,
            sql_setup=self.sql_setup,
        )


# ---------------------------------------------------------------------------
# Request & Final Draft
# ---------------------------------------------------------------------------
class ContentRequest(BaseModel):
    """Request built by the UI (Role 2) and forwarded by the backend (Role 3)."""
    course_id: str = Field(description="Course identifier, used to filter retrieval")
    topic: str = Field(min_length=2, max_length=200)
    content_type: ContentType
    difficulty: Difficulty = "medium"
    num_questions: int = Field(default=5, ge=1, le=30)
    question_types: list[QuestionType] = Field(min_length=1)
    points_per_question: float = Field(default=2.0, gt=0)

    language: Language = Field(default="auto", description="Output language")
    extra_instructions: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Free-text notes from the doctor",
    )
    sql_schema_ddl: Optional[str] = Field(
        default=None,
        description="CREATE TABLE statements of the SQL sandbox (provided by Role 7)",
    )

    @model_validator(mode="after")
    def _require_schema_for_sql(self) -> "ContentRequest":
        if "sql" in self.question_types and not self.sql_schema_ddl:
            raise ValueError(
                "SQL questions require `sql_schema_ddl` (provided by Role 7)"
            )
        return self


class ContentDraft(BaseModel):
    """Final output of the generation module. Always a draft."""
    status: Literal["draft"] = "draft"
    course_id: str
    title: str
    content_type: ContentType
    topic: str
    difficulty: Difficulty
    requested_questions: int
    questions: list[Question]
    warnings: list[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    request: Optional[ContentRequest] = None

    @computed_field
    @property
    def total_points(self) -> float:
        return sum(q.points for q in self.questions)

    def to_markdown(self) -> str:
        lines = [
            f"# {self.title}",
            (
                f"*{self.status.upper()} | {self.content_type} | {self.topic} | "
                f"{self.difficulty} | {self.total_points:g} pts*"
            ),
            "",
        ]
        if self.warnings:
            lines.append("> **Notes for the reviewer:**")
            lines += [f"> - {w}" for w in self.warnings]
            lines.append("")

        for i, q in enumerate(self.questions, 1):
            lines.append(f"## Q{i} ({q.question_type}, {q.points:g} pts)")
            lines.append(q.question_text)

            if q.options:
                for letter, option in zip("ABCDEFGH", q.options):
                    lines.append(f"- {letter}. {option}")

            lines += ["", f"**Model answer:** {q.model_answer}", "", "**Rubric:**"]
            lines += [f"- {r.criterion} ({r.points:g})" for r in q.rubric]

            sources = ", ".join(
                s.source_id
                + (f" ({s.file_name}" if s.file_name else "")
                + (f" p.{s.page}" if s.page is not None else "")
                + (")" if s.file_name else "")
                for s in q.sources
            )
            lines += ["", f"**Sources:** {sources}", ""]

        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Presentation (unchanged)
# ---------------------------------------------------------------------------
class GeneratedSlide(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    bullets: list[str] = Field(min_length=2, max_length=6)
    speaker_notes: str = Field(default="")
    sources: list[SourceRef] = Field(min_length=1)


class GeneratedPresentation(BaseModel):
    title: str
    slides: list[GeneratedSlide] = Field(min_length=1)


class Slide(GeneratedSlide):
    id: str
    number: int = Field(ge=1)


class PresentationRequest(BaseModel):
    course_id: str
    topic: str = Field(min_length=2, max_length=200)
    num_slides: int = Field(default=8, ge=3, le=30)
    language: Language = Field(default="auto")
    extra_instructions: Optional[str] = Field(default=None, max_length=500)


class PresentationDraft(BaseModel):
    status: Literal["draft"] = "draft"
    course_id: str
    title: str
    topic: str
    requested_slides: int
    slides: list[Slide]
    warnings: list[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    request: Optional[PresentationRequest] = None

    def to_markdown(self) -> str:
        lines = [f"# {self.title}", f"*{self.status.upper()} | {self.topic} | {len(self.slides)} slides*", ""]
        if self.warnings:
            lines.append("> **Notes for the reviewer:**")
            lines += [f"> - {w}" for w in self.warnings]
            lines.append("")
        for s in self.slides:
            lines.append(f"## Slide {s.number}: {s.title}")
            lines += [f"- {b}" for b in s.bullets]
            if s.speaker_notes:
                lines += ["", f"**Speaker notes:** {s.speaker_notes}"]
            refs = ", ".join(r.source_id for r in s.sources)
            lines += ["", f"**Sources:** {refs}", ""]
        return "\n".join(lines)
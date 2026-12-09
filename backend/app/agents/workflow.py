"""AI workflow (orchestrator)

Owner: Role 1 - Project Lead / Architect
Does: One entry point that runs any AI task and returns a draft. No direct database access.

TODO:
- run_task(task, context) -> draft
- route: create_content | course_qa | grade_text | grade_sql
- LangGraph only if a multi-step flow is needed
"""

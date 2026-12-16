"""Student: solve an approved quiz / exam / assignment, read approved slides, see results."""
import streamlit as st

from api_client import ApiError
from ui import badge, chips, get_lang, require_login, setup_page, sub_title, tr

setup_page(tr("مهام الطالب", "My Tasks"), ":material/assignment:")
api = require_login(("student",))

TYPE_NAMES = {
    "mcq": tr("اختيار من متعدد", "Multiple Choice"),
    "true_false": tr("صح / خطأ", "True / False"),
    "short_answer": tr("إجابة قصيرة", "Short Answer"),
    "essay": tr("مقالي", "Essay"),
    "sql": "SQL",
}
CONTENT_NAMES = {
    "quiz": tr("كويز", "Quiz"),
    "exam": tr("امتحان", "Exam"),
    "assignment": tr("واجب", "Assignment"),
}

st.title(tr("مهامي الدراسية", "My Tasks"))

tasks = api.tasks()
subs = api.my_submissions()
by_record = {s["record_id"]: s for s in subs}
quizzes = [t for t in tasks if t["kind"] == "content"]
decks = [t for t in tasks if t["kind"] == "presentation"]


def get_total_points(d: dict) -> float:
    total = d.get("total_points")
    if total is None:
        total = sum(q.get("points", 0) for q in d.get("questions", []))
    return total


def solve(task: dict):
    d = task["draft"]
    back_icon = ":material/arrow_forward:" if get_lang() == "ar" else ":material/arrow_back:"
    if st.button(tr("العودة إلى قائمة المهام", "Back to Tasks"), icon=back_icon):
        st.session_state.pop("task_id", None)
        st.rerun()
    st.markdown(f"## {d['title']}")
    chips([
        (tr("النوع", "Type"), CONTENT_NAMES[d["content_type"]]),
        (tr("عدد الأسئلة", "Questions"), len(d["questions"])),
        (tr("الدرجة الكلية", "Total Points"), f"{get_total_points(d):g}"),
    ])
    answers = {}
    with st.form(f"solve_{task['id']}"):
        for i, q in enumerate(d["questions"], 1):
            with st.container(border=True):
                st.markdown(
                    f"<div class='sec-title'>{tr(f'السؤال {i}', f'Question {i}')}</div>"
                    f"<div class='muted'>{TYPE_NAMES[q['question_type']]} · {q['points']:g} {tr('درجة', 'pts')}</div>",
                    unsafe_allow_html=True,
                )
                st.markdown(q["question_text"])
                key = f"ans_{task['id']}_{q['id']}"
                if q["question_type"] in ("mcq", "true_false"):
                    answers[q["id"]] = st.radio(
                        tr("إجابتك", "Your Answer"),
                        q["options"],
                        index=None,
                        key=key,
                        label_visibility="collapsed",
                    )
                elif q["question_type"] == "sql":
                    answers[q["id"]] = st.text_area(
                        tr("استعلام SQL", "SQL Query"),
                        key=key,
                        height=100,
                        placeholder="SELECT ...",
                    )
                else:
                    answers[q["id"]] = st.text_area(
                        tr("إجابتك", "Your Answer"),
                        key=key,
                        height=120,
                        label_visibility="collapsed",
                        placeholder=tr("اكتب إجابتك هنا...", "Write your answer here..."),
                    )
        submitted = st.form_submit_button(tr("تسليم الإجابات", "Submit Answers"), type="primary")
    if submitted:
        empty = [i for i, q in enumerate(d["questions"], 1) if not (answers.get(q["id"]) or "").strip()]
        if empty:
            sep = "، " if get_lang() == "ar" else ", "
            st.error(
                tr("توجد أسئلة لم تتم الإجابة عليها: ", "Unanswered questions remaining: ")
                + sep.join(str(i) for i in empty)
            )
        else:
            try:
                api.submit_answers(task["id"], answers)
                st.session_state.pop("task_id", None)
                st.session_state["just_submitted"] = True
                st.rerun()
            except ApiError as err:
                st.error(str(err))


def results(task: dict, sub: dict):
    d = task["draft"]
    graded = [r for r in sub["results"].values() if r["status"] == "graded"]
    pending = len(sub["results"]) - len(graded)
    got, out_of = sum(r["score"] for r in graded), sum(r["max"] for r in graded)
    with st.container(border=True):
        st.markdown(f"### {d['title']}")
        chips([
            (tr("الدرجة المعتمدة", "Graded Score"), f"{got:g} / {out_of:g}"),
            (tr("بانتظار التصحيح", "Pending Grading"), tr(f"{pending} سؤال", f"{pending} Qs")),
        ])
        if pending:
            st.info(
                tr(
                    "الأسئلة المقالية وأسئلة SQL والإجابات القصيرة تخضع للتصحيح المبدئي ثم مراجعة عضو هيئة التدريس قبل اعتماد الدرجة النهائية.",
                    "Essay, SQL, and short-answer questions undergo AI evaluation followed by instructor review before final grades are published.",
                )
            )
    for i, q in enumerate(d["questions"], 1):
        r = sub["results"][q["id"]]
        with st.container(border=True):
            st.markdown(
                f"**{tr(f'السؤال {i}', f'Question {i}')}** · {TYPE_NAMES[q['question_type']]}  {badge(r['status'])}",
                unsafe_allow_html=True,
            )
            st.markdown(q["question_text"])
            sub_title(tr("إجابتك", "Your Answer"))
            st.code(sub["answers"].get(q["id"], ""), language="sql" if q["question_type"] == "sql" else None)
            if r["status"] in ("graded", "ai_graded"):
                prov_note = (
                    tr(" (درجة مبدئية قيد المراجعة)", " (Provisional, under review)")
                    if r["status"] == "ai_graded"
                    else ""
                )
                st.markdown(f"{tr('الدرجة:', 'Score:')} **{r['score']:g} / {r['max']:g}**{prov_note}")
                if r.get("feedback"):
                    sub_title(tr("ملاحظات المصحح", "Instructor Feedback"))
                    st.markdown(r["feedback"])


tab_tasks, tab_results, tab_slides = st.tabs([
    tr("المهام المتاحة", "Available Tasks"),
    tr("نتائجي", "My Results"),
    tr("العروض التقديمية", "Presentations"),
])

with tab_tasks:
    if st.session_state.pop("just_submitted", False):
        st.success(
            tr(
                "تم تسليم إجاباتك بنجاح. يمكنك متابعة النتيجة من تبويب «نتائجي».",
                "Your answers have been submitted. Check your scores in the «My Results» tab.",
            )
        )
    current = next((t for t in quizzes if t["id"] == st.session_state.get("task_id")), None)
    if current:
        solve(current)
    elif not quizzes:
        st.info(tr("لا توجد مهام متاحة حالياً.", "No tasks available right now."))
    else:
        for t in quizzes:
            d = t["draft"]
            done = t["id"] in by_record
            with st.container(border=True):
                a, b = st.columns([4, 1])
                a.markdown(f"**{d['title']}**")
                a.markdown(
                    f"<span class='muted'>{CONTENT_NAMES[d['content_type']]} · {len(d['questions'])} {tr('سؤال', 'Qs')} · "
                    f"{get_total_points(d):g} {tr('درجة', 'pts')}</span>",
                    unsafe_allow_html=True,
                )
                if done:
                    b.markdown(f'<span class="badge b-approved">{tr("تم التسليم", "Submitted")}</span>', unsafe_allow_html=True)
                elif b.button(tr("ابدأ الحل", "Start"), key=f"start_{t['id']}", type="primary", icon=":material/play_arrow:"):
                    st.session_state["task_id"] = t["id"]
                    st.rerun()

with tab_results:
    done_tasks = [t for t in quizzes if t["id"] in by_record]
    if not done_tasks:
        st.info(tr("لم تقم بتسليم أي مهام بعد.", "You haven't submitted any tasks yet."))
    else:
        pick = st.selectbox(
            tr("اختر المهمة", "Select Task"),
            [t["id"] for t in done_tasks],
            format_func=lambda i: next(t["draft"]["title"] for t in done_tasks if t["id"] == i),
        )
        results(next(t for t in done_tasks if t["id"] == pick), by_record[pick])

with tab_slides:
    if not decks:
        st.info(tr("لا توجد عروض تقديمية متاحة حالياً.", "No presentations available yet."))
    for t in decks:
        d = t["draft"]
        with st.expander(f"{d['title']} · {len(d['slides'])} {tr('شريحة', 'slides')}"):
            for s in d["slides"]:
                with st.container(border=True):
                    st.markdown(f"**{s['number']}. {s['title']}**")
                    for b in s["bullets"]:
                        st.markdown(f"- {b}")
                    if s.get("speaker_notes"):
                        st.markdown(f"<span class='muted'>{s['speaker_notes']}</span>", unsafe_allow_html=True)
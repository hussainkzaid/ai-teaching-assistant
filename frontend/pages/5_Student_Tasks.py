"""Student: solve an approved quiz / exam / assignment, read approved slides, see results."""
import streamlit as st

from api_client import ApiError
from ui import badge, chips, require_login, section, setup_page, sub_title

setup_page("مهام الطالب", "📝")
api = require_login(("student",))

TYPE_NAMES = {"mcq": "اختيار من متعدد", "true_false": "صح / غلط", "short_answer": "إجابة قصيرة",
              "essay": "مقال", "sql": "SQL"}
CONTENT_NAMES = {"quiz": "كويز", "exam": "امتحان", "assignment": "واجب"}

st.title("📝 مهامي")

tasks = api.tasks()
subs = api.my_submissions()
by_record = {s["record_id"]: s for s in subs}
quizzes = [t for t in tasks if t["kind"] == "content"]
decks = [t for t in tasks if t["kind"] == "presentation"]


def solve(task: dict):
    d = task["draft"]
    if st.button("← رجوع للمهام"):
        st.session_state.pop("task_id", None)
        st.rerun()
    st.markdown(f"## {d['title']}")
    chips([("النوع", CONTENT_NAMES[d["content_type"]]), ("عدد الأسئلة", len(d["questions"])),
           ("الدرجة الكلية", f"{d.get('total_points', sum(q.get('points', 0) for q in d['questions'])):g}")])
    answers = {}
    with st.form(f"solve_{task['id']}"):
        for i, q in enumerate(d["questions"], 1):
            with st.container(border=True):
                st.markdown(f"<div class='sec-title'>سؤال {i}</div>"
                            f"<div class='muted'>{TYPE_NAMES[q['question_type']]} · {q['points']:g} درجة</div>",
                            unsafe_allow_html=True)
                st.markdown(q["question_text"])
                key = f"ans_{task['id']}_{q['id']}"
                if q["question_type"] in ("mcq", "true_false"):
                    answers[q["id"]] = st.radio("إجابتك", q["options"], index=None, key=key,
                                                label_visibility="collapsed")
                elif q["question_type"] == "sql":
                    answers[q["id"]] = st.text_area("استعلام SQL", key=key, height=100,
                                                    placeholder="SELECT ...")
                else:
                    answers[q["id"]] = st.text_area("إجابتك", key=key, height=120,
                                                    label_visibility="collapsed")
        submitted = st.form_submit_button("تسليم", type="primary")
    if submitted:
        empty = [i for i, q in enumerate(d["questions"], 1) if not (answers.get(q["id"]) or "").strip()]
        if empty:
            st.error("لسه فيه أسئلة من غير إجابة: " + "، ".join(str(i) for i in empty))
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
        chips([("الدرجة المصحّحة", f"{got:g} / {out_of:g}"), ("في انتظار التصحيح", f"{pending} سؤال")])
        if pending:
            st.info("الأسئلة المقالية وأسئلة SQL والإجابات القصيرة بيصحّحها الـ AI وبيراجعها الدكتور أو المعيد، ودرجتها بتظهر هنا بعد الاعتماد.")
    for i, q in enumerate(d["questions"], 1):
        r = sub["results"][q["id"]]
        with st.container(border=True):
            st.markdown(f"**سؤال {i}** · {TYPE_NAMES[q['question_type']]}  {badge(r['status'])}",
                        unsafe_allow_html=True)
            st.markdown(q["question_text"])
            sub_title("إجابتك")
            st.code(sub["answers"].get(q["id"], ""), language="sql" if q["question_type"] == "sql" else None)
            if r["status"] in ("graded", "ai_graded"):
                st.markdown(f"الدرجة: **{r['score']:g} / {r['max']:g}**" + ("  (مبدئية، لسه بتتراجع)" if r["status"] == "ai_graded" else ""))
                if r.get("feedback"):
                    sub_title("تعليق المصحّح")
                    st.markdown(r["feedback"])


tab_tasks, tab_results, tab_slides = st.tabs(["المهام", "نتايجي", "العروض"])

with tab_tasks:
    if st.session_state.pop("just_submitted", False):
        st.success("اتسلّمت إجاباتك. شوف النتيجة في تبويب «نتايجي».")
    current = next((t for t in quizzes if t["id"] == st.session_state.get("task_id")), None)
    if current:
        solve(current)
    elif not quizzes:
        st.info("مفيش مهام متاحة دلوقتي.")
    else:
        for t in quizzes:
            d = t["draft"]
            done = t["id"] in by_record
            with st.container(border=True):
                a, b = st.columns([4, 1])
                a.markdown(f"**{d['title']}**")
                a.markdown(f"<span class='muted'>{CONTENT_NAMES[d['content_type']]} · {len(d['questions'])} سؤال · "
                           f"{d.get('total_points', sum(q.get('points', 0) for q in d['questions'])):g} درجة</span>", unsafe_allow_html=True)
                if done:
                    b.markdown('<span class="badge b-approved">اتسلّمت</span>', unsafe_allow_html=True)
                elif b.button("ابدأ", key=f"start_{t['id']}", type="primary"):
                    st.session_state["task_id"] = t["id"]
                    st.rerun()

with tab_results:
    done_tasks = [t for t in quizzes if t["id"] in by_record]
    if not done_tasks:
        st.info("لسه ماسلّمتش حاجة.")
    else:
        pick = st.selectbox("اختار مهمة", [t["id"] for t in done_tasks],
                            format_func=lambda i: next(t["draft"]["title"] for t in done_tasks if t["id"] == i))
        results(next(t for t in done_tasks if t["id"] == pick), by_record[pick])

with tab_slides:
    if not decks:
        st.info("مفيش عروض متاحة.")
    for t in decks:
        d = t["draft"]
        with st.expander(f"{d['title']} · {len(d['slides'])} شريحة"):
            for s in d["slides"]:
                with st.container(border=True):
                    st.markdown(f"**{s['number']}. {s['title']}**")
                    for b in s["bullets"]:
                        st.markdown(f"- {b}")
                    if s.get("speaker_notes"):
                        st.markdown(f"<span class='muted'>{s['speaker_notes']}</span>", unsafe_allow_html=True)

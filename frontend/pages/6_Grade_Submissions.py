"""Doctor / TA: review the AI's provisional grades (approve or edit), and grade by hand when the AI could not."""
import pandas as pd
import streamlit as st

from api_client import ApiError
from ui import badge, chips, require_login, setup_page, sub_title, tr

setup_page(tr("تصحيح التسليمات", "Grade Submissions"), ":material/grading:")
api = require_login(("doctor", "ta"))

TYPE_NAMES = {
    "mcq": tr("اختيار من متعدد", "Multiple Choice"),
    "true_false": tr("صح / خطأ", "True / False"),
    "short_answer": tr("إجابة قصيرة", "Short Answer"),
    "essay": tr("مقالي", "Essay"),
    "sql": "SQL",
}
MANUAL = ("short_answer", "essay", "sql")
LOW_CONFIDENCE = 0.7
NEEDS_REVIEW = ("pending", "ai_graded")

st.title(tr("تصحيح التسليمات", "Grade Submissions"))
st.caption(
    tr(
        "يقوم الذكاء الاصطناعي بتصحيح الأسئلة المقالية والقصيرة وSQL تصحيحاً مبدئياً لمراجعتك واعتمادك. لا تظهر الدرجة للطالب إلا بعد الاعتماد.",
        "AI provides provisional grades for essay, short-answer, and SQL questions for your review. Students only see final grades after approval.",
    )
)

tasks = [r for r in api.list_records("approved") if r["kind"] == "content"]
all_subs = api.list_submissions()
if not all_subs:
    st.info(tr("لا توجد تسليمات من الطلاب حتى الآن.", "No student submissions yet."))
    st.stop()

counts = {}
for s in all_subs:
    counts[s["record_id"]] = counts.get(s["record_id"], 0) + 1
tasks = [t for t in tasks if t["id"] in counts]

with st.container(border=True):
    pick = st.selectbox(
        tr("اختر التقييم", "Select Assessment"),
        [t["id"] for t in tasks],
        key="grade_task",
        format_func=lambda i: next(
            f"{t['draft']['title']} ({counts[i]} {tr('تسليم', 'submissions')})" for t in tasks if t["id"] == i
        ),
    )
    c1, c2 = st.columns(2)
    only_pending = c1.toggle(tr("عرض التسليمات التي تحتاج مراجعة فقط", "Show pending review only"), value=True)
    only_low = c2.toggle(tr("حالات الثقة المنخفضة أو تعذر التصحيح فقط", "Low AI confidence or failed only"), value=False)

task = next(t for t in tasks if t["id"] == pick)
questions = {q["id"]: (i, q) for i, q in enumerate(task["draft"]["questions"], 1)}
subs = api.list_submissions(pick, only_pending=only_pending)


def is_low(r):
    return r["status"] == "pending" or (r["status"] == "ai_graded" and (r.get("confidence") or 0) < LOW_CONFIDENCE)


if only_low:
    subs = [s for s in subs if any(is_low(r) for r in s["results"].values())]

if not subs:
    st.success(
        tr("تمت مراجعة جميع التسليمات المطلوبة.", "All required submissions have been reviewed.")
        if only_pending
        else tr("لا توجد تسليمات مطابقة.", "No matching submissions.")
    )
    st.stop()


def totals(sub):
    final = [r for r in sub["results"].values() if r["status"] == "graded"]
    review = sum(r["status"] in NEEDS_REVIEW for r in sub["results"].values())
    return sum(r["score"] for r in final), sum(r["max"] for r in sub["results"].values()), review


for sub in subs:
    got, out_of, review = totals(sub)
    name = sub["student_name"] or sub["student"]
    status_txt = (
        tr(f"{review} سؤال بانتظار المراجعة", f"{review} pending review")
        if review
        else tr("مكتمل التصحيح", "Fully graded")
    )
    title = f"{name} · {got:g} / {out_of:g} · {status_txt}"
    with st.expander(title, expanded=bool(review)):
        chips([
            (tr("الطالب", "Student"), name),
            (tr("الدرجة المعتمدة", "Approved Score"), f"{got:g} / {out_of:g}"),
            (tr("بانتظار المراجعة", "Pending Review"), tr(f"{review} سؤال", f"{review} Qs")),
        ])
        a, b = st.columns(2)
        n_ai = sum(r["status"] == "ai_graded" for r in sub["results"].values())
        if a.button(
            tr(f"اعتماد جميع التصحيحات المبدئية ({n_ai})", f"Approve All Provisional Grades ({n_ai})"),
            key=f"appr_{sub['id']}",
            disabled=not n_ai,
            type="primary",
            icon=":material/done_all:",
        ):
            api.approve_submission(sub["id"])
            st.rerun()
        if b.button(
            tr("إعادة التصحيح بالذكاء الاصطناعي", "Re-grade with AI"),
            key=f"regr_{sub['id']}",
            disabled=not review,
            icon=":material/refresh:",
        ):
            api.regrade_submission(sub["id"])
            st.rerun()

        for qid, (i, q) in questions.items():
            r = sub["results"][qid]
            manual = q["question_type"] in MANUAL
            with st.container(border=True):
                st.markdown(
                    f"**{tr(f'السؤال {i}', f'Question {i}')}** · {TYPE_NAMES[q['question_type']]} · {q['points']:g} {tr('درجة', 'pts')}  "
                    f"{badge(r['status'])}",
                    unsafe_allow_html=True,
                )
                st.markdown(q["question_text"])
                sub_title(tr("إجابة الطالب", "Student Answer"))
                st.code(sub["answers"].get(qid, "") or " ", language="sql" if q["question_type"] == "sql" else None)
                if not manual:
                    st.caption(tr(f"تم التصحيح تلقائياً: {r['score']:g} / {r['max']:g}", f"Auto-graded: {r['score']:g} / {r['max']:g}"))
                    continue
                sub_title(tr("الإجابة النموذجية", "Model Answer"))
                st.code(q["model_answer"], language="sql" if q["question_type"] == "sql" else None)

                if r["status"] == "pending" and r.get("ai_error"):
                    st.warning(
                        tr(
                            f"تعذر التصحيح الآلي لهذا السؤال ({r['ai_error']}). يرجى التصحيح يدوياً.",
                            f"AI grading failed for this question ({r['ai_error']}). Please grade manually.",
                        )
                    )
                if r.get("confidence") is not None and r["status"] == "ai_graded":
                    conf = r["confidence"]
                    msg_conf = tr(f"نسبة ثقة الذكاء الاصطناعي: {conf:.0%}", f"AI Confidence: {conf:.0%}") + (
                        tr(" — يوصى بمراجعة الإجابة بعناية.", " — Careful review recommended.")
                        if conf < LOW_CONFIDENCE
                        else ""
                    )
                    (st.warning if conf < LOW_CONFIDENCE else st.info)(msg_conf)

                sub_title(
                    tr("معايير التصحيح", "Grading Rubric")
                    + (tr(" (توزيع الذكاء الاصطناعي)", " (AI Breakdown)") if r.get("breakdown") else "")
                )
                if r.get("breakdown"):
                    st.dataframe(
                        pd.DataFrame(r["breakdown"]).rename(
                            columns={
                                "criterion": tr("المعيار", "Criterion"),
                                "points": tr("الدرجة الكلية", "Max Points"),
                                "awarded": tr("الدرجة الممنوحة", "Awarded"),
                            }
                        ),
                        hide_index=True,
                        use_container_width=True,
                    )
                else:
                    st.markdown(
                        "<br>".join(f"• {c['criterion']} — <b>{c['points']:g}</b>" for c in q["rubric"]),
                        unsafe_allow_html=True,
                    )

                ai_score, ai_fb = float(r["score"] or 0.0), r.get("feedback") or ""
                c1, c2 = st.columns([1, 3])
                score = c1.number_input(
                    tr("الدرجة", "Score"),
                    min_value=0.0,
                    max_value=float(r["max"]),
                    step=0.25,
                    value=ai_score,
                    key=f"sc_{sub['id']}_{qid}",
                )
                fb = c2.text_area(
                    tr("ملاحظات للطالب", "Feedback for Student"),
                    value=ai_fb,
                    height=90,
                    key=f"fb_{sub['id']}_{qid}",
                )
                if r["status"] == "graded":
                    label, primary, btn_icon = tr("تحديث الدرجة", "Update Grade"), False, ":material/save:"
                elif r["status"] == "ai_graded":
                    unchanged = score == ai_score and fb.strip() == ai_fb.strip()
                    label = tr("اعتماد الدرجة", "Approve Grade") if unchanged else tr("حفظ التعديل واعتماده", "Save & Approve")
                    primary = True
                    btn_icon = ":material/check_circle:" if unchanged else ":material/save:"
                else:
                    label, primary, btn_icon = tr("حفظ واعتماد الدرجة", "Save & Approve Grade"), True, ":material/save:"

                if st.button(
                    label,
                    key=f"save_{sub['id']}_{qid}",
                    type="primary" if primary else "secondary",
                    icon=btn_icon,
                ):
                    try:
                        if r["status"] == "ai_graded" and score == ai_score and fb.strip() == ai_fb.strip():
                            api.approve_submission(sub["id"], qid)
                        else:
                            api.grade_answer(sub["id"], qid, score, fb)
                        st.rerun()
                    except ApiError as err:
                        st.error(str(err))
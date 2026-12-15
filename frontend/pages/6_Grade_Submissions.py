"""Doctor / TA: review the AI's provisional grades (approve or edit), and grade by hand when the AI could not."""
import pandas as pd
import streamlit as st

from api_client import ApiError
from ui import badge, chips, require_login, setup_page, sub_title

setup_page("تصحيح التسليمات", "🧮")
api = require_login(("doctor", "ta"))

TYPE_NAMES = {"mcq": "اختيار من متعدد", "true_false": "صح / غلط", "short_answer": "إجابة قصيرة",
              "essay": "مقال", "sql": "SQL"}
MANUAL = ("short_answer", "essay", "sql")
LOW_CONFIDENCE = 0.7           # below this the AI grade is flagged "needs a careful look"
NEEDS_REVIEW = ("pending", "ai_graded")

st.title("🧮 تصحيح التسليمات")
st.caption("الـ AI بيصحّح إجابات المقال والإجابة القصيرة وSQL تصحيح مبدئي، وإنت بتراجعه وتعتمده أو تعدّله. "
           "الطالب مابيشوفش الدرجة غير بعد اعتمادك.")

tasks = [r for r in api.list_records("approved") if r["kind"] == "content"]
all_subs = api.list_submissions()
if not all_subs:
    st.info("لسه مفيش طلبة سلّموا حاجة.")
    st.stop()

counts = {}
for s in all_subs:
    counts[s["record_id"]] = counts.get(s["record_id"], 0) + 1
tasks = [t for t in tasks if t["id"] in counts]

with st.container(border=True):
    pick = st.selectbox("المهمة", [t["id"] for t in tasks], key="grade_task",
                        format_func=lambda i: next(f"{t['draft']['title']} ({counts[i]} تسليم)" for t in tasks if t["id"] == i))
    c1, c2 = st.columns(2)
    only_pending = c1.toggle("اعرض اللي محتاج مراجعة بس", value=True)
    only_low = c2.toggle("ثقة الـ AI منخفضة أو فشل بس", value=False)

task = next(t for t in tasks if t["id"] == pick)
questions = {q["id"]: (i, q) for i, q in enumerate(task["draft"]["questions"], 1)}
subs = api.list_submissions(pick, only_pending=only_pending)


def is_low(r):
    return r["status"] == "pending" or (r["status"] == "ai_graded" and (r.get("confidence") or 0) < LOW_CONFIDENCE)


if only_low:
    subs = [s for s in subs if any(is_low(r) for r in s["results"].values())]

if not subs:
    st.success("مفيش تسليمات محتاجة مراجعة ✅" if only_pending else "مفيش تسليمات.")
    st.stop()


def totals(sub):
    final = [r for r in sub["results"].values() if r["status"] == "graded"]
    review = sum(r["status"] in NEEDS_REVIEW for r in sub["results"].values())
    return sum(r["score"] for r in final), sum(r["max"] for r in sub["results"].values()), review


for sub in subs:
    got, out_of, review = totals(sub)
    name = sub["student_name"] or sub["student"]
    title = f"{name} · {got:g} / {out_of:g} · " + (f"{review} سؤال محتاج مراجعة" if review else "اتصحّح بالكامل")
    with st.expander(title, expanded=bool(review)):
        chips([("الطالب", name), ("المعتمد لحد دلوقتي", f"{got:g} / {out_of:g}"), ("محتاج مراجعة", f"{review} سؤال")])
        a, b = st.columns(2)
        n_ai = sum(r["status"] == "ai_graded" for r in sub["results"].values())
        if a.button(f"✅ اعتمد كل التصحيحات المبدئية ({n_ai})", key=f"appr_{sub['id']}", disabled=not n_ai, type="primary"):
            api.approve_submission(sub["id"]); st.rerun()
        if b.button("🔄 إعادة التصحيح بالـ AI", key=f"regr_{sub['id']}", disabled=not review):
            api.regrade_submission(sub["id"]); st.rerun()

        for qid, (i, q) in questions.items():
            r = sub["results"][qid]
            manual = q["question_type"] in MANUAL
            with st.container(border=True):
                st.markdown(f"**سؤال {i}** · {TYPE_NAMES[q['question_type']]} · {q['points']:g} درجة  "
                            f"{badge(r['status'])}", unsafe_allow_html=True)
                st.markdown(q["question_text"])
                sub_title("إجابة الطالب")
                st.code(sub["answers"].get(qid, "") or " ", language="sql" if q["question_type"] == "sql" else None)
                if not manual:
                    st.caption(f"اتصحّح أوتوماتيك: {r['score']:g} / {r['max']:g}")
                    continue
                sub_title("الإجابة النموذجية")
                st.code(q["model_answer"], language="sql" if q["question_type"] == "sql" else None)

                if r["status"] == "pending" and r.get("ai_error"):
                    st.warning(f"الـ AI ماقدرش يصحّح السؤال ده ({r['ai_error']}). صحّحه يدوي.")
                if r.get("confidence") is not None and r["status"] == "ai_graded":
                    conf = r["confidence"]
                    (st.warning if conf < LOW_CONFIDENCE else st.info)(
                        f"ثقة الـ AI: {conf:.0%}" + (" — راجع الإجابة بعناية." if conf < LOW_CONFIDENCE else ""))
                sub_title("معايير التصحيح" + (" (درجة الـ AI لكل معيار)" if r.get("breakdown") else ""))
                if r.get("breakdown"):
                    st.dataframe(pd.DataFrame(r["breakdown"]).rename(
                        columns={"criterion": "المعيار", "points": "الدرجة", "awarded": "اللي اتدّى"}),
                        hide_index=True, width="stretch")
                else:
                    st.markdown("<br>".join(f"• {c['criterion']} — <b>{c['points']:g}</b>" for c in q["rubric"]),
                                unsafe_allow_html=True)

                ai_score, ai_fb = float(r["score"] or 0.0), r.get("feedback") or ""
                c1, c2 = st.columns([1, 3])
                score = c1.number_input("الدرجة", min_value=0.0, max_value=float(r["max"]), step=0.25,
                                        value=ai_score, key=f"sc_{sub['id']}_{qid}")
                fb = c2.text_area("تعليق للطالب", value=ai_fb, height=90, key=f"fb_{sub['id']}_{qid}")
                if r["status"] == "graded":
                    label, primary = "💾 تعديل الدرجة", False
                elif r["status"] == "ai_graded":
                    unchanged = score == ai_score and fb.strip() == ai_fb.strip()
                    label, primary = ("✅ اعتماد" if unchanged else "💾 حفظ التعديل واعتماده"), True
                else:
                    label, primary = "💾 حفظ درجة السؤال", True
                if st.button(label, key=f"save_{sub['id']}_{qid}", type="primary" if primary else "secondary"):
                    try:
                        if r["status"] == "ai_graded" and score == ai_score and fb.strip() == ai_fb.strip():
                            api.approve_submission(sub["id"], qid)
                        else:
                            api.grade_answer(sub["id"], qid, score, fb)
                        st.rerun()
                    except ApiError as err:
                        st.error(str(err))

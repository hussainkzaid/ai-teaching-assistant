"""Review a draft: edit, approve or reject (doctor / TA)."""
import copy

import pandas as pd
import streamlit as st

from api_client import ApiError
from ui import badge, chips, require_login, setup_page, status_label, sub_title, tr
from validation import draft_problems

setup_page(tr("مراجعة المسودات", "Review Drafts"), ":material/fact_check:")
api = require_login(("doctor", "ta"))
st.title(tr("مراجعة المسودات", "Review Drafts"))

TYPE_NAMES = {
    "mcq": tr("اختيار من متعدد", "Multiple Choice"),
    "true_false": tr("صح / خطأ", "True / False"),
    "short_answer": tr("إجابة قصيرة", "Short Answer"),
    "essay": tr("مقالي", "Essay"),
    "sql": "SQL",
}
KIND_NAMES = {
    "content": tr("محتوى تقييمي", "Assessment"),
    "presentation": tr("عرض تقديمي", "Presentation"),
}

# ------------------------------------------------------------ choose a draft
with st.container(border=True):
    status_filter = st.radio(
        tr("تصفية حسب الحالة", "Filter by Status"),
        ["pending_review", "approved", "rejected", None],
        horizontal=True,
        format_func=lambda s: tr("الكل", "All") if s is None else status_label(s),
    )
    records = api.list_records(status_filter)
    if not records:
        st.info(
            tr(
                "لا توجد مسودات مطابقة. يمكنك إنشاء مسودة جديدة من صفحة «إنشاء محتوى».",
                "No drafts found here. Create a new draft from the «Create Content» page.",
            )
        )
        st.stop()
    ids = [r["id"] for r in records]
    default = st.session_state.get("last_record", {}).get("id")
    index = ids.index(default) if default in ids else 0
    labels = {r["id"]: f"{r['draft']['title']} · {KIND_NAMES[r['kind']]}" for r in records}
    rid = st.selectbox(tr("اختر المسودة", "Select Draft"), ids, index=index, format_func=labels.get)

rec = next(r for r in records if r["id"] == rid)
kind, draft = rec["kind"], copy.deepcopy(rec["draft"])
editable = rec["status"] == "pending_review"
k = lambda name: f"{rid}:{name}"

# ------------------------------------------------------------------ summary
with st.container(border=True):
    st.markdown(f"### {draft['title']}  {badge(rec['status'])}", unsafe_allow_html=True)
    if kind == "content":
        chips([
            (tr("النوع", "Type"), draft["content_type"]),
            (tr("الصعوبة", "Difficulty"), draft["difficulty"]),
            (tr("العدد المطلوب", "Requested"), tr(f"{draft['requested_questions']} سؤال", f"{draft['requested_questions']} Qs")),
            (tr("العدد الفعلي", "Generated"), tr(f"{len(draft['questions'])} سؤال", f"{len(draft['questions'])} Qs")),
        ])
    else:
        chips([
            (tr("العدد المطلوب", "Requested"), tr(f"{draft['requested_slides']} شريحة", f"{draft['requested_slides']} slides")),
            (tr("العدد الفعلي", "Generated"), tr(f"{len(draft['slides'])} شريحة", f"{len(draft['slides'])} slides")),
        ])
    if rec.get("reject_reason"):
        st.error(tr(f"سبب الرفض: {rec['reject_reason']}", f"Rejection Reason: {rec['reject_reason']}"))
    for w in draft.get("warnings", []):
        st.warning(w)
    if editable:
        st.markdown(
            f'<div class="muted">{tr("يمكنك تعديل أي عنصر أدناه، ثم الضغط على «حفظ التعديلات» أو «اعتماد ونشر».", "Edit any item below, then click «Save Changes» or «Approve & Publish».")}</div>',
            unsafe_allow_html=True,
        )

# ------------------------------------------------------------------ editing
if kind == "content":
    for i, q in enumerate(draft["questions"]):
        label = tr(
            f"سؤال {i + 1} · {TYPE_NAMES[q['question_type']]} · {q['points']:g} درجة",
            f"Question {i + 1} · {TYPE_NAMES[q['question_type']]} · {q['points']:g} pts",
        )
        with st.expander(label, expanded=(i == 0)):
            sub_title(tr("نص السؤال", "Question Prompt"))
            q["question_text"] = st.text_area(
                tr("نص السؤال", "Question Text"),
                q["question_text"],
                key=k(f"qt{i}"),
                disabled=not editable,
                label_visibility="collapsed",
            )
            st.divider()
            sub_title(tr("الإجابة النموذجية", "Model Answer"))
            if q["question_type"] == "mcq":
                cols = st.columns(2)
                q["options"] = [
                    cols[j % 2].text_input(
                        tr(f"الاختيار {'ABCD'[j]}", f"Option {'ABCD'[j]}"),
                        o,
                        key=k(f"o{i}{j}"),
                        disabled=not editable,
                    )
                    for j, o in enumerate(q["options"])
                ]
                opts = q["options"]
                idx = opts.index(q["model_answer"]) if q["model_answer"] in opts else 0
                q["model_answer"] = st.selectbox(
                    tr("الإجابة الصحيحة", "Correct Answer"),
                    opts,
                    index=idx,
                    key=k(f"a{i}"),
                    disabled=not editable,
                )
            elif q["question_type"] == "true_false":
                q["model_answer"] = st.radio(
                    tr("الإجابة الصحيحة", "Correct Answer"),
                    ["True", "False"],
                    horizontal=True,
                    index=["True", "False"].index(q["model_answer"]) if q["model_answer"] in ("True", "False") else 0,
                    key=k(f"a{i}"),
                    disabled=not editable,
                )
            else:
                q["model_answer"] = st.text_area(
                    tr("الإجابة النموذجية", "Model Answer"),
                    q["model_answer"],
                    key=k(f"a{i}"),
                    disabled=not editable,
                    label_visibility="collapsed",
                )
            if q["question_type"] == "sql" and q.get("sql_setup"):
                st.caption(tr("بيئة الجداول (Sandbox) التي يُنفّذ عليها الاستعلام", "Sandbox tables used to execute the query"))
                st.code(q["sql_setup"], language="sql")
            st.divider()
            sub_title(tr("الدرجة ومعايير التصحيح (Rubric)", "Points & Grading Rubric"))
            q["points"] = st.number_input(
                tr("درجة السؤال", "Question Points"),
                min_value=0.0,
                value=float(q["points"]),
                step=0.5,
                key=k(f"p{i}"),
                disabled=not editable,
            )
            st.caption(
                tr(
                    "يتم توزيع الدرجة وفق المعايير التالية، ويجب أن يساوي مجموعها درجة السؤال.",
                    "Points are awarded per criterion; the sum must equal total question points.",
                )
            )
            df = st.data_editor(
                pd.DataFrame(q["rubric"]),
                num_rows="dynamic",
                key=k(f"r{i}"),
                use_container_width=True,
                disabled=not editable,
                column_config={
                    "criterion": st.column_config.TextColumn(tr("المعيار", "Criterion"), width="large"),
                    "points": st.column_config.NumberColumn(tr("الدرجة", "Points"), min_value=0.0, step=0.25),
                },
            )
            q["rubric"] = [
                {"criterion": str(r["criterion"] or ""), "points": float(r["points"] or 0)}
                for r in df.to_dict("records")
            ]
            st.divider()
            sub_title(tr("المصادر المرجعية", "Reference Sources"))
            for s in q["sources"]:
                where = f"{s.get('file_name') or 'unknown'}" + (f" · p.{s['page']}" if s.get("page") is not None else "")
                st.markdown(
                    f'<div class="src"><b>{s["source_id"]}</b> · {where}<br>{s.get("snippet") or ""}</div>',
                    unsafe_allow_html=True,
                )
            if editable:
                st.divider()
            q["_delete"] = st.checkbox(tr("حذف هذا السؤال", "Delete this question"), key=k(f"d{i}"), disabled=not editable)
    draft["questions"] = [q for q in draft["questions"] if not q.pop("_delete", False)]
    for q in draft["questions"]:
        q["total_points"] = q["points"]
    draft["total_points"] = sum(q["points"] for q in draft["questions"])
    st.metric(tr("إجمالي درجات المسودة", "Total Draft Points"), f"{draft['total_points']:g}")
else:
    for i, s in enumerate(draft["slides"]):
        with st.expander(tr(f"شريحة {s['number']}: {s['title']}", f"Slide {s['number']}: {s['title']}"), expanded=(i == 0)):
            s["title"] = st.text_input(tr("عنوان الشريحة", "Slide Title"), s["title"], key=k(f"st{i}"), disabled=not editable)
            text = st.text_area(
                tr("النقاط الرئيسية (نقطة في كل سطر)", "Bullet Points (one per line)"),
                "\n".join(s["bullets"]),
                key=k(f"sb{i}"),
                disabled=not editable,
                height=130,
            )
            s["bullets"] = [b.strip() for b in text.split("\n") if b.strip()]
            s["speaker_notes"] = st.text_area(
                tr("ملاحظات المحاضر", "Speaker Notes"),
                s["speaker_notes"],
                key=k(f"sn{i}"),
                disabled=not editable,
            )
            st.divider()
            sub_title(tr("المصادر المرجعية", "Reference Sources"))
            for src in s["sources"]:
                st.markdown(
                    f'<div class="src"><b>{src["source_id"]}</b> · {src.get("file_name")} · p.{src.get("page")}</div>',
                    unsafe_allow_html=True,
                )
            if editable:
                st.divider()
            s["_delete"] = st.checkbox(tr("حذف هذه الشريحة", "Delete this slide"), key=k(f"sd{i}"), disabled=not editable)
    draft["slides"] = [s for s in draft["slides"] if not s.pop("_delete", False)]
    for n, s in enumerate(draft["slides"], 1):
        s["number"] = n

# ------------------------------------------------------------------ actions
problems = draft_problems(kind, draft)
if problems and editable:
    with st.container(border=True):
        st.markdown(f"**{tr('يرجى تصحيح الملاحظات التالية قبل الاعتماد:', 'Please resolve the following issues before approving:')}**")
        for where, plist in problems.items():
            for p in plist:
                st.markdown(f"- **{where}**: {p}")

if editable:
    a, b, c = st.columns(3)
    if a.button(tr("حفظ التعديلات", "Save Changes"), use_container_width=True, icon=":material/save:"):
        try:
            api.save_draft(rid, draft)
            st.success(tr("تم حفظ التعديلات بنجاح.", "Changes saved successfully."))
        except ApiError as err:
            st.error(str(err))
    if b.button(
        tr("اعتماد ونشر", "Approve & Publish"),
        type="primary",
        use_container_width=True,
        disabled=bool(problems),
        icon=":material/check_circle:",
    ):
        try:
            api.save_draft(rid, draft)
            api.approve(rid)
            st.session_state.pop("last_record", None)
            st.rerun()
        except ApiError as err:
            st.error(str(err))
    with c.popover(tr("رفض المسودة", "Reject Draft"), use_container_width=True, icon=":material/cancel:"):
        reason = st.text_area(tr("سبب الرفض", "Rejection Reason"), key=k("reason"))
        if st.button(tr("تأكيد الرفض", "Confirm Rejection"), key=k("confirm_reject"), disabled=len(reason.strip()) < 3):
            try:
                api.reject(rid, reason.strip())
                st.rerun()
            except ApiError as err:
                st.error(str(err))
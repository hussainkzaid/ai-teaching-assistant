"""Review a draft: edit, approve or reject (doctor / TA)."""
import copy

import pandas as pd
import streamlit as st

from api_client import ApiError
from ui import STATUS_NAMES, badge, chips, require_login, setup_page, sub_title
from validation import draft_problems

setup_page("مراجعة المسودات", "✅")
api = require_login(("doctor", "ta"))
st.title("✅ مراجعة المسودات")

TYPE_NAMES = {"mcq": "اختيار من متعدد", "true_false": "صح / غلط", "short_answer": "إجابة قصيرة",
              "essay": "مقال", "sql": "SQL"}
KIND_NAMES = {"content": "محتوى", "presentation": "عرض تقديمي"}

# ------------------------------------------------------------ choose a draft
with st.container(border=True):
    status_filter = st.radio("عرض", ["pending_review", "approved", "rejected", None], horizontal=True,
                             format_func=lambda s: "الكل" if s is None else STATUS_NAMES[s])
    records = api.list_records(status_filter)
    if not records:
        st.info("مفيش مسودات هنا. اعمل واحدة من صفحة «إنشاء محتوى».")
        st.stop()
    ids = [r["id"] for r in records]
    default = st.session_state.get("last_record", {}).get("id")
    index = ids.index(default) if default in ids else 0
    labels = {r["id"]: f"{r['draft']['title']} · {KIND_NAMES[r['kind']]}" for r in records}
    rid = st.selectbox("اختار مسودة", ids, index=index, format_func=labels.get)

rec = next(r for r in records if r["id"] == rid)
kind, draft = rec["kind"], copy.deepcopy(rec["draft"])
editable = rec["status"] == "pending_review"
k = lambda name: f"{rid}:{name}"          # unique widget keys per draft

# ------------------------------------------------------------------ summary
with st.container(border=True):
    st.markdown(f"### {draft['title']}  {badge(rec['status'])}", unsafe_allow_html=True)
    if kind == "content":
        chips([("النوع", draft["content_type"]), ("الصعوبة", draft["difficulty"]),
               ("المطلوب", f"{draft['requested_questions']} سؤال"), ("الموجود", f"{len(draft['questions'])} سؤال")])
    else:
        chips([("المطلوب", f"{draft['requested_slides']} شريحة"), ("الموجود", f"{len(draft['slides'])} شريحة")])
    if rec.get("reject_reason"):
        st.error(f"سبب الرفض: {rec['reject_reason']}")
    for w in draft.get("warnings", []):
        st.warning(w)
    if editable:
        st.markdown('<div class="muted">عدّل اللي تحتاجه جوه كل عنصر، وبعدين «حفظ التعديلات» أو «موافقة».</div>',
                    unsafe_allow_html=True)

# ------------------------------------------------------------------ editing
if kind == "content":
    for i, q in enumerate(draft["questions"]):
        label = f"سؤال {i + 1} · {TYPE_NAMES[q['question_type']]} · {q['points']:g} درجة"
        with st.expander(label, expanded=(i == 0)):
            sub_title("السؤال")
            q["question_text"] = st.text_area("نص السؤال", q["question_text"], key=k(f"qt{i}"),
                                              disabled=not editable)
            st.divider()
            sub_title("الإجابة")
            if q["question_type"] == "mcq":
                cols = st.columns(2)
                q["options"] = [cols[j % 2].text_input(f"اختيار {'ABCD'[j]}", o, key=k(f"o{i}{j}"),
                                                       disabled=not editable)
                                for j, o in enumerate(q["options"])]
                opts = q["options"]
                idx = opts.index(q["model_answer"]) if q["model_answer"] in opts else 0
                q["model_answer"] = st.selectbox("الإجابة الصحيحة", opts, index=idx, key=k(f"a{i}"),
                                                 disabled=not editable)
            elif q["question_type"] == "true_false":
                q["model_answer"] = st.radio("الإجابة الصحيحة", ["True", "False"], horizontal=True,
                                             index=["True", "False"].index(q["model_answer"]) if q["model_answer"] in ("True", "False") else 0,
                                             key=k(f"a{i}"), disabled=not editable)
            else:
                q["model_answer"] = st.text_area("الإجابة النموذجية", q["model_answer"], key=k(f"a{i}"),
                                                 disabled=not editable)
            if q["question_type"] == "sql" and q.get("sql_setup"):
                st.caption("جداول الـ sandbox اللي الاستعلام بيشتغل عليها")
                st.code(q["sql_setup"], language="sql")
            st.divider()
            sub_title("الدرجة ومعايير التصحيح")
            q["points"] = st.number_input("درجة السؤال", min_value=0.0, value=float(q["points"]), step=0.5,
                                          key=k(f"p{i}"), disabled=not editable)
            st.caption("المصحح بيدّي الدرجة معيار معيار، ومجموعهم لازم يساوي درجة السؤال.")
            df = st.data_editor(pd.DataFrame(q["rubric"]), num_rows="dynamic", key=k(f"r{i}"),
                                width="stretch", disabled=not editable,
                                column_config={"criterion": st.column_config.TextColumn("المعيار", width="large"),
                                               "points": st.column_config.NumberColumn("الدرجة", min_value=0.0, step=0.25)})
            q["rubric"] = [{"criterion": str(r["criterion"] or ""), "points": float(r["points"] or 0)}
                           for r in df.to_dict("records")]
            st.divider()
            sub_title("المصادر")
            for s in q["sources"]:
                where = f"{s.get('file_name') or 'unknown'}" + (f" · p.{s['page']}" if s.get("page") is not None else "")
                st.markdown(f'<div class="src"><b>{s.get("source_id") or ""}</b> · {where}<br>{s.get("snippet") or ""}</div>',
                            unsafe_allow_html=True)
            if editable:
                st.divider()
            q["_delete"] = st.checkbox("احذف السؤال ده", key=k(f"d{i}"), disabled=not editable)
    draft["questions"] = [q for q in draft["questions"] if not q.pop("_delete", False)]
    for q in draft["questions"]:
        q["total_points"] = q["points"]
    draft["total_points"] = sum(q["points"] for q in draft["questions"])
    st.metric("مجموع الدرجات", f"{draft['total_points']:g}")
else:
    for i, s in enumerate(draft["slides"]):
        with st.expander(f"شريحة {s['number']}: {s['title']}", expanded=(i == 0)):
            s["title"] = st.text_input("العنوان", s["title"], key=k(f"st{i}"), disabled=not editable)
            text = st.text_area("النقاط (كل نقطة في سطر)", "\n".join(s["bullets"]), key=k(f"sb{i}"),
                                disabled=not editable, height=130)
            s["bullets"] = [b.strip() for b in text.split("\n") if b.strip()]
            s["speaker_notes"] = st.text_area("ملاحظات المحاضر", s["speaker_notes"], key=k(f"sn{i}"),
                                              disabled=not editable)
            st.divider()
            sub_title("المصادر")
            for src in s["sources"]:
                st.markdown(f'<div class="src"><b>{src.get("source_id") or ""}</b> · {src.get("file_name")} · p.{src.get("page")}</div>',
                            unsafe_allow_html=True)
            if editable:
                st.divider()
            s["_delete"] = st.checkbox("احذف الشريحة دي", key=k(f"sd{i}"), disabled=not editable)
    draft["slides"] = [s for s in draft["slides"] if not s.pop("_delete", False)]
    for n, s in enumerate(draft["slides"], 1):
        s["number"] = n

# ------------------------------------------------------------------ actions
problems = draft_problems(kind, draft)
if problems and editable:
    with st.container(border=True):
        st.markdown("**لازم تصلّح دول قبل الموافقة:**")
        for where, plist in problems.items():
            for p in plist:
                st.markdown(f"- {where}: {p}")

if editable:
    a, b, c = st.columns(3)
    if a.button("💾 حفظ التعديلات", width="stretch"):
        try:
            api.save_draft(rid, draft)
            st.success("اتحفظت التعديلات.")
        except ApiError as err:
            st.error(str(err))
    if b.button("✅ موافقة", type="primary", width="stretch", disabled=bool(problems)):
        try:
            api.save_draft(rid, draft)
            api.approve(rid)
            st.session_state.pop("last_record", None)
            st.rerun()
        except ApiError as err:
            st.error(str(err))
    with c.popover("❌ رفض", width="stretch"):
        reason = st.text_area("سبب الرفض", key=k("reason"))
        if st.button("تأكيد الرفض", key=k("confirm_reject"), disabled=len(reason.strip()) < 3):
            try:
                api.reject(rid, reason.strip())
                st.rerun()
            except ApiError as err:
                st.error(str(err))

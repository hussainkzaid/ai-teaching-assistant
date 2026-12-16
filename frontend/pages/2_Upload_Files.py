"""Upload course files (PDF / DOCX / PPTX). Role 5 turns them into searchable chunks.
Also: the course's practice SQL tables, used for SQL questions and SQL grading."""
import time
import streamlit as st

from api_client import ApiError
from ui import badge, human_size, require_login, section, setup_page, tr

setup_page(tr("ملفات المادة", "Course Files"), ":material/folder_open:")
api = require_login(("doctor", "ta"))

ALLOWED = ["pdf", "docx", "pptx"]
MAX_MB = 20

st.title(tr("ملفات المادة", "Course Files"))
st.markdown(
    f'<div class="muted">{tr("تمثل هذه الملفات المصدر المرجعي الوحيد الذي يعتمد عليه النظام لتوليد الأسئلة والعروض التقديمية.", "These files are the sole reference source used by the AI to generate questions and presentations.")}</div>',
    unsafe_allow_html=True,
)

courses = {c["id"]: c["name"] for c in api.courses()}
course_id = st.selectbox(tr("المادة الدراسية", "Course"), list(courses), format_func=courses.get)

# ------------------------------------------------------------------ upload
with st.container(border=True):
    section(
        tr("رفع ملفات جديدة", "Upload New Files"),
        tr(f"صيغ PDF أو DOCX أو PPTX بحد أقصى {MAX_MB} ميجابايت لكل ملف.", f"PDF, DOCX, or PPTX formats, up to {MAX_MB} MB per file."),
    )
    uploads = st.file_uploader(
        tr("اختر الملفات", "Select Files"),
        type=ALLOWED,
        accept_multiple_files=True,
        label_visibility="collapsed",
        key=f"up_{st.session_state.get('up_round', 0)}",
    )
    if st.button(tr("رفع الملفات", "Upload Files"), type="primary", disabled=not uploads, icon=":material/upload:"):
        done, failed = 0, []
        with st.spinner(tr("جاري رفع الملفات وفهرستها للبحث...", "Uploading and indexing files...")):
            for f in uploads:
                data = f.getvalue()
                if len(data) > MAX_MB * 1024 * 1024:
                    failed.append(f"{f.name}: " + tr(f"يتجاوز الحد المسموح ({MAX_MB} ميجابايت)", f"Exceeds {MAX_MB} MB limit"))
                    continue
                try:
                    api.upload_file(course_id, f.name, data)
                    done += 1
                except ApiError as err:
                    failed.append(f"{f.name}: {err}")
        if done:
            st.session_state["up_msg"] = tr(f"تم رفع {done} ملف بنجاح.", f"Successfully uploaded {done} file(s).")
        st.session_state["up_failed"] = failed
        st.session_state["up_round"] = st.session_state.get("up_round", 0) + 1
        st.rerun()

if msg := st.session_state.pop("up_msg", None):
    st.success(msg)
for f in st.session_state.pop("up_failed", []):
    st.error(f)

# -------------------------------------------------------------------- list
files = api.list_files(course_id)
has_processing = any(f["status"] == "processing" for f in files)

with st.container(border=True):
    top_l, top_r = st.columns([4, 1])
    with top_l:
        section(tr(f"الملفات المرفوعة ({len(files)})", f"Uploaded Files ({len(files)})"))
    with top_r:
        if st.button(tr("تحديث", "Refresh"), key="refresh_files", icon=":material/refresh:", use_container_width=True):
            st.rerun()

    if not files:
        st.info(tr("لا توجد ملفات مرفوعة لهذه المادة حتى الآن.", "No files uploaded for this course yet."))
    else:
        h = st.columns([4, 1.2, 1.5, 1.2, 1])
        headers = [
            tr("اسم الملف", "File Name"),
            tr("الحجم", "Size"),
            tr("الحالة", "Status"),
            tr("المقاطع", "Chunks"),
            "",
        ]
        for col, title in zip(h, headers):
            col.markdown(f"<span class='muted'>{title}</span>", unsafe_allow_html=True)
        for f in files:
            c = st.columns([4, 1.2, 1.5, 1.2, 1])
            c[0].markdown(f":material/description: **{f['name']}**")
            c[1].markdown(human_size(f["size"]))
            c[2].markdown(badge(f["status"]), unsafe_allow_html=True)
            c[3].markdown(str(f["chunks"]))
            if c[4].button(tr("حذف", "Delete"), key=f"del_{f['id']}", icon=":material/delete:"):
                try:
                    api.delete_file(f["id"])
                    st.rerun()
                except ApiError as err:
                    st.error(str(err))

# ---------------------------------------------------------------- SQL tables
with st.container(border=True):
    section(
        tr("جداول SQL الخاصة بالمادة", "Course SQL Schemas"),
        tr(
            "الجداول والبيانات المرجعية لتوليد وتصحيح أسئلة SQL. تُعرّف مرة واحدة للمادة ويُعتمد آخر تحديث.",
            "Tables and seed data used to generate and grade SQL questions. Defined once per course; the latest schema is active.",
        ),
    )
    datasets = api.list_sql_datasets(course_id)
    if datasets:
        for d in datasets:
            st.markdown(f":material/database: **{d['name']}**")
        ddl = api.course_sql_ddl(course_id)
        if ddl:
            with st.expander(tr("عرض هيكل الجداول الحالية (DDL)", "View Current Table Schema (DDL)")):
                st.code(ddl, language="sql")
    else:
        st.info(
            tr(
                "لا توجد جداول SQL مسجلة لهذه المادة، لذا لن يتمكن النظام من توليد أسئلة SQL.",
                "No SQL schemas defined for this course yet; SQL question generation is disabled.",
            )
        )

    with st.form("sql_dataset", clear_on_submit=True):
        name = st.text_input(
            tr("اسم قاعدة البيانات / الجداول", "Schema / Dataset Name"),
            placeholder=tr("مثال: University", "e.g. University"),
        )
        setup_sql = st.text_area(
            tr("كود إنشاء الجداول (SQL Script)", "SQL Setup Script"),
            height=220,
            placeholder="CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT);\n"
                        "INSERT INTO students VALUES (1, 'Sara'), (2, 'Omar');",
        )
        if st.form_submit_button(tr("حفظ الجداول", "Save Schema"), type="primary"):
            if len(name.strip()) < 2 or len(setup_sql.strip()) < 10:
                st.error(tr("يرجى إدخال اسم صحيح وكود SQL صالح.", "Please enter a valid name and SQL script."))
            else:
                try:
                    api.add_sql_dataset(course_id, name.strip(), setup_sql)
                    st.session_state["up_msg"] = tr(
                        "تم حفظ الجداول بنجاح وستُستخدم في أسئلة SQL القادمة.",
                        "SQL schema saved and will be used for upcoming SQL questions.",
                    )
                    st.rerun()
                except ApiError as err:
                    st.error(str(err))

# تحديث تلقائي كل ثانيتين طول ما في ملف لسه بيتعالج (Processing)
if has_processing:
    time.sleep(2)
    st.rerun()
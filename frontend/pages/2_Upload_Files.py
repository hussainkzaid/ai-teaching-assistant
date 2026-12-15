"""Upload course files (PDF / DOCX / PPTX). Role 5 turns them into searchable chunks.
Also: the course's practice SQL tables, used for SQL questions and SQL grading."""
import streamlit as st

from api_client import ApiError
from ui import badge, human_size, require_login, section, setup_page

setup_page("ملفات المادة", "📁")
api = require_login(("doctor", "ta"))

ALLOWED = ["pdf", "docx", "pptx"]
MAX_MB = 20

st.title("📁 ملفات المادة")
st.markdown('<div class="muted">الملفات دي هي المصدر الوحيد اللي الذكاء الاصطناعي بيكتب منه الأسئلة والعروض.</div>',
            unsafe_allow_html=True)

courses = {c["id"]: c["name"] for c in api.courses()}
course_id = st.selectbox("المادة", list(courses), format_func=courses.get)

# ------------------------------------------------------------------ upload
with st.container(border=True):
    section("رفع ملفات جديدة", f"PDF أو DOCX أو PPTX، وكل ملف حتى {MAX_MB} ميجا.")
    uploads = st.file_uploader("اختار الملفات", type=ALLOWED, accept_multiple_files=True,
                               label_visibility="collapsed", key=f"up_{st.session_state.get('up_round', 0)}")
    if st.button("رفع الملفات", type="primary", disabled=not uploads):
        done, failed = 0, []
        with st.spinner("بنرفع الملفات ونجهّزها للبحث..."):
            for f in uploads:
                data = f.getvalue()
                if len(data) > MAX_MB * 1024 * 1024:
                    failed.append(f"{f.name}: أكبر من {MAX_MB} ميجا")
                    continue
                try:
                    api.upload_file(course_id, f.name, data)
                    done += 1
                except ApiError as err:
                    failed.append(f"{f.name}: {err}")
        if done:
            st.session_state["up_msg"] = f"اترفع {done} ملف."
        st.session_state["up_failed"] = failed
        st.session_state["up_round"] = st.session_state.get("up_round", 0) + 1   # clears the uploader
        st.rerun()

if msg := st.session_state.pop("up_msg", None):
    st.success(msg)
for f in st.session_state.pop("up_failed", []):
    st.error(f)

# -------------------------------------------------------------------- list
files = api.list_files(course_id)
with st.container(border=True):
    section(f"الملفات الموجودة ({len(files)})")
    if not files:
        st.info("لسه مفيش ملفات للمادة دي.")
    else:
        h = st.columns([4, 1.2, 1.5, 1.2, 1])
        for col, title in zip(h, ["الملف", "الحجم", "الحالة", "عدد القطع", ""]):
            col.markdown(f"<span class='muted'>{title}</span>", unsafe_allow_html=True)
        for f in files:
            c = st.columns([4, 1.2, 1.5, 1.2, 1])
            c[0].markdown(f"📄 {f['name']}")
            c[1].markdown(human_size(f["size"]))
            c[2].markdown(badge(f["status"]), unsafe_allow_html=True)
            c[3].markdown(str(f["chunks"]))
            if c[4].button("حذف", key=f"del_{f['id']}"):
                try:
                    api.delete_file(f["id"])
                    st.rerun()
                except ApiError as err:
                    st.error(str(err))

# ---------------------------------------------------------------- SQL tables
with st.container(border=True):
    section("جداول SQL للمادة",
            "الجداول والبيانات اللي أسئلة SQL بتتكتب عليها وبتتصحح عليها. بتتكتب مرة واحدة للمادة، وآخر واحدة هي اللي بتستخدم.")
    datasets = api.list_sql_datasets(course_id)
    if datasets:
        for d in datasets:
            st.markdown(f"🗄️ {d['name']}")
        ddl = api.course_sql_ddl(course_id)
        if ddl:
            with st.expander("شكل الجداول الحالية"):
                st.code(ddl, language="sql")
    else:
        st.info("لسه مفيش جداول SQL للمادة دي، فمينفعش تعمل أسئلة SQL.")

    with st.form("sql_dataset", clear_on_submit=True):
        name = st.text_input("اسم مجموعة الجداول", placeholder="مثلاً: University")
        setup_sql = st.text_area("سكريبت SQL", height=220,
                                 placeholder="CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT);\n"
                                             "INSERT INTO students VALUES (1, 'Sara'), (2, 'Omar');")
        if st.form_submit_button("حفظ الجداول", type="primary"):
            if len(name.strip()) < 2 or len(setup_sql.strip()) < 10:
                st.error("اكتب اسم وسكريبت SQL.")
            else:
                try:
                    api.add_sql_dataset(course_id, name.strip(), setup_sql)
                    st.session_state["up_msg"] = "اتحفظت الجداول، وهي اللي هتستخدم في أسئلة SQL الجاية."
                    st.rerun()
                except ApiError as err:
                    st.error(str(err))

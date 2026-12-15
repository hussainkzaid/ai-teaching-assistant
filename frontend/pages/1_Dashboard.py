"""Dashboard: numbers and shortcuts, different for teachers and students."""
import streamlit as st

from ui import badge, chips, page_link, require_login, section, setup_page

setup_page("لوحة التحكم", "📊")
api = require_login()
role = api.user["role"]

st.title("📊 لوحة التحكم")
st.markdown(f'<div class="muted">أهلًا {api.user["name"]}</div>', unsafe_allow_html=True)

KIND = {"content": "محتوى", "presentation": "عرض تقديمي"}

if role in ("doctor", "ta"):
    stats = api.stats()

    with st.container(border=True):
        section("المسودات", "اللي اتولّد بالذكاء الاصطناعي ومحتاج مراجعتك.")
        c1, c2, c3 = st.columns(3)
        c1.metric("في انتظار المراجعة", stats["pending"])
        c2.metric("معتمدة", stats["approved"])
        c3.metric("مرفوضة", stats["rejected"])

    with st.container(border=True):
        section("المادة والطلبة")
        c1, c2, c3 = st.columns(3)
        c1.metric("ملفات المادة", stats["files"])
        c2.metric("تسليمات الطلبة", stats["submissions"])
        c3.metric("محتاجة مراجعة", stats["to_grade"])

    with st.container(border=True):
        section("روابط سريعة")
        l1, l2, l3 = st.columns(3)
        with l1:
            page_link("pages/3_Create_Content.py", "إنشاء محتوى جديد", "✍️")
        with l2:
            page_link("pages/4_Review.py", "مراجعة المسودات", "✅")
        with l3:
            page_link("pages/2_Upload_Files.py", "رفع ملفات المادة", "📁")

    records = api.list_records()
    with st.container(border=True):
        section("آخر المسودات")
        if not records:
            st.info("لسه مفيش مسودات.")
        for r in records[:5]:
            d = r["draft"]
            a, b = st.columns([4, 1])
            a.markdown(f"**{d['title']}**  \n<span class='muted'>{KIND[r['kind']]}</span>", unsafe_allow_html=True)
            b.markdown(badge(r["status"]), unsafe_allow_html=True)
else:
    tasks = api.tasks()
    subs = api.my_submissions()
    submitted = {s["record_id"] for s in subs}
    waiting = sum(any(x["status"] == "pending" for x in s["results"].values()) for s in subs)

    with st.container(border=True):
        section("مهامك")
        c1, c2, c3 = st.columns(3)
        c1.metric("مهام متاحة", sum(t["kind"] == "content" and t["id"] not in submitted for t in tasks))
        c2.metric("اتسلّمت", len(subs))
        c3.metric("في انتظار التصحيح", waiting)
    with st.container(border=True):
        section("روابط سريعة")
        page_link("pages/5_Student_Tasks.py", "افتح المهام", "📝")

"""Dashboard: numbers and shortcuts, different for teachers and students."""
import streamlit as st

from ui import badge, page_link, require_login, section, setup_page, tr

setup_page(tr("لوحة التحكم", "Dashboard"), ":material/dashboard:")
api = require_login()
role = api.user["role"]

st.title(tr("لوحة التحكم", "Dashboard"))
st.markdown(f'<div class="muted">{tr("أهلاً بك،", "Welcome back,")} {api.user["name"]}</div>', unsafe_allow_html=True)

KIND = {
    "content": tr("محتوى تقييمي", "Assessment Content"),
    "presentation": tr("عرض تقديمي", "Presentation"),
}

if role in ("doctor", "ta"):
    stats = api.stats()

    with st.container(border=True):
        section(
            tr("حالة المسودات", "Drafts Overview"),
            tr("المحتوى الذي تم توليده بالذكاء الاصطناعي وبانتظار مراجعتك.", "AI-generated content awaiting your review."),
        )
        c1, c2, c3 = st.columns(3)
        c1.metric(tr("في انتظار المراجعة", "Pending Review"), stats["pending"])
        c2.metric(tr("معتمدة", "Approved"), stats["approved"])
        c3.metric(tr("مرفوضة", "Rejected"), stats["rejected"])

    with st.container(border=True):
        section(tr("المادة والطلاب", "Course & Students"))
        c1, c2, c3 = st.columns(3)
        c1.metric(tr("ملفات المادة", "Course Files"), stats["files"])
        c2.metric(tr("تسليمات الطلاب", "Student Submissions"), stats["submissions"])
        c3.metric(tr("بانتظار التصحيح", "Needs Grading"), stats["to_grade"])

    with st.container(border=True):
        section(tr("وصول سريع", "Quick Actions"))
        l1, l2, l3 = st.columns(3)
        with l1:
            page_link("pages/3_Create_Content.py", tr("إنشاء محتوى جديد", "Create New Content"), ":material/edit_document:")
        with l2:
            page_link("pages/4_Review.py", tr("مراجعة المسودات", "Review Drafts"), ":material/fact_check:")
        with l3:
            page_link("pages/2_Upload_Files.py", tr("رفع ملفات المادة", "Upload Course Files"), ":material/folder_open:")

    records = api.list_records()
    with st.container(border=True):
        section(tr("أحدث المسودات", "Recent Drafts"))
        if not records:
            st.info(tr("لا توجد مسودات حتى الآن.", "No drafts created yet."))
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
        section(tr("ملخص مهامك", "Your Tasks Summary"))
        c1, c2, c3 = st.columns(3)
        c1.metric(
            tr("مهام متاحة", "Available Tasks"),
            sum(t["kind"] == "content" and t["id"] not in submitted for t in tasks),
        )
        c2.metric(tr("تم التسليم", "Submitted"), len(subs))
        c3.metric(tr("في انتظار التصحيح", "Pending Grading"), waiting)

    with st.container(border=True):
        section(tr("وصول سريع", "Quick Actions"))
        page_link("pages/5_Student_Tasks.py", tr("الانتقال إلى مهامي", "Go to My Tasks"), ":material/assignment:")
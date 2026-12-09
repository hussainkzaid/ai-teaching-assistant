import streamlit as st

st.set_page_config(
    page_title="AI Teaching Assistant",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# دعم العربية (RTL)
st.markdown("""
<style>
    .stApp {
        direction: rtl;
        text-align: right;
    }
    h1, h2, h3 {
        text-align: right;
    }
</style>
""", unsafe_allow_html=True)

st.title("🎓 AI Teaching Assistant")
st.markdown("### مساعد ذكي للدكاترة والمعيدين")

st.info("الواجهة لسه تحت التطوير. قريبًا هتلاقي هنا: الشات، رفع الملفات، وتوليد الامتحانات.")

# Sidebar
with st.sidebar:
    st.header("القائمة")
    page = st.radio(
        "اختر الصفحة",
        ["الشات", "رفع ملفات", "توليد امتحان", "مراجعة النتائج", "الإعدادات"]
    )

if page == "الشات":
    st.subheader("أسئلة على المادة")
    user_question = st.chat_input("اكتب سؤالك هنا...")
    if user_question:
        st.write(f"**سؤالك:** {user_question}")
        st.write("*(الرد هيجي من الـ Course Chat Agent قريبًا)*")

elif page == "رفع ملفات":
    st.subheader("رفع ملفات المادة")
    uploaded_files = st.file_uploader(
        "اختر ملفات PDF أو DOCX أو PPTX",
        type=["pdf", "docx", "pptx"],
        accept_multiple_files=True
    )
    if uploaded_files:
        for file in uploaded_files:
            st.success(f"تم اختيار: {file.name}")

elif page == "توليد امتحان":
    st.subheader("توليد امتحان")
    st.write("قريبًا...")

elif page == "مراجعة النتائج":
    st.subheader("مراجعة النتائج (Human Review)")
    st.write("قريبًا...")

else:
    st.subheader("الإعدادات")
    st.write("قريبًا...")

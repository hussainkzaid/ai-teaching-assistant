"""Doctor asks for a quiz / exam / assignment, or a presentation about a topic.

Builds exactly the JSON of Role 6's ContentRequest / PresentationRequest.
"""
import streamlit as st

from api_client import ApiError
from ui import chips, page_link, require_login, section, setup_page


def gen_error(err: ApiError) -> str:
    if "No course material" in str(err):
        return "مفيش ملفات جاهزة للمادة دي. ارفع ملفات المادة من صفحة «ملفات المادة» واستنى لحد ما تبقى جاهزة."
    return f"فشل التوليد: {err}"


setup_page("إنشاء محتوى", "✍️")
api = require_login(("doctor", "ta"))

CONTENT_TYPES = {"quiz": "كويز", "exam": "امتحان", "assignment": "واجب"}
DIFFICULTY = {"easy": "سهل", "medium": "متوسط", "hard": "صعب"}
QUESTION_TYPES = {"mcq": "اختيار من متعدد", "true_false": "صح / غلط", "short_answer": "إجابة قصيرة",
                  "essay": "مقال", "sql": "SQL"}
LANGUAGES = {"auto": "نفس لغة ملفات المادة", "ar": "عربي", "en": "English"}

st.title("✍️ إنشاء محتوى جديد")
st.markdown('<div class="muted">المخرجات دايمًا مسودة. مفيش حاجة بتتنشر غير بعد ما تراجعها وتوافق عليها.</div>',
            unsafe_allow_html=True)

courses = {c["id"]: c["name"] for c in api.courses()}
course_id = st.selectbox("المادة", list(courses), format_func=courses.get)


def show_result(rec: dict):
    d = rec["draft"]
    with st.container(border=True):
        st.success(f"اتعملت المسودة: {d['title']}")
        if rec["kind"] == "content":
            chips([("عدد الأسئلة", len(d["questions"])), ("مجموع الدرجات", f"{d.get('total_points', sum(q.get('points', 0) for q in d['questions'])):g}"),
                   ("النوع", CONTENT_TYPES[d["content_type"]]), ("الصعوبة", DIFFICULTY[d["difficulty"]])])
        else:
            chips([("عدد الشرائح", len(d["slides"]))])
        for w in d.get("warnings", []):
            st.warning(w)
        page_link("pages/4_Review.py", "افتح المراجعة", "✅")


tab_quiz, tab_pres = st.tabs(["📝 كويز / امتحان / واجب", "📽️ عرض تقديمي"])

# ----------------------------------------------------------------- quiz
with tab_quiz:
    # no st.form here: the SQL tables box must appear as soon as "SQL" is picked
    with st.container(border=True):
        section("١. إيه المطلوب؟")
        topic = st.text_input("الموضوع", placeholder="مثال: Primary and foreign keys", max_chars=200)
        c1, c2, c3 = st.columns(3)
        content_type = c1.selectbox("النوع", list(CONTENT_TYPES), format_func=CONTENT_TYPES.get)
        difficulty = c2.selectbox("الصعوبة", list(DIFFICULTY), index=1, format_func=DIFFICULTY.get)
        language = c3.selectbox("اللغة", list(LANGUAGES), format_func=LANGUAGES.get)

    with st.container(border=True):
        section("٢. الأسئلة")
        c4, c5 = st.columns(2)
        num_questions = c4.number_input("عدد الأسئلة", min_value=1, max_value=30, value=5, step=1)
        points = c5.number_input("درجة كل سؤال", min_value=0.5, value=2.0, step=0.5)
        types = st.multiselect("أنواع الأسئلة", list(QUESTION_TYPES), default=["mcq", "short_answer"],
                               format_func=QUESTION_TYPES.get)
        ddl = ""
        if "sql" in types:
            ddl = st.text_area("جداول الـ SQL (CREATE TABLE)", value=api.course_sql_ddl(course_id), height=110,
                               help="بتيجي من قاعدة بيانات المصحح. أسئلة الـ SQL بتتكتب على الجداول دي بس.")

    with st.container(border=True):
        section("٣. ملاحظات إضافية", "اختياري. دي تفضيلات للموديل، مش أوامر.")
        extra = st.text_area("ملاحظات", max_chars=500, label_visibility="collapsed",
                             placeholder="مثال: ركّز على أمثلة 3NF")

    submitted = st.button("إنشاء المسودة", type="primary")

    if submitted:
        errors = []
        if len(topic.strip()) < 2:
            errors.append("اكتب الموضوع.")
        if not types:
            errors.append("اختار نوع سؤال واحد على الأقل.")
        if "sql" in types and not ddl.strip():
            errors.append("أسئلة SQL محتاجة جداول (CREATE TABLE). المادة دي مفيهاش جداول جاهزة، اكتبها فوق.")
        for e in errors:
            st.error(e)
        if not errors:
            payload = {"course_id": course_id, "topic": topic.strip(), "content_type": content_type,
                       "difficulty": difficulty, "num_questions": int(num_questions),
                       "question_types": types, "points_per_question": float(points),
                       "language": language}
            if extra.strip():
                payload["extra_instructions"] = extra.strip()
            if "sql" in types:
                payload["sql_schema_ddl"] = ddl.strip()
            try:
                with st.spinner("بنجهّز المسودة من ملفات المادة..."):
                    st.session_state["last_record"] = api.generate_content(payload)
            except ApiError as err:
                st.error(gen_error(err))

    rec = st.session_state.get("last_record")
    if rec and rec["kind"] == "content":
        show_result(rec)

# --------------------------------------------------------- presentation
with tab_pres:
    with st.container(border=True):
        section("إيه العرض المطلوب؟")
        p_topic = st.text_input("موضوع العرض", placeholder="مثال: Database normalization", max_chars=200,
                                key="p_topic")
        p1, p2 = st.columns(2)
        slides = p1.number_input("عدد الشرائح", min_value=3, max_value=30, value=8, step=1)
        p_lang = p2.selectbox("اللغة", list(LANGUAGES), format_func=LANGUAGES.get, key="p_lang")
        p_extra = st.text_area("ملاحظات إضافية (اختياري)", max_chars=500, key="p_extra",
                               placeholder="مثال: للفرقة الأولى، بأمثلة بسيطة")
    p_submit = st.button("إنشاء العرض", type="primary")

    if p_submit:
        if len(p_topic.strip()) < 2:
            st.error("اكتب موضوع العرض.")
        else:
            payload = {"course_id": course_id, "topic": p_topic.strip(), "num_slides": int(slides),
                       "language": p_lang}
            if p_extra.strip():
                payload["extra_instructions"] = p_extra.strip()
            try:
                with st.spinner("بنجهّز العرض من ملفات المادة..."):
                    st.session_state["last_presentation"] = api.generate_presentation(payload)
            except ApiError as err:
                st.error(gen_error(err))

    rec = st.session_state.get("last_presentation")
    if rec:
        show_result(rec)

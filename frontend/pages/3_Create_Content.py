"""Doctor asks for a quiz / exam / assignment, or a presentation about a topic.

Builds exactly the JSON of Role 6's ContentRequest / PresentationRequest.
"""
import streamlit as st

from api_client import ApiError
from ui import chips, page_link, require_login, section, setup_page, tr



def gen_error(err: ApiError) -> str:
    if "No course material" in str(err):
        return tr("مفيش ملفات جاهزة للمادة دي. ارفع ملفات المادة من صفحة «ملفات المادة» واستنى لحد ما تبقى جاهزة.",
                  "This course has no ready files yet. Upload the course files on the «Course Files» page and wait until they are ready.")
    return tr(f"فشل التوليد: {err}", f"Generation failed: {err}")


setup_page(tr("إنشاء محتوى", "Create Content"), ":material/edit_document:")
api = require_login(("doctor", "ta"))

CONTENT_TYPES = {
    "quiz": tr("كويز", "Quiz"),
    "exam": tr("امتحان", "Exam"),
    "assignment": tr("واجب", "Assignment"),
}
DIFFICULTY = {
    "easy": tr("سهل", "Easy"),
    "medium": tr("متوسط", "Medium"),
    "hard": tr("صعب", "Hard"),
}
QUESTION_TYPES = {
    "mcq": tr("اختيار من متعدد", "Multiple Choice (MCQ)"),
    "true_false": tr("صح / خطأ", "True / False"),
    "short_answer": tr("إجابة قصيرة", "Short Answer"),
    "essay": tr("مقالي", "Essay"),
    "sql": "SQL",
}
LANGUAGES = {
    "auto": tr("نفس لغة ملفات المادة", "Same as Course Files"),
    "ar": tr("العربية", "Arabic"),
    "en": "English",
}

st.title(tr("إنشاء محتوى جديد", "Create New Content"))
st.markdown(
    f'<div class="muted">{tr("تُحفظ المخرجات كمسودة أولية، ولا تُنشر للطلاب إلا بعد مراجعتك واعتمادها.", "Generated outputs are saved as drafts and will not be published until reviewed and approved.")}</div>',
    unsafe_allow_html=True,
)

courses = {c["id"]: c["name"] for c in api.courses()}
course_id = st.selectbox(tr("المادة الدراسية", "Course"), list(courses), format_func=courses.get)


def show_result(rec: dict):
    d = rec["draft"]
    with st.container(border=True):
        st.success(tr(f"تم إنشاء المسودة بنجاح: {d['title']}", f"Draft created successfully: {d['title']}"))
        if rec["kind"] == "content":
            questions = d.get("questions", [])
            total_points = d.get("total_points")
            if total_points is None:
                total_points = sum(q.get("points", 0) for q in questions)
            chips([
                (tr("عدد الأسئلة", "Questions"), len(questions)),
                (tr("إجمالي الدرجات", "Total Points"), f"{total_points:g}"),
                (tr("النوع", "Type"), CONTENT_TYPES[d["content_type"]]),
                (tr("مستوى الصعوبة", "Difficulty"), DIFFICULTY[d["difficulty"]]),
            ])
        else:
            chips([(tr("عدد الشرائح", "Slides"), len(d.get("slides", [])))])
        for w in d.get("warnings", []):
            st.warning(w)
        page_link("pages/4_Review.py", tr("الانتقال إلى مراجعة المسودة", "Open Draft Review"), ":material/fact_check:")


tab_quiz, tab_pres = st.tabs([
    tr("كويز / امتحان / واجب", "Quiz / Exam / Assignment"),
    tr("عرض تقديمي", "Presentation"),
])

# ----------------------------------------------------------------- quiz
with tab_quiz:
    with st.container(border=True):
        section(tr("1. الإعدادات الأساسية", "1. Basic Configuration"))
        topic = st.text_input(
            tr("الموضوع", "Topic"),
            placeholder=tr("مثال: Primary and foreign keys", "e.g. Primary and foreign keys"),
            max_chars=200,
        )
        c1, c2, c3 = st.columns(3)
        content_type = c1.selectbox(tr("نوع التقييم", "Assessment Type"), list(CONTENT_TYPES), format_func=CONTENT_TYPES.get)
        difficulty = c2.selectbox(tr("مستوى الصعوبة", "Difficulty"), list(DIFFICULTY), index=1, format_func=DIFFICULTY.get)
        language = c3.selectbox(tr("لغة المحتوى", "Content Language"), list(LANGUAGES), format_func=LANGUAGES.get)

    with st.container(border=True):
        section(tr("2. مواصفات الأسئلة", "2. Question Specifications"))
        c4, c5 = st.columns(2)
        num_questions = c4.number_input(tr("عدد الأسئلة", "Number of Questions"), min_value=1, max_value=30, value=5, step=1)
        points = c5.number_input(tr("الدرجة لكل سؤال", "Points per Question"), min_value=0.5, value=2.0, step=0.5)
        types = st.multiselect(
            tr("أنواع الأسئلة المطلوبة", "Question Types"),
            list(QUESTION_TYPES),
            default=["mcq", "short_answer"],
            format_func=QUESTION_TYPES.get,
        )
        ddl = ""
        if "sql" in types:
            ddl = st.text_area(
                tr("هيكل جداول SQL (CREATE TABLE)", "SQL Table Schema (CREATE TABLE)"),
                value=api.course_sql_ddl(course_id),
                height=110,
                help=tr(
                    "يتم جلبها من إعدادات المادة. تُصاغ أسئلة SQL بناءً على هذه الجداول فقط.",
                    "Loaded from course SQL settings. SQL questions will strictly reference these tables.",
                ),
            )

    with st.container(border=True):
        section(
            tr("3. توجيهات إضافية", "3. Additional Guidelines"),
            tr("اختياري: تفضيلات توجيهية لصياغة الأسئلة.", "Optional: stylistic or focus preferences for generation."),
        )
        extra = st.text_area(
            tr("ملاحظات", "Notes"),
            max_chars=500,
            label_visibility="collapsed",
            placeholder=tr("مثال: التركيز على أمثلة التطبيع 3NF", "e.g. Focus on 3NF normalization examples"),
        )

    submitted = st.button(tr("توليد المسودة", "Generate Draft"), type="primary", icon=":material/auto_awesome:")

    if submitted:
        errors = []
        if len(topic.strip()) < 2:
            errors.append(tr("يرجى إدخال موضوع التقييم.", "Please enter a valid topic."))
        if not types:
            errors.append(tr("يرجى اختيار نوع سؤال واحد على الأقل.", "Please select at least one question type."))
        if "sql" in types and not ddl.strip():
            errors.append(
                tr(
                    "أسئلة SQL تتطلب وجود جداول (CREATE TABLE). لم يتم تعريف جداول للمادة، يرجى كتابتها أعلاه.",
                    "SQL questions require table definitions (CREATE TABLE). No schema found; please enter it above.",
                )
            )
        for e in errors:
            st.error(e)
        if not errors:
            payload = {
                "course_id": course_id,
                "topic": topic.strip(),
                "content_type": content_type,
                "difficulty": difficulty,
                "num_questions": int(num_questions),
                "question_types": types,
                "points_per_question": float(points),
                "language": language,
            }
            if extra.strip():
                payload["extra_instructions"] = extra.strip()
            if "sql" in types:
                payload["sql_schema_ddl"] = ddl.strip()
            try:
                with st.spinner(tr("جاري توليد المسودة من ملفات المادة...", "Generating draft from course files...")):
                    st.session_state["last_record"] = api.generate_content(payload)
            except ApiError as err:
                st.error(gen_error(err))

    rec = st.session_state.get("last_record")
    if rec and rec["kind"] == "content":
        show_result(rec)

# --------------------------------------------------------- presentation
with tab_pres:
    with st.container(border=True):
        section(tr("إعدادات العرض التقديمي", "Presentation Configuration"))
        p_topic = st.text_input(
            tr("موضوع العرض", "Presentation Topic"),
            placeholder=tr("مثال: Database normalization", "e.g. Database normalization"),
            max_chars=200,
            key="p_topic",
        )
        p1, p2 = st.columns(2)
        slides = p1.number_input(tr("عدد الشرائح", "Number of Slides"), min_value=3, max_value=30, value=8, step=1)
        p_lang = p2.selectbox(tr("لغة العرض", "Presentation Language"), list(LANGUAGES), format_func=LANGUAGES.get, key="p_lang")
        p_extra = st.text_area(
            tr("توجيهات إضافية (اختياري)", "Additional Guidelines (Optional)"),
            max_chars=500,
            key="p_extra",
            placeholder=tr("مثال: موجه لطلاب السنة الأولى مع أمثلة مبسطة", "e.g. Targeted for freshmen with clear examples"),
        )
    p_submit = st.button(tr("توليد العرض التقديمي", "Generate Presentation"), type="primary", icon=":material/slideshow:")

    if p_submit:
        if len(p_topic.strip()) < 2:
            st.error(tr("يرجى إدخال موضوع العرض التقديمي.", "Please enter a presentation topic."))
        else:
            payload = {
                "course_id": course_id,
                "topic": p_topic.strip(),
                "num_slides": int(slides),
                "language": p_lang,
            }
            if p_extra.strip():
                payload["extra_instructions"] = p_extra.strip()
            try:
                with st.spinner(tr("جاري إعداد العرض التقديمي من ملفات المادة...", "Generating presentation from course files...")):
                    st.session_state["last_presentation"] = api.generate_presentation(payload)
            except ApiError as err:
                st.error(gen_error(err))

    rec = st.session_state.get("last_presentation")
    if rec:
        show_result(rec)
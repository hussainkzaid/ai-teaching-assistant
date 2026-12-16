"""Shared look & behaviour of every page: Bilingual (AR/EN), RTL/LTR, login check, sidebar."""
import streamlit as st
import streamlit.components.v1 as components

from api_client import Api, USE_MOCK

BASE_CSS = """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700&family=Inter:wght@400;500;600;700&display=swap');
  /*DIR_VARS*/

  /* 1. ألوان الوضع الفاتح (Light Mode) */
  :root, .stApp {
    --c-accent: #0B5E58;
    --c-heading: #111827;
    --c-muted: #4B5563;
    --c-strong: #1F2937;
    --c-card-bg: #FFFFFF;
    --c-card-bd: #E2E8F0;
    --c-chip-bg: #F1F5F9;
    --c-chip-bd: #CBD5E1;

    --c-warn-bg: #FEF3C7;
    --c-warn-fg: #92400E;
    --c-ok-bg: #D1FAE5;
    --c-ok-fg: #065F46;
    --c-bad-bg: #FEE2E2;
    --c-bad-fg: #991B1B;
    --c-info-bg: #DBEAFE;
    --c-info-fg: #1E40AF;
  }

  /* 2. ألوان الوضع الليلي المتناسقة (Dark Mode) */
  html.st-dark-theme,
  html.st-dark-theme .stApp {
    --c-accent: #2DD4BF;
    --c-heading: #F3F4F6;
    --c-muted: #9CA3AF;
    --c-strong: #E5E7EB;
    --c-card-bg: #161B22;
    --c-card-bd: #30363D;
    --c-chip-bg: #21262D;
    --c-chip-bd: #3B424B;

    --c-warn-bg: rgba(245, 158, 11, 0.16);
    --c-warn-fg: #FCD34D;
    --c-ok-bg: rgba(16, 185, 129, 0.16);
    --c-ok-fg: #6EE7B7;
    --c-bad-bg: rgba(239, 68, 68, 0.16);
    --c-bad-fg: #FCA5A5;
    --c-info-bg: rgba(59, 130, 246, 0.16);
    --c-info-fg: #93C5FD;
  }

  html, body, .stApp, [data-testid="stSidebar"] {
    direction: var(--dir);
  }
  .stApp {
    font-family: var(--font-stack);
  }
  .block-container {
    max-width: 1120px;
    padding-top: 2.2rem;
    padding-bottom: 4rem;
  }
  .stApp, .stMarkdown, label, p, h1, h2, h3, h4, .stRadio label, .stCheckbox label {
    text-align: var(--align);
  }
  h1 {
    font-weight: 700;
    letter-spacing: -0.01em;
    margin-bottom: 0.25rem;
    color: var(--c-heading);
  }
  h2, h3 {
    font-weight: 600;
    margin-top: 0.35rem;
    color: var(--c-heading);
  }
  [data-testid="stVerticalBlock"] {
    gap: 1.05rem;
  }
  /* البلوك الكبير الخارجي */
  [data-testid="stVerticalBlockBorderWrapper"] {
    background-color: var(--c-card-bg) !important;
    border: 1px solid var(--c-card-bd) !important;
    border-radius: 12px !important;
    padding: 0.85rem 1.05rem !important;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
    transition: background-color 0.2s ease, border-color 0.2s ease;
  }
  [data-testid="stExpander"] details {
    background-color: var(--c-card-bg) !important;
    border-radius: 10px !important;
    border: 1px solid var(--c-card-bd) !important;
    padding: 0.25rem 0.4rem;
  }
  /* Code, SQL and numbers remain strictly LTR */
  code, pre, .ltr, [data-testid="stCode"] {
    direction: ltr !important;
    text-align: left !important;
  }
  .stTabs [role="tablist"] {
    gap: 0.75rem;
    border-bottom: 1px solid var(--c-card-bd);
  }
  .stTabs [role="tab"] {
    font-weight: 600;
    padding-bottom: 0.6rem;
  }
  /* مربعات الأرقام (Metrics) */
  [data-testid="stMetric"] {
    background-color: var(--c-chip-bg) !important;
    border: 1px solid var(--c-chip-bd) !important;
    border-radius: 10px !important;
    padding: 0.85rem 1.1rem !important;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
    transition: background-color 0.2s ease, border-color 0.2s ease;
  }
  [data-testid="stMetricLabel"],
  [data-testid="stMetricLabel"] p {
    color: var(--c-muted) !important;
    font-weight: 600 !important;
  }
  [data-testid="stMetricValue"],
  [data-testid="stMetricValue"] div {
    font-weight: 700 !important;
    color: var(--c-accent) !important;
  }
  .muted {
    color: var(--c-muted);
    font-size: 0.92rem;
    margin: -0.25rem 0 0.5rem 0;
    line-height: 1.5;
  }
  .sec-title {
    font-size: 1.08rem;
    font-weight: 700;
    margin: 0.1rem 0 0.15rem 0;
    color: var(--c-accent);
  }
  .sub-title {
    font-size: 0.94rem;
    font-weight: 600;
    margin: 0.45rem 0 0.15rem 0;
    color: var(--c-strong);
  }
  .chips {
    display: flex;
    flex-wrap: wrap;
    gap: 0.55rem;
    margin: 0.3rem 0 0.5rem 0;
  }
  .chip {
    background: var(--c-chip-bg);
    border: 1px solid var(--c-chip-bd);
    border-radius: 8px;
    padding: 5px 13px;
    font-size: 0.86rem;
    color: var(--c-strong);
  }
  .chip b {
    color: var(--c-accent);
    font-weight: 600;
  }
  .badge {
    display: inline-block;
    padding: 3px 12px;
    border-radius: 999px;
    font-size: 0.8rem;
    font-weight: 600;
    letter-spacing: 0.01em;
  }
  .b-ai       { background: var(--c-info-bg); color: var(--c-info-fg); }
  .b-pending  { background: var(--c-warn-bg); color: var(--c-warn-fg); }
  .b-approved { background: var(--c-ok-bg);   color: var(--c-ok-fg); }
  .b-rejected { background: var(--c-bad-bg);  color: var(--c-bad-fg); }
  .b-graded   { background: var(--c-ok-bg);   color: var(--c-ok-fg); }
  .b-ready    { background: var(--c-ok-bg);   color: var(--c-ok-fg); }

  .src {
    font-size: 0.82rem;
    color: var(--c-muted);
    direction: ltr;
    text-align: left;
    background: var(--c-chip-bg);
    border-left: 3px solid var(--c-accent);
    padding: 6px 10px;
    border-radius: 4px;
    margin-bottom: 6px;
  }
  .src b {
    color: var(--c-strong);
  }
  .user-card {
    background: var(--c-chip-bg);
    border: 1px solid var(--c-chip-bd);
    border-radius: 10px;
    padding: 0.75rem 0.9rem;
    margin-bottom: 0.5rem;
  }
  .user-card-name {
    font-weight: 700;
    font-size: 0.98rem;
    color: var(--c-heading);
  }
  .user-card-role {
    font-size: 0.82rem;
    color: var(--c-accent);
    font-weight: 600;
    margin-top: 2px;
  }
  /* إخفاء حاوية السكربت المخفي عشان متاخدش مساحة */
  iframe[height="0"] {
    display: none !important;
  }
  /* Fix Streamlit sidebar collapse behavior in RTL */
  /*RTL_SIDEBAR_FIX*/
</style>
"""

THEME_SYNC_JS = """
<script>
(function() {
  const doc = window.parent.document;
  function syncTheme() {
    const app = doc.querySelector('.stApp') || doc.body;
    const bg = window.parent.getComputedStyle(app).backgroundColor;
    const rgb = bg.match(/\\d+/g);
    if (rgb && rgb.length >= 3) {
      const brightness = (parseInt(rgb[0]) * 299 + parseInt(rgb[1]) * 587 + parseInt(rgb[2]) * 114) / 1000;
      if (brightness < 128) {
        doc.documentElement.classList.add('st-dark-theme');
      } else {
        doc.documentElement.classList.remove('st-dark-theme');
      }
    }
  }
  syncTheme();
  const observer = new MutationObserver(syncTheme);
  observer.observe(doc.body, { attributes: true, subtree: true, attributeFilter: ['style', 'class', 'data-theme'] });
})();
</script>
"""

TEXT = {
    "ar": {
        "lang_toggle": "English",
        "login_title": "تسجيل الدخول",
        "signup_title": "حساب جديد",
        "nav_dashboard": "لوحة التحكم",
        "nav_create": "إنشاء محتوى",
        "nav_review": "مراجعة المسودات",
        "nav_grade": "تصحيح التسليمات",
        "nav_files": "ملفات المادة",
        "nav_tasks": "مهامي",
        "role_doctor": "دكتور",
        "role_ta": "معيد",
        "role_student": "طالب",
        "status_pending_review": "في انتظار المراجعة",
        "status_approved": "معتمد",
        "status_rejected": "مرفوض",
        "status_pending": "في انتظار التصحيح",
        "status_ai_graded": "تصحيح مبدئي (AI)",
        "status_graded": "تم التصحيح",
        "status_ready": "جاهز",
        "status_processing": "جاري المعالجة",
        "status_failed": "فشلت المعالجة",
        "login_required": "يرجى تسجيل الدخول أولاً.",
        "unauthorized": "هذه الصفحة غير متاحة لصلاحيات حسابك.",
        "mock_badge": "وضع تجريبي: بيانات افتراضية",
        "logout_btn": "تسجيل الخروج",
    },
    "en": {
        "lang_toggle": "العربية",
        "login_title": "Sign In",
        "signup_title": "Create Account",
        "nav_dashboard": "Dashboard",
        "nav_create": "Create Content",
        "nav_review": "Review Drafts",
        "nav_grade": "Grade Submissions",
        "nav_files": "Course Files",
        "nav_tasks": "My Tasks",
        "role_doctor": "Professor",
        "role_ta": "Teaching Assistant",
        "role_student": "Student",
        "status_pending_review": "Pending Review",
        "status_approved": "Approved",
        "status_rejected": "Rejected",
        "status_pending": "Pending Grading",
        "status_ai_graded": "AI Provisional Grade",
        "status_graded": "Graded",
        "status_ready": "Ready",
        "status_processing": "Processing",
        "status_failed": "Processing Failed",
        "login_required": "Please sign in first.",
        "unauthorized": "This page is not available for your account role.",
        "mock_badge": "Demo Mode: Mock Data",
        "logout_btn": "Sign Out",
    },
}


def get_lang() -> str:
    if "ui_lang" not in st.session_state:
        st.session_state["ui_lang"] = "ar"
    return st.session_state["ui_lang"]


def t(key: str) -> str:
    lang = get_lang()
    return TEXT.get(lang, TEXT["ar"]).get(key, key)


def tr(ar_text: str, en_text: str) -> str:
    return ar_text if get_lang() == "ar" else en_text


def render_lang_switch(key_suffix: str = "sidebar"):
    label = f":material/language: {t('lang_toggle')}"
    if st.button(label, key=f"lang_btn_{key_suffix}", use_container_width=True):
        st.session_state["ui_lang"] = "en" if get_lang() == "ar" else "ar"
        st.rerun()


def build_css() -> str:
    lang = get_lang()
    is_ar = lang == "ar"
    dir_vars = (
        f":root{{"
        f"--dir:{'rtl' if is_ar else 'ltr'};"
        f"--align:{'right' if is_ar else 'left'};"
        f"--font-stack:{'\"Cairo\", \"Segoe UI\", Tahoma, sans-serif' if is_ar else '\"Inter\", \"Segoe UI\", Roboto, sans-serif'};"
        f"}}"
    )
    rtl_fix = '[data-testid="stSidebar"][data-collapsed="true"] { display: none !important; }' if is_ar else ""
    return (
        BASE_CSS.replace("/*DIR_VARS*/", dir_vars)
        .replace("/*RTL_SIDEBAR_FIX*/", rtl_fix)
    )


# page file -> (title_key, material_icon, roles allowed)
PAGES = [
    ("pages/1_Dashboard.py", "nav_dashboard", ":material/dashboard:", ("doctor", "ta", "student")),
    ("pages/3_Create_Content.py", "nav_create", ":material/edit_document:", ("doctor", "ta")),
    ("pages/4_Review.py", "nav_review", ":material/fact_check:", ("doctor", "ta")),
    ("pages/6_Grade_Submissions.py", "nav_grade", ":material/grading:", ("doctor", "ta")),
    ("pages/2_Upload_Files.py", "nav_files", ":material/folder_open:", ("doctor", "ta")),
    ("pages/5_Student_Tasks.py", "nav_tasks", ":material/assignment:", ("student",)),
]

STATUS_CLASS = {
    "pending_review": "b-pending",
    "approved": "b-approved",
    "rejected": "b-rejected",
    "pending": "b-pending",
    "ai_graded": "b-ai",
    "graded": "b-graded",
    "ready": "b-ready",
    "processing": "b-pending",
    "failed": "b-rejected",
}


def role_label(role: str) -> str:
    return t(f"role_{role}") if f"role_{role}" in TEXT["ar"] else role


def status_label(status: str) -> str:
    return t(f"status_{status}") if f"status_{status}" in TEXT["ar"] else status


def setup_page(title: str, icon: str = ":material/school:"):
    st.set_page_config(page_title=title, page_icon=icon, layout="wide")
    st.markdown(build_css(), unsafe_allow_html=True)
    components.html(THEME_SYNC_JS, height=0, width=0)


def current_api() -> Api | None:
    return st.session_state.get("api")


def require_login(roles: tuple[str, ...] | None = None) -> Api:
    """Stop the page unless a user is logged in (and has one of `roles`)."""
    api = current_api()
    if api is None:
        st.warning(t("login_required"))
        st.stop()
    if roles and api.user["role"] not in roles:
        st.error(t("unauthorized"))
        st.stop()
    sidebar_user(api)
    return api


def sidebar_user(api: Api):
    with st.sidebar:
        st.markdown(
            f"""
            <div class="user-card">
                <div class="user-card-name">{api.user['name']}</div>
                <div class="user-card-role">{role_label(api.user['role'])}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if USE_MOCK:
            st.caption(t("mock_badge"))
        render_lang_switch("sidebar")
        if st.button(f":material/logout: {t('logout_btn')}", use_container_width=True):
            lang = get_lang()
            st.session_state.clear()
            st.session_state["ui_lang"] = lang
            st.rerun()


def page_link(path: str, label: str, icon: str | None = None):
    """st.page_link that never crashes the page (e.g. when a page runs on its own)."""
    try:
        st.page_link(path, label=label, icon=icon)
    except Exception:
        st.caption(label)


def badge(status: str) -> str:
    cls = STATUS_CLASS.get(status, "b-pending")
    name = status_label(status)
    return f'<span class="badge {cls}">{name}</span>'


def section(title: str, caption: str | None = None):
    """A clear section heading with an optional grey explanation under it."""
    st.markdown(f'<div class="sec-title">{title}</div>', unsafe_allow_html=True)
    if caption:
        st.markdown(f'<div class="muted">{caption}</div>', unsafe_allow_html=True)


def sub_title(text: str):
    st.markdown(f'<div class="sub-title">{text}</div>', unsafe_allow_html=True)


def chips(items: list[tuple[str, object]]):
    """A tidy row of small 'label value' tags."""
    html = "".join(f'<span class="chip">{label}: <b>{value}</b></span>' for label, value in items)
    st.markdown(f'<div class="chips">{html}</div>', unsafe_allow_html=True)


def human_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
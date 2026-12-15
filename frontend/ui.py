"""Shared look & behaviour of every page: Arabic (RTL), login check, sidebar."""
import streamlit as st

from api_client import Api, USE_MOCK

RTL_CSS = """
<style>
  /*THEME_VARS*/
  html, body, .stApp, [data-testid="stSidebar"] { direction: rtl; }
  .stApp { font-family: "Segoe UI", Tahoma, "Noto Sans Arabic", Arial, sans-serif; }
  .block-container { max-width: 1050px; padding-top: 2.2rem; padding-bottom: 4rem; }
  .stApp, .stMarkdown, label, p, h1, h2, h3, h4 { text-align: right; }
  h1 { margin-bottom: .2rem; }
  h3 { margin-top: .4rem; }
  [data-testid="stVerticalBlock"] { gap: 1.1rem; }
  [data-testid="stVerticalBlockBorderWrapper"] { padding: .4rem .5rem; }
  [data-testid="stExpander"] details { padding: .2rem .3rem; }
  /* code, SQL and numbers stay left-to-right */
  code, pre, .ltr, [data-testid="stCode"] { direction: ltr; text-align: left; }
  .stTabs [role="tablist"] { gap: .6rem; }

  .muted { color: var(--c-muted); font-size: .92rem; margin: -.4rem 0 .4rem 0; }
  .sec-title { font-size: 1.1rem; font-weight: 700; margin: .2rem 0 0 0; color: var(--c-accent); }
  .sub-title { font-size: .95rem; font-weight: 700; margin: .4rem 0 .1rem 0; color: var(--c-strong); }
  .chips { display: flex; flex-wrap: wrap; gap: .5rem; margin: .2rem 0 .4rem 0; }
  .chip { background: var(--c-chip-bg); border: 1px solid var(--c-chip-bd); border-radius: 8px; padding: 4px 12px; font-size: .88rem; }
  .chip b { color: var(--c-accent); }
  .badge { display:inline-block; padding: 3px 12px; border-radius: 12px; font-size: .82rem; }
  .b-ai       { background:var(--c-info-bg); color:var(--c-info-fg); }
  .b-pending  { background:var(--c-warn-bg); color:var(--c-warn-fg); }
  .b-approved { background:var(--c-ok-bg); color:var(--c-ok-fg); }
  .b-rejected { background:var(--c-bad-bg); color:var(--c-bad-fg); }
  .b-graded   { background:var(--c-ok-bg); color:var(--c-ok-fg); }
  .b-ready    { background:var(--c-ok-bg); color:var(--c-ok-fg); }
  .src { font-size: .82rem; color: var(--c-muted); direction: ltr; text-align: left; padding: 4px 0; }
  .src b { color: var(--c-strong); }
  /* RTL: the sidebar sits on the right; when collapsed, hide it completely (Streamlit slides it the wrong way in RTL) */
  [data-testid="stSidebar"][data-collapsed="true"] { display: none !important; }
</style>
"""

LIGHT = {"accent": "#0F766E", "muted": "#6B7280", "strong": "#374151", "chip-bg": "#F1F5F4", "chip-bd": "#E2E8E6",
         "warn-bg": "#FEF3C7", "warn-fg": "#92400E", "ok-bg": "#D1FAE5", "ok-fg": "#065F46",
         "bad-bg": "#FEE2E2", "bad-fg": "#991B1B", "info-bg": "#DBEAFE", "info-fg": "#1E40AF"}
DARK = {"accent": "#2DD4BF", "muted": "#9CA3AF", "strong": "#E5E7EB", "chip-bg": "#1F2937", "chip-bd": "#374151",
        "warn-bg": "#4A3410", "warn-fg": "#FCD34D", "ok-bg": "#0B3B2E", "ok-fg": "#6EE7B7",
        "bad-bg": "#4C1D1D", "bad-fg": "#FCA5A5", "info-bg": "#1E3A5F", "info-fg": "#93C5FD"}


def theme_type() -> str:
    """'dark' or 'light' - whatever the user picked in Streamlit's Settings (or the OS default)."""
    try:
        return "dark" if st.context.theme.type == "dark" else "light"
    except Exception:
        return "light"


def rtl_css() -> str:
    pal = DARK if theme_type() == "dark" else LIGHT
    root = ":root{" + "".join(f"--c-{k}:{v};" for k, v in pal.items()) + "}"
    return RTL_CSS.replace("/*THEME_VARS*/", root)

# page file -> (title, icon, roles allowed). Single source of truth for the sidebar AND the page guards.
PAGES = [
    ("pages/1_Dashboard.py", "لوحة التحكم", "📊", ("doctor", "ta", "student")),
    ("pages/3_Create_Content.py", "إنشاء محتوى", "✍️", ("doctor", "ta")),
    ("pages/4_Review.py", "مراجعة المسودات", "✅", ("doctor", "ta")),
    ("pages/6_Grade_Submissions.py", "تصحيح التسليمات", "🧮", ("doctor", "ta")),
    ("pages/2_Upload_Files.py", "ملفات المادة", "📁", ("doctor", "ta")),
    ("pages/5_Student_Tasks.py", "مهامي", "📝", ("student",)),
]

ROLE_NAMES = {"doctor": "دكتور", "ta": "معيد", "student": "طالب"}
STATUS_NAMES = {"pending_review": "في انتظار المراجعة", "approved": "معتمد", "rejected": "مرفوض",
                "pending": "في انتظار التصحيح", "ai_graded": "تصحيح مبدئي (AI)", "graded": "اتصحّح", "ready": "جاهز"}
STATUS_CLASS = {"pending_review": "b-pending", "approved": "b-approved", "rejected": "b-rejected",
                "pending": "b-pending", "ai_graded": "b-ai", "graded": "b-graded", "ready": "b-ready"}


def setup_page(title: str, icon: str = "🎓"):
    st.set_page_config(page_title=title, page_icon=icon, layout="wide")
    st.markdown(rtl_css(), unsafe_allow_html=True)


def current_api() -> Api | None:
    return st.session_state.get("api")


def require_login(roles: tuple[str, ...] | None = None) -> Api:
    """Stop the page unless a user is logged in (and has one of `roles`)."""
    api = current_api()
    if api is None:
        st.warning("سجّل الدخول الأول.")
        st.stop()
    if roles and api.user["role"] not in roles:
        st.error("الصفحة دي مش متاحة لحسابك.")
        st.stop()
    sidebar_user(api)
    return api


def sidebar_user(api: Api):
    with st.sidebar:
        st.markdown(f"**{api.user['name']}**  \n{ROLE_NAMES.get(api.user['role'], api.user['role'])}")
        if USE_MOCK:
            st.caption("🧪 وضع تجريبي: بيانات وهمية")
        if st.button("تسجيل الخروج", width="stretch"):
            st.session_state.clear()
            st.rerun()


def page_link(path: str, label: str, icon: str | None = None):
    """st.page_link that never crashes the page (e.g. when a page runs on its own)."""
    try:
        st.page_link(path, label=label, icon=icon)
    except Exception:  # StreamlitPageNotFoundError
        st.caption(f"{icon or ''} {label}")


def badge(status: str) -> str:
    return f'<span class="badge {STATUS_CLASS[status]}">{STATUS_NAMES[status]}</span>'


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

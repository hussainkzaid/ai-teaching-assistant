"""Login page."""
import streamlit as st

import mock_data
from api_client import USE_MOCK, Api, ApiError
from ui import get_lang, render_lang_switch, role_label, setup_page, tr

setup_page(tr("تسجيل الدخول", "Sign In"), ":material/school:")
api = None

top_l, top_r = st.columns([5, 1])
with top_r:
    render_lang_switch("login")

st.title(tr("المساعد الذكي للتدريس", "AI Teaching Assistant"))
st.markdown(
    f'<div class="muted">{tr("منصة ذكية لتوليد ومراجعة المحتوى الأكاديمي والتقييم.", "An intelligent platform for generating, reviewing, and grading academic content.")}</div>',
    unsafe_allow_html=True,
)

with st.container(border=True):
    st.subheader(tr("تسجيل الدخول", "Sign In"))
    with st.form("login"):
        username = st.text_input(
            tr("اسم المستخدم", "Username") if USE_MOCK else tr("البريد الإلكتروني", "Email")
        )
        password = st.text_input(tr("كلمة المرور", "Password"), type="password")
        go = st.form_submit_button(tr("دخول", "Sign In"), type="primary")
    if go:
        try:
            lang = get_lang()
            st.session_state["api"] = Api.login(username.strip(), password)
            st.session_state["ui_lang"] = lang
            st.rerun()
        except ApiError as err:
            st.error(str(err))

if USE_MOCK:
    users_list = (", " if get_lang() == "en" else "، ").join(
        f"`{u}` ({role_label(v['role'])})" for u, v in mock_data.USERS.items()
    )
    st.info(
        tr(
            f"وضع تجريبي. حسابات للتجربة (كلمة المرور `demo`): {users_list}",
            f"Demo mode. Test accounts (password `demo`): {users_list}",
        )
    )

st.caption(
    tr(
        "ليس لديك حساب؟ انتقل إلى صفحة «حساب جديد» من القائمة الجانبية.",
        "Don't have an account? Select «Create Account» from the sidebar.",
    )
)
"""Login page."""
import streamlit as st

import mock_data
from api_client import USE_MOCK, Api, ApiError
from ui import ROLE_NAMES, setup_page

setup_page("تسجيل الدخول")
st.title("🎓 المساعد الذكي للتدريس")

with st.container(border=True):
    st.subheader("تسجيل الدخول")
    with st.form("login"):
        username = st.text_input("اسم المستخدم" if USE_MOCK else "الإيميل")
        password = st.text_input("كلمة المرور", type="password")
        go = st.form_submit_button("دخول", type="primary")
    if go:
        try:
            st.session_state["api"] = Api.login(username.strip(), password)
            st.rerun()
        except ApiError as err:
            st.error(str(err))

if USE_MOCK:
    st.info("🧪 وضع تجريبي. حسابات للتجربة (كلمة المرور `demo`): "
            + "، ".join(f"`{u}` ({ROLE_NAMES[v['role']]})" for u, v in mock_data.USERS.items()))
st.caption("معندكش حساب؟ افتح صفحة «حساب جديد» من القائمة الجانبية.")

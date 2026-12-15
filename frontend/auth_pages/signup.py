"""Sign-up page: students register freely, doctors/TAs need an invite code."""
import streamlit as st

import mock_data
from api_client import USE_MOCK, Api, ApiError
from ui import setup_page
from validation import backend_signup_problems, signup_problems

setup_page("حساب جديد")
st.title("🆕 إنشاء حساب جديد")

ROLE_CHOICES = {"طالب": "student", "معيد": "ta", "دكتور": "doctor"}

with st.container(border=True):
    with st.form("signup"):
        name = st.text_input("الاسم", placeholder="مثال: عبدالعزيز محمد")
        if USE_MOCK:
            username = st.text_input("اسم المستخدم", help="حروف إنجليزي وأرقام و _ فقط، من 3 لـ 30 حرف.")
            email = phone = ""
        else:  # the Backend signs up with email + phone, and makes the username from the email
            email = st.text_input("الإيميل")
            phone = st.text_input("رقم التليفون", placeholder="+201000000000")
            username = (email.split("@")[0] if email else "")
        c1, c2 = st.columns(2)
        with c1:
            password = st.text_input("كلمة المرور", type="password",
                                     help="6 حروف على الأقل." if USE_MOCK else
                                     "8 حروف على الأقل، وفيها حرف صغير وحرف كبير ورقم وعلامة من @$!%?.&-")
        with c2:
            confirm = st.text_input("تأكيد كلمة المرور", type="password")
        role_label = st.radio("نوع الحساب", list(ROLE_CHOICES), horizontal=True)
        invite = st.text_input("كود الدعوة (للدكتور والمعيد فقط)", type="password")
        go = st.form_submit_button("إنشاء الحساب", type="primary")

    if go:
        role = ROLE_CHOICES[role_label]
        problems = signup_problems(username.strip() if USE_MOCK else "user_ok", name, password, confirm, role, invite)
        if not USE_MOCK:
            problems += backend_signup_problems(email.strip(), phone.strip(), password)
        if problems:
            for p in problems:
                st.error(p)
        else:
            try:
                st.session_state["api"] = Api.signup(username.strip(), name.strip(), password, role, invite.strip(),
                                                     email=email.strip(), phone=phone.strip())
                st.rerun()
            except ApiError as err:
                st.error(str(err))

st.caption("الطالب بيسجّل لوحده. الدكتور والمعيد محتاجين كود دعوة من إدارة المادة.")
if USE_MOCK:
    st.info(f"🧪 وضع تجريبي: كود دعوة الدكتور/المعيد هو `{mock_data.TEACHER_INVITE_CODE}`")

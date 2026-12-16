"""Sign-up page: students register freely, doctors/TAs need an invite code."""
import streamlit as st

import mock_data
from api_client import USE_MOCK, Api, ApiError
from ui import get_lang, render_lang_switch, setup_page, tr
from validation import backend_signup_problems, signup_problems

setup_page(tr("حساب جديد", "Create Account"), ":material/person_add:")

top_l, top_r = st.columns([5, 1])
with top_r:
    render_lang_switch("signup")

st.title(tr("إنشاء حساب جديد", "Create a New Account"))

ROLE_CHOICES = {
    tr("طالب", "Student"): "student",
    tr("معيد", "Teaching Assistant"): "ta",
    tr("دكتور", "Professor"): "doctor",
}

with st.container(border=True):
    with st.form("signup"):
        name = st.text_input(
            tr("الاسم الكامل", "Full Name"),
            placeholder=tr("مثال: عبدالعزيز محمد", "e.g. Abdel-Aziz Mohamed"),
        )
        if USE_MOCK:
            username = st.text_input(
                tr("اسم المستخدم", "Username"),
                help=tr(
                    "حروف إنجليزية وأرقام و _ فقط، من 3 إلى 30 حرفاً.",
                    "English letters, numbers, and _ only (3 to 30 characters).",
                ),
            )
            email = phone = ""
        else:
            email = st.text_input(tr("البريد الإلكتروني", "Email"))
            phone = st.text_input(tr("رقم الهاتف", "Phone Number"), placeholder="+201000000000")
            username = email.split("@")[0] if email else ""

        c1, c2 = st.columns(2)
        with c1:
            password = st.text_input(
                tr("كلمة المرور", "Password"),
                type="password",
                help=(
                    tr("6 أحرف على الأقل.", "At least 6 characters.")
                    if USE_MOCK
                    else tr(
                        "8 أحرف على الأقل، وتحتوي على حرف صغير وحرف كبير ورقم ورمز خاص من @$!%?.&-",
                        "At least 8 characters, including lowercase, uppercase, number, and symbol (@$!%?.&-).",
                    )
                ),
            )
        with c2:
            confirm = st.text_input(tr("تأكيد كلمة المرور", "Confirm Password"), type="password")

        role_label_choice = st.radio(tr("نوع الحساب", "Account Role"), list(ROLE_CHOICES), horizontal=True)
        invite = st.text_input(
            tr("كود الدعوة (للدكتور والمعيد فقط)", "Invite Code (Professors & TAs only)"),
            type="password",
        )
        go = st.form_submit_button(tr("إنشاء الحساب", "Create Account"), type="primary")

    if go:
        role = ROLE_CHOICES[role_label_choice]
        problems = signup_problems(username.strip() if USE_MOCK else "user_ok", name, password, confirm, role, invite)
        if not USE_MOCK:
            problems += backend_signup_problems(email.strip(), phone.strip(), password)
        if problems:
            for p in problems:
                st.error(p)
        else:
            try:
                lang = get_lang()
                st.session_state["api"] = Api.signup(
                    username.strip(),
                    name.strip(),
                    password,
                    role,
                    invite.strip(),
                    email=email.strip(),
                    phone=phone.strip(),
                )
                st.session_state["ui_lang"] = lang
                st.rerun()
            except ApiError as err:
                st.error(str(err))

st.caption(
    tr(
        "يمكن للطلاب التسجيل مباشرة. يحتاج الدكتور والمعيد إلى كود دعوة من إدارة المادة.",
        "Students can register freely. Professors and TAs require an invite code from course administration.",
    )
)
if USE_MOCK:
    st.info(
        tr(
            f"وضع تجريبي: كود دعوة الدكتور/المعيد هو `{mock_data.TEACHER_INVITE_CODE}`",
            f"Demo mode: Professor/TA invite code is `{mock_data.TEACHER_INVITE_CODE}`",
        )
    )
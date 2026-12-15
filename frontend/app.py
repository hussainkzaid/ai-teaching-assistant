"""Router. Each role only sees its own pages in the sidebar.   Run:  streamlit run app.py"""
import streamlit as st

from ui import PAGES, current_api

api = current_api()

if api is None:
    pages = [
        st.Page("auth_pages/login.py", title="تسجيل الدخول", icon="🔐", default=True),
        st.Page("auth_pages/signup.py", title="حساب جديد", icon="🆕"),
    ]
else:
    role = api.user["role"]
    pages = [st.Page(path, title=title, icon=icon, default=(i == 0))
             for i, (path, title, icon, roles) in enumerate(PAGES) if role in roles]

st.navigation(pages).run()

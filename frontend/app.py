"""Router. Each role only sees its own pages in the sidebar.   Run:  streamlit run app.py"""
import streamlit as st

from ui import PAGES, current_api, t

api = current_api()

if api is None:
    pages = [
        st.Page("auth_pages/login.py", title=t("login_title"), icon=":material/login:", default=True),
        st.Page("auth_pages/signup.py", title=t("signup_title"), icon=":material/person_add:"),
    ]
else:
    role = api.user["role"]
    pages = [
        st.Page(path, title=t(title_key), icon=icon, default=(i == 0))
        for i, (path, title_key, icon, roles) in enumerate(PAGES)
        if role in roles
    ]

st.navigation(pages).run()
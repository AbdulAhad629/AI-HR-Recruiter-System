import streamlit as st

from auth import security, ui
from config import settings
from database import models


def login_form():
    ui.inject_login_style()
    left, right = st.columns([1.15, 1], gap="large")

    with left:
        ui.render_panel()

    with right:
        # First run: no accounts yet -> create the first admin (no default credentials).
        if models.count_users() == 0:
            _first_run_form()
            return

        ui.heading("Sign in", "Use your recruiter account to continue.")
        tabs = ["Log in"] + (["Create account"] if settings.ALLOW_SIGNUP else [])
        rendered = st.tabs(tabs)

        with rendered[0]:
            _login_tab()
        if settings.ALLOW_SIGNUP:
            with rendered[1]:
                _signup_tab()
        ui.note("Hiring decisions are always yours. Logins and decisions are recorded in the audit log.")


def _first_run_form():
    ui.heading("Set up IntelliHire", "Create the account that will manage this workspace.")
    st.info("No accounts yet. Create the first administrator account.")
    with st.form("first_admin"):
        username = st.text_input("Admin username", placeholder="e.g. ahad")
        password = st.text_input("Password", type="password")
        confirm = st.text_input("Confirm password", type="password")
        ui.hint("At least 8 characters, with letters and numbers.")
        if st.form_submit_button("Create admin account"):
            error = security.register_user(username, password, confirm, role="HR Admin")
            if error:
                st.error(error)
            else:
                st.success("Admin account created. Log in to continue.")
                st.rerun()


def _login_tab():
    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in")

    if not submitted:
        return
    if not username or not password:
        st.error("Please enter username and password.")
        return

    user, error = security.authenticate(username, password)
    if error:
        st.error(error)
        return

    st.session_state.logged_in = True
    st.session_state.username = user["username"]
    st.session_state.role = user["role"]
    st.rerun()


def _signup_tab():
    with st.form("signup_form"):
        username = st.text_input("Username", key="signup_user", help="3-32 characters: letters, numbers, . _ -")
        password = st.text_input("Password", type="password", key="signup_pw")
        confirm = st.text_input("Confirm password", type="password", key="signup_pw2")
        ui.hint("At least 8 characters, with letters and numbers.")
        submitted = st.form_submit_button("Create account")

    if submitted:
        error = security.register_user(username, password, confirm)
        if error:
            st.error(error)
        else:
            st.success("Account created. Switch to Log in to continue.")


def logout_button():
    if st.session_state.get("username"):
        st.sidebar.write(f"Logged in as: {st.session_state.username} ({st.session_state.role})")

    if st.sidebar.button("Logout"):
        models.log_event(st.session_state.username, "logout", "user")
        st.session_state.logged_in = False
        st.session_state.username = ""
        st.session_state.role = ""
        st.rerun()

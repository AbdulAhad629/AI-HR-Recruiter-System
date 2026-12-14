from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from config import settings
from database import models

CV = ("Python developer, Jan 2020 - Present. Built REST APIs with Docker and PostgreSQL. "
      "BS Computer Science. " * 3).encode()


def test_api_requires_key_and_scores(monkeypatch):
    monkeypatch.setattr(settings, "API_KEY", "k3y")
    from backend.main import app
    c = TestClient(app)
    data = {"job_title": "Backend", "required_skills": "Python, Docker", "job_description": "APIs"}
    files = {"resume": ("cv.txt", CV, "text/plain")}

    assert c.post("/analyze", data=data, files=files).status_code == 401
    assert c.post("/analyze", data=data, files=files, headers={"X-API-Key": "bad"}).status_code == 401
    r = c.post("/analyze", data=data, files=files, headers={"X-API-Key": "k3y"})
    assert r.status_code == 200
    body = r.json()
    assert body["human_review_required"] is True and body["score"] > 40 and body["matched_required"] == ["Python", "Docker"]
    bad = c.post("/analyze", data=data, files={"resume": ("cv.exe", b"x", "x")}, headers={"X-API-Key": "k3y"})
    assert bad.status_code == 400


def test_api_without_configured_key_is_closed(monkeypatch):
    monkeypatch.setattr(settings, "API_KEY", "")
    from backend.main import app
    assert TestClient(app).post("/analyze", data={"job_title": "x", "required_skills": "y"},
                                files={"resume": ("a.txt", CV, "text/plain")}).status_code == 503


def test_cors_is_not_wildcard():
    from backend.main import app
    cors = [m for m in app.user_middleware if m.cls.__name__ == "CORSMiddleware"][0]
    assert "*" not in cors.kwargs["allow_origins"] and cors.kwargs["allow_credentials"] is False


APP = str(Path(__file__).resolve().parent.parent / "app.py")


def test_first_run_shows_admin_setup_not_default_credentials():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert any("first administrator" in i.value for i in at.info)
    assert not any("admin123" in str(el.value) for el in list(at.info) + list(at.markdown))


def _logged_in_app():
    at = AppTest.from_file(APP, default_timeout=30)
    at.session_state["logged_in"] = True
    at.session_state["username"] = "alice"
    at.session_state["role"] = "HR Admin"
    return at.run()


@pytest.fixture
def full_data(seeded):
    job_id, cand_id = seeded
    models.set_application_status(cand_id, job_id, "alice", "Hold", "wait")
    from services.screening_service import screen_application
    screen_application(models.get_candidate_by_id(cand_id, "alice"), models.get_job_by_id(job_id, "alice"),
                       "alice", use_llm=False)
    models.add_interview_questions(cand_id, job_id, "Technical:\n1. q", "alice")
    return job_id, cand_id


def test_every_page_renders_with_data(full_data):
    at = _logged_in_app()
    assert not at.exception
    pages = list(at.sidebar.radio[0].options)
    assert len(pages) == 10
    for page in pages:
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception, f"{page}: {at.exception}"


def test_every_page_renders_empty():
    at = _logged_in_app()
    for page in at.sidebar.radio[0].options:
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception, f"{page}: {at.exception}"


def test_first_run_create_admin_then_login_flow():
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.text_input[0].set_value("boss")
    at.text_input[1].set_value("Passw0rdOK")
    at.text_input[2].set_value("Passw0rdOK")
    at.button[0].click().run()
    assert not at.exception and models.get_user("boss")["role"] == "HR Admin"

    at = AppTest.from_file(APP, default_timeout=30).run()      # now a normal login screen
    at.text_input[0].set_value("boss")
    at.text_input[1].set_value("wrong-pass")
    at.button[0].click().run()
    assert any("Invalid" in e.value for e in at.error)

    at.text_input[1].set_value("Passw0rdOK")
    at.button[0].click().run()
    assert at.session_state["logged_in"] is True and at.session_state["role"] == "HR Admin"

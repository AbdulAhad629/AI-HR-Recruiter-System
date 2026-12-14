import json

import pytest

from database import models
from genai.llm_client import LLMUnavailable
from services import screening_service
from utils import storage
from utils.resume_parser import ResumeParseError, extract_resume_text


def test_txt_ok_and_short_text_rejected(tmp_path):
    good = tmp_path / "a.txt"
    good.write_text("Python developer with experience in building APIs. " * 5)
    assert "Python" in extract_resume_text(good)

    short = tmp_path / "b.txt"
    short.write_text("hi")
    with pytest.raises(ResumeParseError):
        extract_resume_text(short)

    with pytest.raises(ResumeParseError):
        extract_resume_text(tmp_path / "c.exe")


def test_corrupt_pdf_raises_not_stored_as_text(tmp_path):
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"not a pdf")
    with pytest.raises(ResumeParseError):
        extract_resume_text(bad)


class Upload:
    def __init__(self, name, data):
        self.name, self._data = name, data

    def getbuffer(self):
        return memoryview(self._data)


def test_uploads_get_unique_names_and_limits():
    p1 = storage.save_uploaded_file(Upload("resume.pdf", b"a"))
    p2 = storage.save_uploaded_file(Upload("resume.pdf", b"b"))
    assert p1 != p2 and open(p1, "rb").read() == b"a"          # no overwrite
    with pytest.raises(ResumeParseError):
        storage.save_uploaded_file(Upload("evil.exe", b"x"))
    with pytest.raises(ResumeParseError):
        storage.save_uploaded_file(Upload("../../etc/passwd.txt", b"x" * (6 * 1024 * 1024)))


def test_validators():
    assert storage.is_valid_email("a@b.co") and not storage.is_valid_email("a@b")
    assert storage.is_valid_phone("") and storage.is_valid_phone("+92 300-1234567")
    assert not storage.is_valid_phone("abc")


def test_screening_end_to_end_offline(seeded):
    job_id, cand_id = seeded
    cand, job = models.get_candidate_by_id(cand_id, "alice"), models.get_job_by_id(job_id, "alice")
    out = screening_service.screen_application(cand, job, "alice", use_llm=False)

    assert out["result"].total > 60 and out["result"].decision == "Shortlist"
    assert out["redactions"].get("name", 0) >= 1                  # resume was anonymised
    row = models.get_existing_screening_result(cand_id, job_id, "alice")
    stored = json.loads(row["breakdown_json"])
    assert row["anonymized"] == 1 and stored["decision"] == "Shortlist"
    assert models.get_application(cand_id, job_id, "alice")["status"] == "Screened"   # AI never decides
    assert any(e["action"] == "screening_run" for e in models.get_audit_log("alice"))

    screening_service.screen_application(cand, job, "alice", use_llm=False)           # re-run
    assert len(models.get_screening_results("alice")) == 1


def test_llm_failure_is_flagged_not_stored_as_analysis(seeded, monkeypatch):
    job_id, cand_id = seeded
    cand, job = models.get_candidate_by_id(cand_id, "alice"), models.get_job_by_id(job_id, "alice")

    class Down:
        def generate_json(self, *a, **k):
            raise LLMUnavailable("down")

        def generate(self, *a, **k):
            raise LLMUnavailable("Ollama connection error")

    from genai import extraction
    monkeypatch.setattr(extraction, "get_client", lambda: Down())
    monkeypatch.setattr(screening_service, "get_client", lambda: Down())
    out = screening_service.screen_application(cand, job, "alice", use_llm=True)
    assert "llm_extraction_failed" in out["flags"] and "llm_narrative_unavailable" in out["flags"]
    assert "connection error" not in out["analysis"].lower()
    assert out["result"].total > 0


def test_bulk_screening_continues_after_failure(seeded):
    job_id, cand_id = seeded
    bad = {"id": 999, "name": "Broken", "resume_text": None}            # not a real row: will raise
    good = models.get_candidate_by_id(cand_id, "alice")
    seen = []
    outcomes = screening_service.screen_many([bad, good], models.get_job_by_id(job_id, "alice"), "alice",
                                             use_llm=False, progress=lambda i, n, name: seen.append(i))
    assert [o[2] is None for o in outcomes] == [False, True] and seen == [1, 2]

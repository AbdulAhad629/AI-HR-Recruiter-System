from services.anonymizer import anonymize


def test_removes_pii_and_keeps_skills():
    text = ("Name: Ahmed Khan\nAge: 25\nGender: Male\nEmail ahmed.khan@mail.com, +92 300 1234567\n"
            "github.com/ahmedk\nMr. Ahmed Khan is a developer. He built APIs in Python.")
    out, counts = anonymize(text, "Ahmed Khan")
    for leaked in ("Ahmed", "Khan", "ahmed.khan@mail.com", "1234567", "Age: 25", "Male", "github.com"):
        assert leaked not in out, leaked
    assert "Python" in out and "APIs" in out
    assert counts["email"] == 1 and counts["name"] >= 2


def test_empty_and_none_safe():
    assert anonymize("", "")[0] == ""
    assert anonymize(None, None)[0] == ""


def test_does_not_mangle_normal_words():
    out, _ = anonymize("Manager of management systems, a sonar engineer", "")
    assert out == "Manager of management systems, a sonar engineer"

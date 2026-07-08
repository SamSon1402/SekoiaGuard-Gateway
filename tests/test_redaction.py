from app.redaction import Redactor


def test_redacts_email_ip_and_key():
    r = Redactor().redact(
        "mail me at marc.dubois@sekoia.io from 10.4.22.87 using sk-proj-8fQ2Lm4Zx9Kd10PqRs7Tv"
    )
    assert "[EMAIL]" in r.text and "[IPV4]" in r.text and "[API_KEY]" in r.text
    assert r.count == 3
    assert "marc.dubois@sekoia.io" not in r.text


def test_luhn_filters_false_positive_card():
    # A valid Visa test number is redacted...
    assert "[CREDIT_CARD]" in Redactor().redact("card 4111 1111 1111 1111").text
    # ...but a random 16-digit order id is not.
    assert "[CREDIT_CARD]" not in Redactor().redact("order 1234 5678 9012 3456").text


def test_name_denylist():
    r = Redactor(denylist_names=["Marc Dubois"]).redact("escalate to Marc Dubois please")
    assert "[PERSON]" in r.text and r.counts_by_type()["PERSON"] == 1


def test_no_double_counting_on_overlap():
    # An email that also contains an IP-like fragment must count once.
    r = Redactor().redact("contact ops@10.0.0.1 now")
    assert r.count == 1

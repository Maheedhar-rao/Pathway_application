"""An Asset Report does not stand in for bank statement PDFs in the reminder."""
import pytest

import app as pathway


@pytest.fixture
def remind(fake_sb, monkeypatch):
    sent = []
    monkeypatch.setattr(pathway, "_send_via_supabase_fn",
                        lambda to, subject, html, plain, *a, **k: sent.append(plain) or True)

    def run(*on_file):
        fake_sb.tables["applications"] = [
            {"id": 7, "business_legal_name": "Acme", "payload": {"owner_0_email": "jo@x.com"}}]
        fake_sb.tables["application_files"] = [{"doc_type": d} for d in on_file]
        view = pathway.api_remind_docs
        while hasattr(view, "__wrapped__"):
            view = view.__wrapped__
        with pathway.app.test_request_context(json={}):
            res = view(7)
        return res.get_json(), sent
    return run


def test_statements_are_still_asked_for_after_an_asset_report(remind):
    body, sent = remind("asset_report", "voided_check", "id_doc")
    assert body["missing"] == ["bank_statement"]
    assert "Thank you for connecting your bank" in sent[0]


def test_nothing_is_asked_once_the_statements_are_on_file(remind):
    body, sent = remind("asset_report", "bank_statement", "voided_check", "id_doc")
    assert body["missing"] == [] and sent == []


def test_a_merchant_who_never_connected_gets_the_usual_wording(remind):
    body, sent = remind("voided_check", "id_doc")
    assert body["missing"] == ["bank_statement"]
    assert "Thank you for connecting" not in sent[0]

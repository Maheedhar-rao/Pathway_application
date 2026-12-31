"""Paradise asks which bank connections still work: signed requests only, and
the answer carries Plaid's verdict, never a token."""
import pytest
from itsdangerous import URLSafeTimedSerializer

import app as pathway

URL = "/api/plaid/connection-status"


def signed(ids, secret="shared", salt="plaid-status-v1"):
    return {"token": URLSafeTimedSerializer(secret, salt=salt).dumps({"connections": ids})}


@pytest.fixture
def ready(monkeypatch, fake_sb):
    monkeypatch.setenv("PLAID_NEXT_SECRET", "shared")
    monkeypatch.setattr(pathway, "PLAID_ENABLED", True)
    fake_sb.tables["application_plaid_items"] = [
        {"id": i, "access_token_encrypted": pathway.encrypt_idiq_password(f"tok-{i}")} for i in (1, 2, 3)
    ] + [{"id": 4, "access_token_encrypted": "not ours"}]

    def plaid(path, body, **_):
        assert path == "/item/get"
        if body["access_token"] == "tok-3":
            raise pathway.PlaidError("ITEM_NOT_FOUND")
        return {"item": {"error": {"error_code": "ITEM_LOGIN_REQUIRED"} if body["access_token"] == "tok-2" else None}}
    monkeypatch.setattr(pathway, "plaid_post", plaid)
    return pathway.app.test_client()


def test_it_reports_what_plaid_says(ready):
    r = ready.post(URL, json=signed([1, 2, 3, 4]))
    assert r.status_code == 200 and r.get_json() == {"connections": {
        "1": {"checked": True, "error_code": None},
        "2": {"checked": True, "error_code": "ITEM_LOGIN_REQUIRED"},
        "3": {"checked": False, "error_code": "ITEM_NOT_FOUND"},
        "4": {"checked": False, "error_code": "UNREADABLE_TOKEN"}}}
    assert "tok-" not in r.get_data(as_text=True)


@pytest.mark.parametrize("body", [
    {}, {"token": None}, {"token": "x"}, signed([1], secret="other"), signed([1], salt="plaid-next-v1"), signed("no")])
def test_unsigned_or_wrongly_signed_is_refused(ready, body):
    assert ready.post(URL, json=body).status_code == 403


def test_an_old_request_is_refused(ready, monkeypatch):
    monkeypatch.setattr(pathway, "PLAID_STATUS_MAX_AGE_SECONDS", -1)
    assert ready.post(URL, json=signed([1])).status_code == 403


def test_without_the_shared_secret_it_is_off(ready, monkeypatch):
    monkeypatch.delenv("PLAID_NEXT_SECRET")
    assert ready.post(URL, json=signed([1])).status_code == 503

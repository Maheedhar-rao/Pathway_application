"""The Asset Report carries the merchant's details, and never the SSN."""
import pytest

import app as pathway


def collect(monkeypatch):
    """Run the bank pull with Plaid faked; returns the asset report request."""
    calls = []

    def plaid(path, body, **_):
        calls.append((path, body))
        return {"/statements/list": {"accounts": [{"statements": []}]},
                "/asset_report/create": {"asset_report_token": "t"}}.get(path, b"%PDF-1.4")

    monkeypatch.setattr(pathway, "plaid_post", plaid)
    monkeypatch.setattr(pathway, "_queue_docs_email", lambda *a, **k: None)
    pathway._plaid_collect(7, 1, "access")
    return next(b for p, b in calls if p == "/asset_report/create")


def test_the_report_names_the_merchant(fake_sb, monkeypatch, valid_form):
    fake_sb.tables["applications"] = [{"payload": valid_form}]
    body = collect(monkeypatch)
    assert body["options"] == {
        "client_report_id": "application-7",
        "user": {"client_user_id": "application-7", "first_name": "Joe", "last_name": "Smith",
                 "email": "joe@shop.com", "phone_number": "+15125550100"}}
    assert "6789" not in str(body)


@pytest.mark.parametrize("mobile", ["", None, "555-0100", "+44 20 7946 0958"])
def test_a_phone_that_is_not_a_us_number_is_left_out(fake_sb, mobile):
    fake_sb.tables["applications"] = [{"payload": {"owner_0_first": "Joe", "owner_0_mobile": mobile}}]
    assert pathway._plaid_report_user(7) == {"client_user_id": "application-7", "first_name": "Joe"}


def test_the_report_is_still_requested_without_details(fake_sb, monkeypatch):
    fake_sb.broken_tables.add("applications")
    assert collect(monkeypatch)["options"]["user"] == {"client_user_id": "application-7"}

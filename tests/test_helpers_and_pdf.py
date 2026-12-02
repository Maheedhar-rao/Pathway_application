"""Rep-link repair, display helpers, and the application PDF."""
from datetime import datetime, timedelta

import pytest

import app as pathway


@pytest.mark.parametrize("raw,code,note", [
    ("tom", "tom", None),
    ("TOM", "tom", "rep_param_repaired"),
    ("tom`", "tom", "rep_param_repaired"),
    ("juliette/favicon.ico", "juliette", "asset_fetch"),
    ("<script>", "script", "rep_param_repaired"),
    ("a b c", "", "rep_param_invalid"),
])
def test_mangled_rep_links_are_repaired_at_the_edges_only(raw, code, note):
    with pathway.app.test_request_context("/", query_string={"rep": raw}):
        got, notes = pathway.read_rep_param()
    assert got == code
    if note:
        assert note in notes
    else:
        assert notes == {}


def test_a_favicon_fetch_is_flagged_as_an_asset_fetch():
    with pathway.app.test_request_context("/", query_string={"rep": "tom/favicon.ico"}):
        _code, notes = pathway.read_rep_param()
    assert notes["asset_fetch"] is True


def test_like_exact_escapes_wildcards():
    assert pathway._like_exact("a_b%c\\d") == "a\\_b\\%c\\\\d"


@pytest.mark.parametrize("ua,expected", [
    ("Mozilla/5.0 (Windows NT 10.0) Chrome/120 Safari/537", "Chrome on Windows"),
    ("Mozilla/5.0 (iPhone; CPU iPhone OS 17) Safari/604", "Safari on iPhone"),
    ("Mozilla/5.0 (Macintosh; Mac OS X 14) Edg/120 Chrome/120", "Edge on macOS"),
    ("", ""),
])
def test_user_agents_are_described_briefly(ua, expected):
    assert pathway._describe_user_agent(ua) == expected


def test_masking_never_prints_the_real_contact_details():
    assert pathway._mask_email("joe@shop.com", "Joe's Shop, LLC") == "xxxx45@joesshopllc.com"
    assert pathway._mask_mobile("5125550100") != "5125550100"
    assert pathway._mask_email("", "x") == "" and pathway._mask_mobile("") == ""


class TestTimeInBusiness:
    def ago(self, days):
        return (datetime.now(pathway.EASTERN).date() - timedelta(days=days)).isoformat()

    def test_years_and_months(self):
        assert pathway._format_time_in_business(self.ago(365 * 3 + 70)).startswith("3 yrs 2 mo")

    def test_under_a_month(self):
        assert pathway._format_time_in_business(self.ago(3)) == "0 mos"

    @pytest.mark.parametrize("raw", ["not a date", "2999-01-01"])
    def test_unparseable_or_future_dates_are_shown_as_entered(self, raw):
        assert pathway._format_time_in_business(raw) == raw

    def test_blank(self):
        assert pathway._format_time_in_business("") == ""


def test_the_application_pdf_is_generated(fake_sb, valid_form, monkeypatch):
    monkeypatch.setattr(pathway, "fetch_application_events", lambda sid, limit=500: [])
    pathway.validate_fields(valid_form)
    pdf = pathway.generate_application_pdf(valid_form, 123, rep_name="Tom Rep").getvalue()
    assert pdf.startswith(b"%PDF") and len(pdf) > 2000

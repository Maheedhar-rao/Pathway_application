"""Shared test setup. The app reads its configuration at import time, so the
environment is fixed here, before any test module imports app.py. Nothing in
the suite talks to Supabase, Plaid, SMTP or Resend: `fake_sb` stands in for
the Supabase client and records every write.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
os.environ.setdefault("SUPABASE_SERVICE_ROLE", "x" * 40)
os.environ["APP_SECRET"] = "test-secret"
for _var in ("PLAID_CLIENT_ID", "PLAID_SECRET", "PLAID_NEXT_SECRET",
             "RESEND_API_KEY", "SMTP_USER", "SMTP_PASS", "SAM_GOV_API_KEY"):
    os.environ.pop(_var, None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

import app as pathway  # noqa: E402


class FakeResult:
    def __init__(self, data):
        self.data = data


class FakeQuery:
    """Accepts any chain of PostgREST builder calls and returns the rows the
    test put in `FakeSupabase.tables`. Writes are recorded, not applied."""

    def __init__(self, sb, name):
        self.sb, self.name = sb, name

    def __getattr__(self, _method):
        return lambda *a, **k: self

    def insert(self, row, *a, **k):
        self.sb.writes.append(("insert", self.name, row))
        return self

    def update(self, row, *a, **k):
        self.sb.writes.append(("update", self.name, row))
        return self

    def execute(self):
        if self.name in self.sb.broken_tables:
            raise RuntimeError(f"{self.name} unavailable")
        return FakeResult(list(self.sb.tables.get(self.name, [])))


class FakeBucket:
    def __init__(self, sb):
        self.sb = sb

    def upload(self, path, file, file_options=None):
        if self.sb.storage_fails:
            raise RuntimeError("storage down")
        self.sb.uploads.append((path, file, (file_options or {}).get("content-type")))

    def download(self, path):
        return b"%PDF-1.4 stored"

    def create_signed_url(self, path, expires_in):
        return {"signedURL": f"https://example.supabase.co/signed/{path}"}


class FakeStorage:
    def __init__(self, sb):
        self.sb = sb

    def from_(self, _bucket):
        return FakeBucket(self.sb)


class FakeSupabase:
    def __init__(self):
        self.tables = {}
        self.broken_tables = set()
        self.writes = []
        self.uploads = []
        self.storage_fails = False
        self.storage = FakeStorage(self)

    def table(self, name):
        return FakeQuery(self, name)


@pytest.fixture
def fake_sb(monkeypatch):
    sb = FakeSupabase()
    sb.tables["client_brands"] = [
        {"slug": "pathway-catalyst", "name": "Pathway Catalyst", "active": True, "is_default": True},
        {"slug": "acme", "name": "Acme Funding", "active": False, "domain": "apply.acme.test"},
        {"slug": "referrer", "name": "Referrer Co", "active": True, "partner_contact": "Dana"},
    ]
    sb.tables["sales_reps"] = [
        {"code": "tom", "name": "Tom Rep", "email": "tom@example.com", "active": True},
        {"code": "gone", "name": "Old Rep", "email": "old@example.com", "active": False},
    ]
    monkeypatch.setattr(pathway, "sb", sb)
    monkeypatch.setattr(pathway, "log_event", lambda *a, **k: None)
    monkeypatch.setattr(pathway.time, "sleep", lambda *_: None)  # upload retries
    pathway._invalidate_brand_cache()
    pathway._invalidate_rep_cache()
    yield sb
    pathway._invalidate_brand_cache()
    pathway._invalidate_rep_cache()


@pytest.fixture
def client(fake_sb):
    """A test client with CSRF on, as in production."""
    pathway.app.config.update(TESTING=True, WTF_CSRF_ENABLED=True)
    with pathway.app.test_client() as c:
        yield c


@pytest.fixture
def valid_form():
    """A complete single-owner application that passes validate_fields."""
    return {
        "business_legal_name": "Joe's Shop LLC", "industry": "Retail",
        "legal_entity": "LLC", "business_start_date": "2020-01-15", "ein": "12-3456789",
        "company_address1": "1 Main St", "company_city": "Austin",
        "company_state": "TX", "company_zip": "78701",
        "owner_0_first": "Joe", "owner_0_last": "Smith", "owner_0_pct": "100",
        "owner_0_dob": "1980-05-05", "owner_0_ssn": "123-45-6789",
        "owner_0_email": "joe@shop.com", "owner_0_mobile": "(512) 555-0100",
        "own_real_estate": "No", "own_home_location": "No", "own_business_location": "No",
        "esign_consent": "Yes", "esign_act_consent": "Yes",
        "signature_date": "2026-12-01", "signature_print_name": "Joe Smith",
        "signature_font": "Allura",
    }

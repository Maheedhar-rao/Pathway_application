"""Signed links and secrets: resume links, after-Plaid links, rep-code and
partner signatures, and the encrypted IDIQ password."""
from itsdangerous import URLSafeTimedSerializer

import app as pathway


class TestResumeTokens:
    def test_round_trip(self):
        assert pathway.verify_resume_token(pathway.sign_resume_token(42)) == (42, "ok")

    def test_blank_and_garbage_are_invalid(self):
        assert pathway.verify_resume_token("") == (None, "invalid")
        assert pathway.verify_resume_token("not-a-token") == (None, "invalid")

    def test_a_token_signed_with_another_secret_is_invalid(self):
        forged = URLSafeTimedSerializer("other", salt="resume-link-v1").dumps({"sid": 42})
        assert pathway.verify_resume_token(forged) == (None, "invalid")

    def test_an_old_token_is_expired(self, monkeypatch):
        token = pathway.sign_resume_token(42)
        monkeypatch.setattr(pathway, "RESUME_TOKEN_MAX_AGE_SECONDS", -1)
        assert pathway.verify_resume_token(token) == (None, "expired")


class TestPlaidNextTokens:
    def test_every_token_is_refused_while_the_secret_is_unset(self, monkeypatch):
        monkeypatch.delenv("PLAID_NEXT_SECRET", raising=False)
        token = URLSafeTimedSerializer("", salt="plaid-next-v1").dumps({"sid": 7})
        assert pathway.verify_plaid_next_token(token) == (None, "invalid")

    def test_round_trip_with_the_shared_secret(self, monkeypatch):
        monkeypatch.setenv("PLAID_NEXT_SECRET", "shared")
        token = URLSafeTimedSerializer("shared", salt="plaid-next-v1").dumps({"sid": 7})
        assert pathway.verify_plaid_next_token(token) == (7, "ok")

    def test_a_resume_token_is_not_an_after_plaid_token(self, monkeypatch):
        monkeypatch.setenv("PLAID_NEXT_SECRET", "test-secret")
        assert pathway.verify_plaid_next_token(pathway.sign_resume_token(7)) == (None, "invalid")


class TestRepSignatures:
    def test_signature_verifies_and_ignores_case(self):
        assert pathway.verify_rep_code("tom", pathway.sign_rep_code("TOM "))

    def test_a_tampered_code_fails(self):
        assert not pathway.verify_rep_code("jerry", pathway.sign_rep_code("tom"))

    def test_no_rep_is_a_valid_direct_submission(self):
        assert pathway.verify_rep_code("", "")
        assert not pathway.verify_rep_code("tom", "")

    def test_a_partner_signature_never_passes_as_a_rep_signature(self):
        assert not pathway.verify_rep_code("referrer", pathway.sign_partner("referrer"))


class TestPartnerReferral:
    def test_a_signed_partner_link_names_the_partner(self, fake_sb):
        info = pathway.partner_referral({"partner": "referrer",
                                         "partner_sig": pathway.sign_partner("referrer")})
        assert info == {"name": "Referrer Co (partner: Dana)", "email": None}

    def test_an_unsigned_partner_link_is_ignored(self, fake_sb):
        assert pathway.partner_referral({"partner": "referrer", "partner_sig": "nope"}) is None

    def test_a_brand_with_no_partner_contact_is_not_a_partner(self, fake_sb):
        sig = pathway.sign_partner("pathway-catalyst")
        assert pathway.partner_referral({"partner": "pathway-catalyst", "partner_sig": sig}) is None


class TestIdiqPassword:
    def test_round_trip(self):
        token = pathway.encrypt_idiq_password("hunter2")
        assert token != "hunter2"
        assert pathway.decrypt_idiq_password(token) == "hunter2"

    def test_blank_stays_blank(self):
        assert pathway.encrypt_idiq_password("") == ""
        assert pathway.decrypt_idiq_password("") is None

    def test_a_tampered_token_decrypts_to_none(self):
        token = pathway.encrypt_idiq_password("hunter2")
        assert pathway.decrypt_idiq_password(token[:-4] + "AAAA") is None

"""Application form validation: what a merchant must fill in, and the formats
the team relies on downstream (EIN, SSN, phone, ZIP, FICO)."""
import pytest

import app as pathway


def test_a_complete_application_has_no_errors(valid_form):
    assert pathway.validate_fields(valid_form) == {}


@pytest.mark.parametrize("field", [
    "business_legal_name", "ein", "company_zip", "owner_0_ssn", "owner_0_email",
    "esign_consent", "signature_print_name",
])
def test_required_fields_are_required(valid_form, field):
    valid_form[field] = ""
    assert pathway.validate_fields(valid_form)[field] == "Required"


def test_idiq_credentials_are_not_required(valid_form):
    valid_form.pop("idiq_email", None)
    valid_form.pop("idiq_password", None)
    assert pathway.validate_fields(valid_form) == {}


@pytest.mark.parametrize("field,value", [
    ("ein", "123456789"), ("ein", "00-1234567"),
    ("owner_0_ssn", "123456789"), ("owner_0_ssn", "000-12-3456"),
    ("owner_0_ssn", "666-12-3456"), ("owner_0_ssn", "923-12-3456"),
    ("owner_0_mobile", "555-0100"),
    ("company_zip", "7870"), ("company_zip", "78701-12"),
])
def test_malformed_values_are_rejected(valid_form, field, value):
    valid_form[field] = value
    assert field in pathway.validate_fields(valid_form)


@pytest.mark.parametrize("phone", ["5125550100", "512-555-0100", "+1 (512) 555-0100", "512.555.0100"])
def test_common_phone_formats_are_accepted(valid_form, phone):
    valid_form["owner_0_mobile"] = phone
    assert pathway.validate_fields(valid_form) == {}


@pytest.mark.parametrize("fico,ok", [
    (None, True), ("", True), ("  ", True), ("300", True), ("850", True),
    ("299", False), ("851", False), ("72", False), ("7a0", False),
])
def test_fico_is_blank_or_300_to_850(fico, ok):
    assert pathway._is_valid_fico(fico) is ok


def test_consent_must_be_yes(valid_form):
    valid_form["esign_consent"] = "No"
    assert pathway.validate_fields(valid_form)["esign_consent"] == "Consent is required"


def test_an_unknown_signature_style_falls_back_to_the_default(valid_form):
    valid_form["signature_font"] = "Comic Sans"
    pathway.validate_fields(valid_form)
    assert valid_form["signature_font"] == pathway.SIGNATURE_FONT_NAMES[0]


def test_an_offered_signature_style_is_kept(valid_form):
    pathway.validate_fields(valid_form)
    assert valid_form["signature_font"] == "Allura"


class TestSecondOwner:
    def test_second_owner_fields_are_ignored_when_no(self, valid_form):
        valid_form["has_owner_1"] = "No"
        valid_form["owner_1_ssn"] = "garbage"
        assert pathway.validate_fields(valid_form) == {}

    def test_second_owner_fields_are_required_when_yes(self, valid_form):
        valid_form["has_owner_1"] = "Yes"
        errors = pathway.validate_fields(valid_form)
        for k in ("owner_1_first", "owner_1_ssn", "owner_1_addr1", "owner_1_signature_print_name"):
            assert errors[k] == "Required"

    def test_second_owner_formats_are_checked_when_yes(self, valid_form):
        valid_form.update({
            "has_owner_1": "Yes", "owner_1_first": "Ann", "owner_1_last": "Lee",
            "owner_1_pct": "50", "owner_1_dob": "1985-01-01", "owner_1_ssn": "bad",
            "owner_1_email": "ann@shop.com", "owner_1_mobile": "12",
            "owner_1_addr1": "2 Oak", "owner_1_city": "Austin", "owner_1_state": "TX",
            "owner_1_zip": "x", "owner_1_fico": "900",
            "owner_1_signature_date": "2026-12-01", "owner_1_signature_print_name": "Ann Lee",
        })
        errors = pathway.validate_fields(valid_form)
        assert set(errors) == {"owner_1_ssn", "owner_1_mobile", "owner_1_zip", "owner_1_fico"}

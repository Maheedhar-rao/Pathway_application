"""Public pages, branded entry points, and the admin wall."""
import pytest
from werkzeug.security import generate_password_hash

import app as pathway


class TestPublicPages:
    def test_the_form_renders(self, client):
        r = client.get("/")
        assert r.status_code == 200
        assert b'name="csrf_token"' in r.data

    def test_a_brand_slug_renders_the_form(self, client):
        assert client.get("/pathway-catalyst").status_code == 200

    def test_an_inactive_brand_still_renders(self, client):
        assert client.get("/acme").status_code == 200

    def test_an_unknown_slug_is_404(self, client):
        assert client.get("/no-such-brand").status_code == 404

    def test_favicon_is_served_not_treated_as_a_brand(self, client):
        r = client.get("/favicon.ico")
        assert r.status_code == 200 and r.mimetype == "image/png"

    def test_the_form_still_renders_when_the_brand_table_is_missing(self, client, fake_sb):
        fake_sb.broken_tables.add("client_brands")
        pathway._invalidate_brand_cache()
        assert client.get("/").status_code == 200
        assert pathway.get_default_brand()["slug"] == "pathway-catalyst"


class TestCsrf:
    @pytest.mark.parametrize("path", ["/submit", "/submit-application", "/upload-documents/1"])
    def test_posts_without_a_csrf_token_are_refused(self, client, path):
        assert client.post(path, data={"business_legal_name": "x"}).status_code == 400


class TestAdminWall:
    @pytest.mark.parametrize("path", ["/admin", "/admin/reps", "/admin/activity"])
    def test_admin_pages_redirect_to_login(self, client, path):
        r = client.get(path)
        assert r.status_code == 302 and "/login" in r.headers["Location"]

    @pytest.mark.parametrize("path", ["/api/submissions", "/api/submissions/1",
                                      "/api/reps", "/api/brands", "/api/activity/summary"])
    def test_admin_apis_are_401_not_a_redirect(self, client, path):
        assert client.get(path).status_code == 401


class TestLogin:
    @pytest.fixture
    def admin(self, monkeypatch):
        monkeypatch.setattr(pathway, "ADMIN_EMAIL", "admin@example.com")
        monkeypatch.setattr(pathway, "ADMIN_PASSWORD_HASH", generate_password_hash("s3cret", method="pbkdf2:sha256"))
        pathway.app.config["WTF_CSRF_ENABLED"] = False

    def test_login_page_renders(self, client):
        assert client.get("/login").status_code == 200

    def test_wrong_password_is_401(self, client, admin):
        r = client.post("/login", data={"email": "admin@example.com", "password": "nope"})
        assert r.status_code == 401
        assert client.get("/admin").status_code == 302

    def test_no_admin_configured_means_no_one_gets_in(self, client, monkeypatch):
        monkeypatch.setattr(pathway, "ADMIN_EMAIL", "")
        pathway.app.config["WTF_CSRF_ENABLED"] = False
        assert client.post("/login", data={"email": "", "password": ""}).status_code == 401

    def test_right_password_signs_in_and_logout_signs_out(self, client, admin):
        r = client.post("/login", data={"email": "Admin@Example.com ", "password": "s3cret"})
        assert r.status_code == 302
        assert client.get("/admin").status_code == 200
        client.post("/logout")
        assert client.get("/admin").status_code == 302


class TestBrands:
    def test_brand_lookup_by_host_ignores_port_and_case(self, fake_sb):
        assert pathway.get_brand_by_host("APPLY.acme.test:443")["slug"] == "acme"

    def test_the_default_brand_comes_first(self, fake_sb):
        assert pathway.get_default_brand()["slug"] == "pathway-catalyst"

    def test_inactive_brands_are_hidden_unless_asked_for(self, fake_sb):
        assert pathway.get_brand_by_slug("acme") is None
        assert pathway.get_brand_by_slug("ACME", include_inactive=True)["name"] == "Acme Funding"

    def test_inactive_reps_are_hidden_unless_asked_for(self, fake_sb):
        assert pathway.get_rep_info("Tom") == {"name": "Tom Rep", "email": "tom@example.com"}
        assert pathway.get_rep_info("gone") is None
        assert pathway.get_rep_info("gone", include_inactive=True)["name"] == "Old Rep"

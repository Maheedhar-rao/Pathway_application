"""Document uploads: statement photos become PDFs, storage failures are
reported per file rather than swallowed, and the upload endpoint answers in
JSON even when the request is too large."""
import io

import pytest
from PIL import Image
from werkzeug.datastructures import FileStorage, MultiDict

import app as pathway


def png_bytes(size=(40, 30)):
    buf = io.BytesIO()
    Image.new("RGB", size, "white").save(buf, "PNG")
    return buf.getvalue()


@pytest.mark.parametrize("name,ctype,expected", [
    ("IMG_0042.HEIC", "", True), ("scan.jpeg", None, True), ("page.PNG", "", True),
    ("upload", "image/jpeg", True), ("may.pdf", "application/pdf", False),
    ("notes.txt", "text/plain", False),
])
def test_statement_photos_are_recognised_by_type_or_extension(name, ctype, expected):
    assert pathway._is_statement_photo(name, ctype) is expected


@pytest.mark.parametrize("name,pdf", [
    ("IMG_0042.HEIC", "IMG_0042.pdf"), ("a.b.jpg", "a.b.pdf"),
    ("noext", "noext.pdf"), (".png", "statement.pdf"),
])
def test_converted_photos_get_a_pdf_name(name, pdf):
    assert pathway._pdf_name(name) == pdf


def test_a_photo_becomes_a_one_page_pdf():
    assert pathway._photo_to_pdf(png_bytes()).startswith(b"%PDF")


def test_a_huge_photo_is_scaled_down():
    pdf = pathway._photo_to_pdf(png_bytes((5000, 100)))
    assert pdf.startswith(b"%PDF") and len(pdf) < 2_000_000


def test_photo_statements_are_stored_as_pdfs(fake_sb):
    files = MultiDict([("bank_files", FileStorage(io.BytesIO(png_bytes()), "IMG_1.png", content_type="image/png"))])
    saved, paths, failed = pathway._process_uploads(9, files)
    assert saved == ["bank_statement"] and not failed
    path, data, ctype = fake_sb.uploads[0]
    assert path.startswith("9/bank_statement/") and path.endswith("_IMG_1.pdf")
    assert data.startswith(b"%PDF") and ctype == "application/pdf"
    assert fake_sb.writes[0][1] == "application_files"


def test_an_unreadable_photo_is_reported_by_its_own_name(fake_sb):
    files = MultiDict([("bank_files", FileStorage(io.BytesIO(b"not an image"), "IMG_2.HEIC"))])
    saved, _paths, failed = pathway._process_uploads(9, files)
    assert saved == [] and failed == ["IMG_2.HEIC"]


def test_a_storage_outage_is_reported_not_swallowed(fake_sb):
    fake_sb.storage_fails = True
    files = MultiDict([
        ("bank_files", FileStorage(io.BytesIO(b"%PDF"), "may.pdf")),
        ("bank_files", FileStorage(io.BytesIO(png_bytes()), "IMG_3.jpg", content_type="image/jpeg")),
        ("id_doc", FileStorage(io.BytesIO(b"img"), "dl.jpg")),
    ])
    saved, paths, failed = pathway._process_uploads(9, files)
    assert saved == [] and paths == []
    assert failed == ["may.pdf", "IMG_3.jpg", "dl.jpg"]


def test_slashes_in_filenames_cannot_escape_the_submission_folder(fake_sb):
    files = MultiDict([("voided_check", FileStorage(io.BytesIO(b"x"), "../../7/check.pdf"))])
    pathway._process_uploads(9, files)
    path = fake_sb.uploads[0][0]
    assert path.startswith("9/voided_check/") and path.count("/") == 2


def test_empty_file_fields_are_skipped(fake_sb):
    files = MultiDict([("bank_files", FileStorage(io.BytesIO(b""), ""))])
    assert pathway._process_uploads(9, files) == ([], [], [])


def test_an_oversize_upload_gets_json_not_an_html_page(client, monkeypatch):
    monkeypatch.setitem(pathway.app.config, "MAX_CONTENT_LENGTH", 10)
    r = client.post("/upload-documents/9", data=b"x" * 100,
                    headers={"Content-Type": "application/octet-stream"})
    assert r.status_code == 413
    assert r.get_json()["error"] == "too_large"

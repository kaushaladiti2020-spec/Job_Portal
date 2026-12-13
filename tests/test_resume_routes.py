from io import BytesIO

from docx import Document

from app.extensions import db
from app.models import Resume


def docx_bytes(text="alex@example.com Python Flask SQL. Education. Experience. Projects."):
    document = Document()
    document.add_paragraph(text)
    memory = BytesIO()
    document.save(memory)
    return memory.getvalue()


def sign_in(client, email):
    return client.post("/auth/register", data={
        "email": email, "password": "safe-password-123",
        "confirm_password": "safe-password-123",
    }, follow_redirects=True)


def test_resume_is_saved_after_skill_review_and_is_private(app):
    client = app.test_client()
    sign_in(client, "owner@example.com")
    response = client.post("/resume/upload", data={
        "resume": (BytesIO(docx_bytes()), "my_resume.docx")
    }, content_type="multipart/form-data")
    assert response.status_code == 302
    review_url = response.location
    with app.app_context():
        assert Resume.query.count() == 0

    assert client.get(review_url).status_code == 200
    token = review_url.rsplit("/", 1)[-1]
    response = client.post(f"/resume/review/{token}", data={"skills": ["Python", "Flask"]})
    assert response.status_code == 302
    report_url = response.location
    with app.app_context():
        assert Resume.query.count() == 1
        resume_id = Resume.query.one().id

    other = app.test_client()
    sign_in(other, "other@example.com")
    assert other.get(f"/resume/report/{resume_id}").status_code == 404
    assert client.get(report_url).status_code == 200

    # A later report can reuse skills already linked to this user.
    again = client.post("/resume/upload", data={
        "resume": (BytesIO(docx_bytes()), "second_resume.docx")
    }, content_type="multipart/form-data")
    token2 = again.location.rsplit("/", 1)[-1]
    saved_again = client.post(f"/resume/review/{token2}", data={"skills": ["Python", "Flask"]})
    assert saved_again.status_code == 302


def test_invalid_upload_returns_friendly_error(client):
    sign_in(client, "upload@example.com")
    response = client.post("/resume/upload", data={
        "resume": (BytesIO(b"not a pdf"), "resume.pdf")
    }, content_type="multipart/form-data")
    assert response.status_code == 400
    assert b"contents do not look like a valid PDF" in response.data

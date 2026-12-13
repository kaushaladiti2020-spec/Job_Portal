from io import BytesIO

import pytest

from app.services.recommender import job_description_match
from app.services.scoring import analyze_resume
from app.services.skills import extract_skills
from app.services.preprocessing import preprocess
from app.services.text_extraction import ResumeFileError, extract_text, validate_resume_file


def make_pdf(text):
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>", b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>", b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out.extend(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(out)
    out.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode())
    out.extend(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return bytes(out)


def test_file_validation_checks_extension_content_and_size():
    with pytest.raises(ResumeFileError):
        validate_resume_file("resume.pdf", b"not a pdf")
    with pytest.raises(ResumeFileError):
        validate_resume_file("resume.exe", b"%PDF-1.4")
    with pytest.raises(ResumeFileError):
        validate_resume_file("resume.pdf", b"%PDF-1.4" + b"a" * 30, max_bytes=10)
    assert validate_resume_file("resume.pdf", make_pdf("Python resume")) == "pdf"


def test_pdf_text_extraction():
    assert "Python resume" in extract_text(make_pdf("Python resume"), "pdf")


def test_docx_text_extraction():
    from docx import Document
    document = Document()
    document.add_paragraph("Python and SQL experience")
    memory = BytesIO()
    document.save(memory)
    content = memory.getvalue()
    assert validate_resume_file("resume.docx", content) == "docx"
    assert "Python and SQL" in extract_text(content, "docx")


def test_empty_pdf_text_is_rejected_as_scanned():
    with pytest.raises(ResumeFileError, match="scanned image"):
        extract_text(make_pdf(""), "pdf")


def test_skill_extraction_keeps_special_language_names():
    found = extract_skills("C, C++, C#, .NET, Node.js and Python")
    assert {"C", "C++", "C#", ".NET", "Node.js", "Python"}.issubset(set(found))


def test_preprocessing_preserves_special_language_tokens():
    processed = preprocess("C C++ C# .NET Node.js and Python")
    assert all(token in processed.split() for token in ("c", "cplusplus", "csharp", "dotnet", "nodedotjs", "python"))


def test_resume_score_is_bounded_and_suggests_missing_sections():
    result = analyze_resume("Python developer. Built a web application.")
    assert 0 <= result["score"] <= 100
    assert result["breakdown"]["Contact details"]["possible"] == 10
    assert any("education" in tip.lower() for tip in result["suggestions"])


def test_job_description_match_reports_skills_and_similarity():
    result = job_description_match("Python Flask SQL developer", "Python Flask engineer with Docker")
    assert result["percentage"] > 0
    assert "Python" in result["matched_skills"]
    assert "Docker" in result["missing_skills"]

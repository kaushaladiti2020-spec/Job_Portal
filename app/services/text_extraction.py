from io import BytesIO
from zipfile import BadZipFile, ZipFile

class ResumeFileError(ValueError):
    """A resume upload is malformed, unsupported, or unreadable."""


def validate_resume_file(filename, content, max_bytes=5 * 1024 * 1024):
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if not filename or extension not in {"pdf", "docx"}:
        raise ResumeFileError("Choose a PDF or DOCX resume.")
    if not content:
        raise ResumeFileError("The uploaded file is empty.")
    if len(content) > max_bytes:
        raise ResumeFileError("The resume must be 5 MB or smaller.")
    if extension == "pdf" and not content.startswith(b"%PDF-"):
        raise ResumeFileError("The file contents do not look like a valid PDF.")
    if extension == "docx":
        try:
            with ZipFile(BytesIO(content)) as archive:
                names = set(archive.namelist())
                if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                    raise ResumeFileError("The file contents do not look like a valid DOCX document.")
        except BadZipFile as exc:
            raise ResumeFileError("The file contents do not look like a valid DOCX document.") from exc
    return extension


def extract_text(content, extension):
    try:
        if extension == "pdf":
            import pdfplumber
            with pdfplumber.open(BytesIO(content)) as pdf:
                text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        elif extension == "docx":
            from docx import Document
            document = Document(BytesIO(content))
            chunks = [paragraph.text for paragraph in document.paragraphs]
            for table in document.tables:
                chunks.extend(cell.text for row in table.rows for cell in row.cells)
            text = "\n".join(chunks)
        else:
            raise ResumeFileError("Choose a PDF or DOCX resume.")
    except ResumeFileError:
        raise
    except Exception as exc:
        raise ResumeFileError("We could not read this document. Please try another PDF or DOCX file.") from exc
    if not text.strip():
        raise ResumeFileError(
            "No selectable text was found. This may be a scanned image; upload a text-based PDF or DOCX."
        )
    return text.strip()

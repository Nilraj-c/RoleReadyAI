from io import BytesIO

from pypdf import PdfReader


class ResumePDFError(Exception):
    pass


def extract_pdf_text(file) -> str:
    try:
        reader = PdfReader(BytesIO(file.getvalue()))
    except Exception as exc:
        raise ResumePDFError("This file could not be opened as a PDF.") from exc

    pages = []
    for page in reader.pages:
        try:
            text = page.extract_text()
        except Exception:
            text = None
        if text:
            pages.append(text)

    text = "\n".join(pages).strip()
    if not text:
        raise ResumePDFError(
            "No readable text was found. Please upload a text-based PDF, not a scanned image."
        )
    return text[:20_000]

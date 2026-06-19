import fitz  # pymupdf
from docx import Document
from docx.opc.exceptions import PackageNotFoundError


def extract_text(file_path: str) -> str:
    lower = file_path.lower()
    if lower.endswith(".pdf"):
        return _extract_pdf(file_path)
    elif lower.endswith((".docx", ".doc")):
        return _extract_docx(file_path)
    raise ValueError(f"Unsupported file type: {file_path}")


def _extract_pdf(path: str) -> str:
    doc = fitz.open(path)
    # ensure get_text returns a str (use explicit 'text' output) so join() gets Iterable[str]
    return "\n".join(page.get_text("text") for page in doc)


def _extract_docx(path: str) -> str:
    try:
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    except (PackageNotFoundError, Exception) as e:
        raise ValueError(
            "Could not read this Word file. If it is a legacy .doc file, "
            "please save it as .docx and try again."
        ) from e

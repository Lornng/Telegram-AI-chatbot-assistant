from docx import Document
from docx.shared import Pt


def write_docx(text: str, output_path: str, title: str = "Document") -> str:
    doc = Document()
    heading = doc.add_heading(title, level=1)
    heading.runs[0].font.size = Pt(16)

    for block in text.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        if block.startswith("# "):
            doc.add_heading(block[2:], level=2)
        elif block.startswith("## "):
            doc.add_heading(block[3:], level=3)
        elif block.startswith("- ") or block.startswith("• "):
            for line in block.splitlines():
                doc.add_paragraph(line.lstrip("-•").strip(), style="List Bullet")
        else:
            doc.add_paragraph(block)

    doc.save(output_path)
    return output_path

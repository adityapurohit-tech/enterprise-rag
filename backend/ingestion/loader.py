import fitz
from pathlib import Path

def load_pdf(path: Path):
    doc = fitz.open(path)
    pages = []
    for i, p in enumerate(doc, start=1):
        pages.append({"text": p.get_text(), "page": i, "source": path.name})
    return pages

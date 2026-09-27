import logging
from pathlib import Path

import fitz

logger = logging.getLogger(__name__)


def load_pdf(path: Path) -> list[dict]:
    """One entry per page so citations can point to the real page number."""
    pages = []
    with fitz.open(path) as doc:
        for i, p in enumerate(doc, start=1):
            text = p.get_text()
            if text.strip():
                pages.append({"text": text, "page": i, "source": path.name})

    if not pages:
        # Scanned PDFs have no text layer - they need OCR before ingestion.
        logger.warning("No extractable text in %s (scanned PDF? needs OCR) - skipped", path.name)
    return pages

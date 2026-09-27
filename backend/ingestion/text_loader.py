from pathlib import Path


def load_txt(path: Path) -> list[dict]:
    """Plain text has no pages; form-feed characters are treated as page breaks."""
    text = path.read_text(encoding="utf-8")
    return [
        {"text": page, "page": i, "source": path.name}
        for i, page in enumerate(text.split("\f"), start=1)
        if page.strip()
    ]

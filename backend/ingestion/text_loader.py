from pathlib import Path

def load_txt(path: Path):
    return path.read_text(encoding="utf-8")

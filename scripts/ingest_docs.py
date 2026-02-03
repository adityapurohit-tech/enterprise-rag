from pathlib import Path
import json
from backend.ingestion.loader import load_pdf
from backend.ingestion.text_loader import load_txt
from backend.ingestion.chunker import chunk_text

RAW = Path("data/raw_docs")
OUT = Path("data/processed_chunks")
OUT.mkdir(exist_ok=True)

for f in RAW.iterdir():
    if f.suffix == ".pdf":
        text = "\n".join(p["text"] for p in load_pdf(f))
    else:
        text = load_txt(f)

    chunks = chunk_text(text, f.name)
    (OUT / f"{f.stem}.json").write_text(json.dumps(chunks, indent=2))

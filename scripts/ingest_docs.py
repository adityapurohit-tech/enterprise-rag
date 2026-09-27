"""
Offline ingestion: load -> chunk (LangChain splitter) -> embed -> FAISS index,
then mirror document/chunk metadata into PostgreSQL in one transaction.
Run:  python -m scripts.ingest_docs
"""
import hashlib
import logging

from backend.config.settings import RAW_DOCS_DIR, INDEX_DIR
from backend.ingestion.loader import load_pdf
from backend.ingestion.text_loader import load_txt
from backend.ingestion.chunker import chunk_pages
from backend.storage import metadata_db
from backend.storage.vector_store import VectorStore

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("ingest")

LOADERS = {".pdf": load_pdf, ".txt": load_txt, ".md": load_txt}


def main():
    chunks, documents = [], []
    for f in sorted(RAW_DOCS_DIR.iterdir()):
        loader = LOADERS.get(f.suffix.lower())
        if not loader:
            log.info("skip %s (unsupported type)", f.name)
            continue
        pages = loader(f)
        doc_chunks = chunk_pages(pages)
        log.info("%-60s %3d chunks", f.name[:60], len(doc_chunks))
        if doc_chunks:
            chunks.extend(doc_chunks)
            documents.append({
                "source": f.name,
                "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                "page_count": len(pages),
            })

    if not chunks:
        raise SystemExit("No chunks produced - nothing to index.")

    store = VectorStore()
    store.build(chunks)
    store.save(INDEX_DIR)
    log.info("Indexed %d chunks -> %s", len(chunks), INDEX_DIR)

    if metadata_db.is_enabled():
        metadata_db.init_schema()
        metadata_db.sync_documents(documents, chunks)
        log.info("Synced %d documents / %d chunks to PostgreSQL", len(documents), len(chunks))
        metadata_db.close_pool()
    else:
        log.info("DATABASE_URL not set - skipped PostgreSQL metadata sync")


if __name__ == "__main__":
    main()

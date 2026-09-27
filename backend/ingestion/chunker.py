import re

from langchain_text_splitters import RecursiveCharacterTextSplitter

from backend.config.settings import CHUNK_SIZE, CHUNK_OVERLAP


def normalize_text(text: str) -> str:
    """Clean PDF extraction noise while keeping paragraph boundaries."""
    text = text.replace("�", "-").replace(" ", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_pages(pages: list[dict], size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[dict]:
    """
    Split each page with LangChain's RecursiveCharacterTextSplitter.

    The splitter prefers paragraph -> line -> sentence -> word boundaries,
    so chunks rarely cut a clause in half. Chunking per page keeps page
    numbers exact for citations; the overlap preserves context across
    chunk edges within a page.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size,
        chunk_overlap=overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks = []
    for page in pages:
        for i, piece in enumerate(splitter.split_text(normalize_text(page["text"]))):
            chunks.append({
                "chunk_id": f'{page["source"]}:p{page["page"]}:c{i}',
                "content": piece,
                "metadata": {"source": page["source"], "page": page["page"], "chunk_index": i},
            })
    return chunks

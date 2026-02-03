def chunk_text(text, source, size=500):
    words = text.split()
    chunks = []
    for i in range(0, len(words), size):
        chunks.append({
            "content": " ".join(words[i:i+size]),
            "metadata": {"source": source, "page": i//size + 1}
        })
    return chunks

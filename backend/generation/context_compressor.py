MAX_CONTEXT_CHARS = 3000

def compress_context(docs, max_chars: int = MAX_CONTEXT_CHARS):
    used_docs = []
    combined_text = ""

    for doc in docs:
        content = doc.get("content", "")
        if not content:
            continue

        if len(combined_text) + len(content) > max_chars:
            break

        combined_text += content.strip() + "\n"
        used_docs.append(doc)

    if len(combined_text) > max_chars:
        combined_text = combined_text[:max_chars]

    return combined_text.strip(), used_docs

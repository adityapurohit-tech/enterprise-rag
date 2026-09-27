from backend.config.settings import MAX_CONTEXT_CHARS


def compress_context(docs: list[dict], max_chars: int = MAX_CONTEXT_CHARS):
    """
    Keep whole chunks, in ranked order, until the character budget is spent.
    Whole chunks keep citations exact; the top chunk is always kept
    (truncated if it alone exceeds the budget) so context is never empty.
    """
    used_docs, total = [], 0

    for doc in docs:
        content = doc.get("content", "").strip()
        if not content:
            continue
        if total + len(content) > max_chars:
            if not used_docs:
                used_docs.append({**doc, "content": content[:max_chars]})
            break
        used_docs.append(doc)
        total += len(content)

    context = "\n".join(d["content"] for d in used_docs)
    return context, used_docs

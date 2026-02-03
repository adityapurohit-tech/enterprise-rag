def compress_context(docs, max_chars=1500):
    used = []
    text = ""
    for d in docs:
        if len(text) + len(d["content"]) > max_chars:
            break
        text += d["content"] + "\n"
        used.append(d)
    return text, used

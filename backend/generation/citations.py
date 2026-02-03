def build_citations(docs):
    cites = []
    for d in docs:
        m = d["metadata"]
        cites.append(f'{m["source"]}#page{m["page"]}')
    return list(set(cites))

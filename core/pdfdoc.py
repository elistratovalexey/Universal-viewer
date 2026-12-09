"""Поиск по тексту и оглавление PDF (десктоп)."""
import fitz


def search(path, query, limit=300):
    q = query.strip().lower()
    out = []
    if not q:
        return out
    doc = fitz.open(path)
    try:
        for i in range(len(doc)):
            page = doc[i]
            if page.search_for(query):
                text = page.get_text().replace("\n", " ")
                pos = text.lower().find(q)
                snippet = text[max(0, pos - 40):pos + 80] if pos >= 0 else text[:100]
                out.append((i, snippet.strip()))
                if len(out) >= limit:
                    break
    finally:
        doc.close()
    return out


def toc(path):
    doc = fitz.open(path)
    try:
        return [(lvl, title, page - 1) for lvl, title, page in doc.get_toc()]
    finally:
        doc.close()

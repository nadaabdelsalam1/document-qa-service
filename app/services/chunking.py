from app.core.config import CHUNK_SIZE_CHARS, CHUNK_OVERLAP_CHARS

# coarse to fine: paragraph, line, sentence, word
SEPARATORS = ["\n\n", "\n", ". ", " "]

# if size of chunk larger than 'size' recurses with finer separator
def _split(text, size, seps):
    """breaks text into paragraphs first then if its larger than size, breaks into lines then sentences then words then characters."""
    if len(text) <= size:
        return [text]
    if not seps:
        return [text[i:i + size] for i in range(0, len(text), size)]

    sep, rest = seps[0], seps[1:]
    if sep not in text:
        return _split(text, size, rest)

    pieces = []
    parts = text.split(sep)
    for i, part in enumerate(parts):
        if i < len(parts) - 1:
            part += sep
        if part:
            pieces.extend(_split(part, size, rest))
    return pieces

def split_text(text, size=CHUNK_SIZE_CHARS, overlap=CHUNK_OVERLAP_CHARS):
    if overlap >= size:
        raise ValueError("overlap must be smaller than chunk size")

    # leave room for overlap so a finished chunk never goes over size
    pieces = _split(text, size - overlap, SEPARATORS)

    chunks = []
    current = ""
    for piece in pieces:
        if current and len(current) + len(piece) > size:
            chunks.append(current)
            # start the overlap at a word boundary not mid-word
            tail = current[-overlap:] if overlap else ""
            if tail and len(current) > overlap and not current[-overlap - 1].isspace():
                tail = tail[tail.find(" ") + 1:]
            current = tail + piece
            
        else:
            current += piece
    if current:
        chunks.append(current)

    return [c.strip() for c in chunks if c.strip()]

def chunk_pages(pages):
    chunks = []
    for page_number, text in enumerate(pages, start=1):
        for piece in split_text(text):
            chunks.append({"page": page_number, "index": len(chunks), "text": piece})
    return chunks
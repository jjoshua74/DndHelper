_MAX_PASSAGE_CHARS = 1500


def segment_into_passages(text: str) -> list[str]:
    """Split raw markdown on blank lines, enforcing max length per passage."""
    raw_blocks = _split_on_blank_lines(text)
    passages: list[str] = []
    for block in raw_blocks:
        block = block.strip()
        if not block:
            continue
        if len(block) <= _MAX_PASSAGE_CHARS:
            passages.append(block)
        else:
            passages.extend(_split_long_block(block))
    return passages


def _split_on_blank_lines(text: str) -> list[str]:
    """Split text into blocks separated by one or more blank lines."""
    blocks: list[str] = []
    current: list[str] = []
    for line in text.splitlines():
        if line.strip() == "":
            if current:
                blocks.append("\n".join(current))
                current = []
        else:
            current.append(line)
    if current:
        blocks.append("\n".join(current))
    return blocks


def _split_long_block(block: str) -> list[str]:
    """Split a block that exceeds max chars into sentence-boundary chunks."""
    sentences = block.replace(". ", ".\n").splitlines()
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        candidate = f"{current} {sentence}".strip() if current else sentence
        if len(candidate) <= _MAX_PASSAGE_CHARS:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = sentence
    if current:
        chunks.append(current)
    return chunks

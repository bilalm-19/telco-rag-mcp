"""Cut a note into chunks: one per ## section, split further only if over MAX_TOKENS.

The rules are in docs/CHUNKING.md. A long section goes down a ladder and stops at
the first step where every piece fits: paragraphs, then sentences / list items /
table rows, then clauses, then words.
"""
import re
from functools import lru_cache

from tokenizers import Tokenizer

from telco_rag import config

ABBREVIATIONS = ("e.g.", "i.e.", "vs.", "approx.", "min.", "max.", "no.")
OVERLAP_WORDS = 10
LABEL_ROOM = " (part 99 of 99)"  # reserve room for the longest part label

# A sentence ends at . ! ? plus whitespace, then a capital, digit, quote or bracket.
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])")
CLAUSE_END = re.compile(r"(?<=[;:,])\s+")
LIST_ITEM = re.compile(r"\s*([-*+]|\d+[.)])\s+")
TABLE_RULE = re.compile(r"\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")


@lru_cache(maxsize=1)
def _tokenizer():
    tok = Tokenizer.from_file(str(config.MODEL_DIR / "tokenizer.json"))
    tok.no_truncation()  # count the whole text, not the part Chroma keeps
    tok.no_padding()  # the shipped file pads every text to 128, hiding real lengths
    return tok


def count_tokens(text):
    """Tokens the model sees for this text, including its [CLS] and [SEP] markers."""
    return len(_tokenizer().encode(text).ids)


def _size(text):
    # Without the two markers, so the sizes of joined pieces add up.
    return count_tokens(text) - 2


# --- Reading the note -------------------------------------------------------

def parse_sections(name, text):
    """Return (title, [(heading or None, body), ...])."""
    lines = text.splitlines()
    title = name  # no "# " title: fall back to the file name
    for i, line in enumerate(lines):
        if line.startswith("# "):
            title = line[2:].strip()
            del lines[i]
            break

    sections, heading, body = [], None, []
    for line in lines:
        if line.startswith("## "):
            if heading is not None or "\n".join(body).strip():
                sections.append((heading, "\n".join(body).strip()))
            heading, body = line[3:].strip(), []
        else:
            body.append(line)  # "###" lines stay inside their "##" section
    if heading is not None or "\n".join(body).strip() or not sections:
        sections.append((heading, "\n".join(body).strip()))
    return title, sections


# --- The ladder below paragraphs ---------------------------------------------

def _sentences(text):
    pieces = SENTENCE_END.split(text.strip())
    merged = []
    for p in pieces:
        last_word = merged[-1].split()[-1].lower().lstrip("(\"'[") if merged else ""
        if last_word in ABBREVIATIONS:
            merged[-1] += " " + p  # "approx. 5 minutes" is one sentence
        else:
            merged.append(p)
    return merged


def _clauses(text):
    return CLAUSE_END.split(text.strip())


LADDER = (_sentences, _clauses, str.split)  # str.split gives words


def _pieces(unit, sep, budget, level):
    """Cut one unit down the ladder until each piece fits.

    A piece is (text, separator before it, size, is_word).
    """
    size = _size(unit)
    if size <= budget or level >= len(LADDER):
        return [(unit, sep, size, level == len(LADDER))]
    subs = LADDER[level](unit)
    if len(subs) == 1:
        return _pieces(unit, sep, budget, level + 1)  # no cut point here, go lower
    out = []
    for j, sub in enumerate(subs):
        out += _pieces(sub, sep if j == 0 else " ", budget, level + 1)
    return out


def _overlap(part):
    """The tail of a part that the next part repeats: one unit, or 10 words."""
    if not part:
        return []
    if not part[-1][3]:
        return [part[-1]]
    tail = []
    for piece in reversed(part):
        if not piece[3] or len(tail) == OVERLAP_WORDS:
            break
        tail.insert(0, piece)
    return tail


def _pack(pieces, budget):
    """Pack pieces into parts; each part starts with the tail of the one before.

    Returns [(part, number of leading pieces that are overlap), ...].
    """
    parts, i = [], 0
    while i < len(pieces):
        part = _overlap(parts[-1][0]) if parts else []
        used = sum(p[2] for p in part)
        if part and used + pieces[i][2] > budget:
            part, used = [], 0  # the overlap would leave no room for new text
        n_overlap = len(part)
        start = i
        while i < len(pieces) and (used + pieces[i][2] <= budget or i == start):
            # i == start: always take one new piece so the loop ends;
            # a piece over budget is then caught by the safety check.
            part.append(pieces[i])
            used += pieces[i][2]
            i += 1
        parts.append((part, n_overlap))
    return parts


def _render(part):
    return part[0][0] + "".join(sep + text for text, sep, _, _ in part[1:])


def _is_line_unit(line):
    return bool(LIST_ITEM.match(line)) or line.lstrip().startswith("|")


def _line_units(lines):
    """List items and table rows; other lines join the unit above them."""
    units = []
    for line in lines:
        if units and not _is_line_unit(line) and not units[-1].lstrip().startswith("|"):
            units[-1] += "\n" + line
        else:
            units.append(line)
    return units


def _split_paragraph(para, budget):
    """Split one paragraph that is over budget (ladder steps b to d).

    Returns [(text, repeat), ...]; repeat is the start of text copied from the part before.
    """
    lines = para.splitlines()
    head = ""
    if len(lines) > 2 and lines[0].lstrip().startswith("|") and TABLE_RULE.match(lines[1]):
        head, lines = "\n".join(lines[:2]), lines[2:]
        budget -= _size(head)  # every part repeats the header row
    if head or any(_is_line_unit(line) for line in lines):
        pieces = []
        for unit in _line_units(lines):
            pieces += _pieces(unit, "\n", budget, 0)
    else:
        pieces = _pieces(para, "", budget, 0)
    prefix = head + "\n" if head else ""
    out = []
    for k, (part, n_overlap) in enumerate(_pack(pieces, budget)):
        if k == 0:
            repeat = ""  # the first part follows a paragraph break, nothing is copied
        elif n_overlap:
            repeat = prefix + _render(part[:n_overlap])
        else:
            repeat = head  # overlap skipped: only the table header is copied, if any
        out.append((prefix + _render(part), repeat))
    return out


def _split_body(body, budget):
    """Pack whole paragraphs; split only a paragraph that alone is over budget.

    Returns [(text, repeat), ...]; repeat is empty after a paragraph break.
    """
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    parts, current, used = [], [], 0
    for para in paragraphs:
        size = _size(para)
        if size > budget:
            if current:
                parts.append(("\n\n".join(current), ""))
            current, used = [], 0
            parts += _split_paragraph(para, budget)
        elif current and used + size > budget:
            parts.append(("\n\n".join(current), ""))  # no overlap between paragraphs
            current, used = [para], size
        else:
            current.append(para)
            used += size
    if current:
        parts.append(("\n\n".join(current), ""))
    return parts


# --- Public ------------------------------------------------------------------

def chunk_section(title, heading, body):
    """Return [(chunk text, repeat), ...] for one section; each text starts with its prefix."""
    prefix = title if heading is None else f"{title} > {heading}"
    whole = f"{prefix}\n{body}" if body else prefix
    if count_tokens(whole) <= config.MAX_TOKENS:
        return [(whole, "")]
    # count_tokens includes the 2 markers, so the rest is left for the body.
    budget = config.MAX_TOKENS - count_tokens(prefix + LABEL_ROOM)
    parts = _split_body(body, budget)
    n = len(parts)
    return [(f"{prefix} (part {i} of {n})\n{p}", repeat)
            for i, (p, repeat) in enumerate(parts, 1)]


def chunk_note(name, text):
    """Cut a note into chunks: [{"text", "section", "part", "parts", "repeat"}, ...].

    repeat is the exact start of the body (text after the label line) that copies
    the previous part, so retrieval can join parts without matching text.
    """
    title, sections = parse_sections(name, text)
    chunks = []
    for heading, body in sections:
        parts = chunk_section(title, heading, body)
        for i, (chunk_text, repeat) in enumerate(parts, 1):
            chunks.append({"text": chunk_text, "section": heading or title,
                           "part": i, "parts": len(parts), "repeat": repeat})
    # Safety net: only a bug can get here, since splitting goes down to words.
    for c in chunks:
        n = count_tokens(c["text"])
        if n > config.MAX_TOKENS:
            raise ValueError(f"note '{name}', section '{c['section']}' part {c['part']}: "
                             f"chunk is {n} tokens, over the limit of {config.MAX_TOKENS}")
    return chunks

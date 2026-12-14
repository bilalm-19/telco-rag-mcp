import re

import pytest

from telco_rag import config
from telco_rag.chunking import _sentences, chunk_note, count_tokens

LIMIT = config.MAX_TOKENS

P1 = ("Patchy Wi-Fi is one of the most common complaints, and it is usually caused by the position "
      "of the router and not by the line. Before changing any settings, ask the customer which rooms "
      "are affected and whether the problem is there all day or only at certain times. Record the "
      "answers in the ticket.")
P2 = ("Start with the router's position. A router on the floor, inside a cupboard or behind a "
      "television loses a large share of its signal before it leaves the room. Ask the customer to "
      "move it to a central, open spot at about shoulder height, with nothing stacked on top of it. "
      "Thick walls, brick, concrete and large mirrors block Wi-Fi far more than plasterboard does, so "
      "check what lies between the router and the weak room. Next, check for interference. Cordless "
      "phones, baby monitors and microwave ovens all share the 2.4 GHz band, which is why it slows "
      "down when they are in use. The 5 GHz band suffers far less interference, but it covers a "
      "shorter distance and struggles with walls (e.g. a bedroom two rooms away). If the weak room is "
      "close to the router, suggest the 5 GHz band. If it is far away, the 2.4 GHz band is the better "
      "choice, even though it is slower. Then look at how many devices are connected. A home with 20 "
      "or more connected devices, including smart speakers, cameras and phones, can overload an older "
      "router even when the signal is strong. Ask the customer to disconnect devices they do not use "
      "and retest. If the signal is strong in every room but speeds are still low, the router may be "
      "the limit and a replacement should be considered. Do not suggest a replacement before the "
      "position, band and device checks are done.")
P3 = ("Record each change you ask the customer to make and the result after it, so that the next "
      "person does not repeat the same steps. If a Wi-Fi extender is suggested, tell the customer it "
      "will reduce the speed of devices connected through it.")


def body(chunk):
    return chunk["text"].split("\n", 1)[1]


def note(heading, text):
    return f"# Test note\n\n## {heading}\n{text}\n"


def check_limits(chunks):
    for c in chunks:
        assert count_tokens(c["text"]) <= LIMIT


def test_real_notes_one_chunk_per_section():
    for path in sorted(config.VAULT_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        chunks = chunk_note(path.stem, text)
        check_limits(chunks)
        # One chunk per "##" section, or several parts if a section is long.
        assert sum(c["part"] == 1 for c in chunks) == len(re.findall(r"(?m)^## ", text))


def test_short_section_is_one_chunk_with_prefix():
    chunks = chunk_note("x", note("Step 2: Restart", "Unplug the modem for 30 seconds."))
    assert chunks == [{"text": "Test note > Step 2: Restart\nUnplug the modem for 30 seconds.",
                       "section": "Step 2: Restart", "part": 1, "parts": 1, "repeat": ""}]


def test_long_paragraph_splits_by_paragraph_then_sentence_with_overlap():
    # 3 paragraphs; only P2 is over budget, so only P2 is cut at sentences.
    chunks = chunk_note("x", note("Patchy Wi-Fi", "\n\n".join([P1, P2, P3])))
    check_limits(chunks)
    n = len(chunks)
    assert n >= 3
    for i, c in enumerate(chunks, 1):
        assert c["text"].startswith(f"Test note > Patchy Wi-Fi (part {i} of {n})\n")
        assert (c["part"], c["parts"], c["section"]) == (i, n, "Patchy Wi-Fi")

    # No text lost: every sentence is in some chunk.
    all_text = " ".join(c["text"] for c in chunks)
    for s in _sentences(P1) + _sentences(P2) + _sentences(P3):
        assert s in all_text

    # P1 and P3 fit, so they stay whole and are not overlapped (cut between paragraphs).
    assert P1 in body(chunks[0])
    p2_parts = [body(c) for c in chunks if P1 not in body(c) and P3 not in body(c)]
    assert len(p2_parts) >= 2
    # Inside P2: each part starts with the last sentence of the part before.
    for prev, nxt in zip(p2_parts, p2_parts[1:]):
        assert nxt.startswith(_sentences(prev)[-1])


def test_paragraphs_are_packed_whole():
    # Two medium paragraphs that do not fit together go in separate parts, uncut.
    para = " ".join(["The modem keeps a log of every restart and signal drop."] * 12)
    chunks = chunk_note("x", note("Logs", f"{para}\n\n{para}"))
    check_limits(chunks)
    assert [body(c) for c in chunks] == [para, para]


def test_long_list_splits_by_item_with_overlap():
    items = [f"- Item {i}: check the cable at port {i} and write the result in the ticket."
             for i in range(1, 31)]
    chunks = chunk_note("x", note("Checklist", "Work through this list:\n" + "\n".join(items)))
    check_limits(chunks)
    assert len(chunks) > 1
    parts = [body(c).split("\n") for c in chunks]
    for lines in parts:
        for line in lines:
            assert line in items or line == "Work through this list:"  # whole items only
    for prev, nxt in zip(parts, parts[1:]):
        assert nxt[0] == prev[-1]  # one item of overlap
    assert set(items) <= {line for lines in parts for line in lines}


def test_long_table_splits_by_row_with_header_repeated():
    header = "| Plan | Speed | Notes |\n|---|---|---|"
    rows = [f"| Plan {i} | {i * 10} Mbps | Suitable for a small household with light use |"
            for i in range(1, 31)]
    chunks = chunk_note("x", note("Plans", header + "\n" + "\n".join(rows)))
    check_limits(chunks)
    assert len(chunks) > 1
    seen = set()
    for c in chunks:
        assert body(c).startswith(header + "\n")
        part_rows = body(c)[len(header) + 1:].split("\n")
        assert all(r in rows for r in part_rows)
        seen.update(part_rows)
    assert seen == set(rows)


def test_very_long_sentence_is_cut_at_clauses():
    clauses = [f"check port {i} for loose cables" for i in range(1, 80)]
    sentence = "Before escalating, " + ", ".join(clauses) + "."
    chunks = chunk_note("x", note("Ports", sentence))
    check_limits(chunks)
    assert len(chunks) > 1
    all_text = " ".join(body(c) for c in chunks)
    for clause in clauses:
        assert clause in all_text
    for prev, nxt in zip(chunks, chunks[1:]):
        last_clause = re.split(r"(?<=,)\s+", body(prev))[-1]
        assert body(nxt).startswith(last_clause)  # one clause of overlap


def test_very_long_clause_is_cut_at_words_with_10_word_overlap():
    words = [f"w{i}" for i in range(400)]
    chunks = chunk_note("x", note("Words", " ".join(words)))
    check_limits(chunks)
    assert len(chunks) > 1
    parts = [body(c).split() for c in chunks]
    for prev, nxt in zip(parts, parts[1:]):
        assert nxt[:10] == prev[-10:]
    assert set(words) == {w for p in parts for w in p}  # nothing lost


def test_sentence_detection():
    text = ("Use 2.4 GHz, e.g. Plus plans. Wait approx. 5 minutes. 3 lights show. "
            "Compare 5 GHz vs. 2.4 GHz. Then call (i.e. ring) back.")
    assert _sentences(text) == ["Use 2.4 GHz, e.g. Plus plans.", "Wait approx. 5 minutes.",
                                "3 lights show.", "Compare 5 GHz vs. 2.4 GHz.",
                                "Then call (i.e. ring) back."]


def test_note_without_title_uses_file_name():
    chunks = chunk_note("odd-note", "## Only section\nSome text.")
    assert chunks[0]["text"] == "odd-note > Only section\nSome text."


def test_note_without_sections_is_one_section():
    chunks = chunk_note("x", "# Plain note\n\nJust a paragraph.\n\n### Sub\nMore text.")
    assert len(chunks) == 1
    assert chunks[0]["text"] == "Plain note\nJust a paragraph.\n\n### Sub\nMore text."
    assert chunks[0]["section"] == "Plain note"


def test_subheadings_stay_in_their_section():
    chunks = chunk_note("x", "# T\n## A\none\n### A1\ntwo\n## B\nthree")
    assert [c["section"] for c in chunks] == ["A", "B"]
    assert "### A1\ntwo" in chunks[0]["text"]


def check_repeats(chunks):
    """repeat is an exact prefix of the body, and the previous part ends with its copied text."""
    assert chunks[0]["repeat"] == ""
    for prev, c in zip(chunks, chunks[1:]):
        assert body(c).startswith(c["repeat"])
        if not c["repeat"].startswith("|"):  # table repeats are checked in their own test
            assert body(prev).endswith(c["repeat"])


def test_repeat_is_empty_for_single_part_sections():
    chunks = chunk_note("x", note("A", "Short.") + "\n## B\nAlso short.")
    assert [c["repeat"] for c in chunks] == ["", ""]


def test_repeat_for_sentence_split_and_paragraph_cut():
    chunks = chunk_note("x", note("Patchy Wi-Fi", "\n\n".join([P1, P2, P3])))
    check_repeats(chunks)
    # Inside P2 the repeat is the overlap sentence; at the paragraph cuts it is empty.
    assert chunks[1]["repeat"] == ""  # P2 starts after a paragraph break
    assert any(c["repeat"] for c in chunks)
    assert chunks[-1]["repeat"] == ""  # P3 follows a paragraph break
    for c in chunks:
        if c["repeat"]:
            assert c["repeat"] in _sentences(P2)


def test_repeat_for_table_split_includes_header_and_overlap_row():
    header = "| Plan | Speed | Notes |\n|---|---|---|"
    rows = [f"| Plan {i} | {i * 10} Mbps | Suitable for a small household with light use |"
            for i in range(1, 31)]
    chunks = chunk_note("x", note("Plans", header + "\n" + "\n".join(rows)))
    assert len(chunks) > 1
    check_repeats(chunks)
    assert chunks[0]["repeat"] == ""
    for prev, c in zip(chunks, chunks[1:]):
        assert c["repeat"] == header + "\n" + body(prev).split("\n")[-1]


def test_repeat_for_list_and_word_splits():
    items = "\n".join(f"- Item {i}: check the cable at port {i} and note it." for i in range(1, 31))
    words = " ".join(f"w{i}" for i in range(400))
    for text in (items, words):
        chunks = chunk_note("x", note("Long", text))
        assert len(chunks) > 1
        check_repeats(chunks)
        assert all(c["repeat"] for c in chunks[1:])


def test_paragraphs_packed_whole_have_empty_repeat():
    para = " ".join(["The modem keeps a log of every restart and signal drop."] * 12)
    chunks = chunk_note("x", note("Logs", f"{para}\n\n{para}"))
    assert [c["repeat"] for c in chunks] == ["", ""]


def test_safety_check_raises_on_unsplittable_text():
    # One "word" with no spaces is hundreds of tokens; it cannot be cut further.
    giant = ".".join(["x"] * 400)
    with pytest.raises(ValueError, match="note 'big'"):
        chunk_note("big", note("Giant", giant))

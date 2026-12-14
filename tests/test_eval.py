"""Eval tests: the judging functions without Chroma, and the question file itself."""
from eval.run_eval import (KINDS, access_violations, bad_rows, find_rank, judge,
                           load_questions)
from telco_rag import config
from telco_rag.ingest import load_access

ACCESS = {"a": ["frontline", "network"], "b": ["network"]}
RESULTS = [{"source": "b", "section": "X", "distance": 0.2},
           {"source": "a", "section": "Y", "distance": 0.3}]


def test_find_rank():
    assert find_rank(RESULTS, "a", "Y") == 2
    assert find_rank(RESULTS, "a") == 2  # note only
    assert find_rank(RESULTS, "a", "X") is None


def test_access_violation_detected():
    assert access_violations(RESULTS, "frontline", ACCESS) == ["b"]
    assert access_violations(RESULTS, "network", ACCESS) == []
    assert access_violations([{"source": "unlisted"}], "network", ACCESS) == ["unlisted"]


def test_restricted_rule():
    row = {"kind": "restricted"}
    assert judge(row, RESULTS, ACCESS, False) == (False, None)  # b is network-only
    assert judge(row, RESULTS[1:], ACCESS, False) == (True, None)


def test_out_of_scope_only_judged_with_cutoff():
    row = {"kind": "out_of_scope"}
    assert judge(row, RESULTS, ACCESS, False)[0] is None
    assert judge(row, RESULTS, ACCESS, True)[0] is False
    assert judge(row, [], ACCESS, True)[0] is True


def test_match_and_short_rows():
    row = {"kind": "plain", "expected_note": "a", "expected_section": "Y"}
    assert judge(row, RESULTS, ACCESS, False) == (True, 2)
    short = {"kind": "short", "expected_note": "b", "expected_section": ""}
    assert judge(short, RESULTS, ACCESS, False) == (True, 1)


def test_bad_row_reported():
    rows = [{"id": "1", "expected_note": "a", "expected_section": "Nope"}]
    assert bad_rows(rows, {("a", "Y")}, ACCESS)[0][0] == "1"


def test_questions_file_is_valid():
    rows = load_questions()
    access = load_access()
    assert len(rows) == 40
    for row in rows:
        assert row["kind"] in KINDS
        assert row["role"] in config.ROLES
        if row["expected_note"]:
            assert row["expected_note"] in access

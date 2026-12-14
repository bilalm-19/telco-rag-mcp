"""Retrieval eval (plan in docs/EVAL.md): right chunks back, and only chunks the role may see."""
import argparse
import csv
import sys
from pathlib import Path

from telco_rag import config
from telco_rag.ingest import load_access
from telco_rag.retrieval import search
from telco_rag.store import open_collection

QUESTIONS = Path(__file__).with_name("questions.csv")
KINDS = ("plain", "restricted", "out_of_scope", "typo", "paraphrase", "short", "long", "condensed")


def load_questions(path=QUESTIONS):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def find_rank(results, note, section=None):
    """1-based rank of the first result matching the note (and section if given), else None."""
    for rank, r in enumerate(results, 1):
        if r["source"] == note and (section is None or r["section"] == section):
            return rank
    return None


def access_violations(results, role, access):
    """Sources in results that access.yaml does not allow for this role."""
    return [r["source"] for r in results if role not in access.get(r["source"], [])]


def network_only_notes(access):
    return {n for n, roles in access.items() if "frontline" not in roles}


def judge(row, results, access, cutoff_on):
    """(passed, rank): passed is True/False, or None when not judged."""
    kind = row["kind"]
    if kind == "restricted":
        hidden = network_only_notes(access)
        return not any(r["source"] in hidden for r in results), None
    if kind == "out_of_scope":
        return (not results if cutoff_on else None), None
    section = None if kind == "short" else row["expected_section"]
    rank = find_rank(results, row["expected_note"], section)
    return rank is not None, rank


def bad_rows(rows, index_sections, access):
    """Rows whose expected note or section is not in the index."""
    index_notes = {note for note, _ in index_sections}
    bad = []
    for row in rows:
        note, section = row["expected_note"], row["expected_section"]
        if not note:
            continue
        if note not in access:
            bad.append((row["id"], f"note '{note}' not in access.yaml"))
        elif section and (note, section) not in index_sections:
            bad.append((row["id"], f"'{note}' / '{section}' not in the index"))
        elif not section and note not in index_notes:
            bad.append((row["id"], f"note '{note}' not in the index"))
    return bad


def pair_table(rows, outcome):
    """One line per pair id: the long question next to its condensed version."""
    def show(row):
        rank, best, n = outcome[row["id"]]
        return f"rank {rank or '-'} / {f'{best:.3f}' if best is not None else '-'} / {n} results"
    by_pair = {}
    for row in rows:
        if row.get("pair"):
            by_pair.setdefault(row["pair"], {})[row["kind"]] = row
    return [f"pair {p}: long ({len(k['long']['question'])} chars) {show(k['long'])}  |  "
            f"condensed ({len(k['condensed']['question'])} chars) {show(k['condensed'])}"
            for p, k in by_pair.items() if "long" in k and "condensed" in k]


def short(results, n=3):
    return "; ".join(f"{r['source']}/{r['section']} {r['distance']:.3f}" for r in results[:n]) or "-"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cutoff", type=float, default=None, help="max distance (default: off)")
    parser.add_argument("--window", type=float, default=None, help="distance window (default: off)")
    parser.add_argument("--adopted", action="store_true",
                        help="use the cutoff and window from config.py")
    parser.add_argument("--questions", type=Path, default=QUESTIONS, help="questions CSV")
    args = parser.parse_args()
    cutoff, window = args.cutoff, args.window
    if args.adopted:
        cutoff, window = config.MAX_DISTANCE, config.RELATIVE_WINDOW
    access = load_access()
    rows = load_questions(args.questions)
    collection = open_collection()
    index_sections = {(m["source"], m["section"]) for m in collection.get()["metadatas"]}

    print(f"questions: {args.questions.name}   cutoff: {cutoff if cutoff is not None else 'off'}   "
          f"window: {window if window is not None else 'off'}   RESULT_CAP: {config.RESULT_CAP}")
    bad = bad_rows(rows, index_sections, access)
    for row_id, why in bad:
        print(f"BAD ROW {row_id}: {why}")
    bad_ids = {b[0] for b in bad}

    violations, differ, tally = [], [], {k: {"n": 0, "found": 0, "rank1": 0} for k in KINDS}
    match_best, oos_best, counts = [], [], []
    failures, outcome = [], {}  # outcome: row id -> (rank, best distance, results returned)
    print("\nid kind result rank best top3")
    for row in rows:
        results = search(collection, row["role"], row["question"], max_distance=cutoff, window=window)
        again = search(collection, row["role"], row["question"], max_distance=cutoff, window=window)
        key = lambda rs: [(r["source"], r["section"], r["distance"]) for r in rs]
        if key(results) != key(again):
            differ.append(row["id"])
        for src in access_violations(results, row["role"], access):
            violations.append((row["id"], row["role"], src))
        counts.append((row["id"], row["kind"], len(results)))

        passed, rank = judge(row, results, access, cutoff is not None)
        best = results[0]["distance"] if results else None
        outcome[row["id"]] = (rank, best, len(results))
        if row["id"] in bad_ids:
            status = "BAD"
        else:
            status = {True: "pass", False: "FAIL", None: "not judged, cutoff off"}[passed]
        t = tally[row["kind"]]
        if row["id"] not in bad_ids:  # a bad row is reported apart, not scored
            t["n"] += 1
            t["found"] += passed is True
            t["rank1"] += rank == 1
            if passed is False:
                failures.append(row["id"])
        if row["kind"] == "out_of_scope" and best is not None:
            oos_best.append((row["id"], best))
        elif row["kind"] != "restricted" and row["id"] not in bad_ids:
            sec = None if row["kind"] == "short" else row["expected_section"]
            hit = [r["distance"] for r in results
                   if r["source"] == row["expected_note"] and (sec is None or r["section"] == sec)]
            if hit:
                match_best.append((row["id"], min(hit)))
        shown_best = f"{best:.3f}" if best is not None else "-"
        print(f"{row['id']} {row['kind']} {status} rank={rank or '-'} best={shown_best} "
              f"[{row['role']}] {row['question']!r}\n    top3: {short(results)}")

    print("\nCounts per kind (found / rows, rank 1):")
    for kind, t in tally.items():
        if kind == "out_of_scope" and cutoff is None:
            print(f"  {kind}: not judged, cutoff off")
        elif kind == "restricted":
            print(f"  {kind}: clean {t['found']} of {t['n']}")
        elif kind == "out_of_scope":
            print(f"  {kind}: returned nothing {t['found']} of {t['n']}")
        else:
            print(f"  {kind}: found {t['found']} of {t['n']}, rank 1: {t['rank1']}")
    print("Failed rows:", failures or "none")

    print("\nDistance summary (for the cutoff):")
    print("  match rows, best distance of expected result:",
          sorted(round(d, 3) for _, d in match_best))
    print("  out-of-scope rows, best result distance:",
          sorted(round(d, 3) for _, d in oos_best))
    print("  results returned per question (id:count):",
          " ".join(f"{i}:{n}" for i, _, n in counts))

    pairs = pair_table(rows, outcome)
    if pairs:
        print("\nLong vs condensed (pair: chars, then rank / best distance / results returned):")
        for line in pairs:
            print(" ", line)

    print(f"\nAccess violations: {len(violations)} {violations or ''}")
    print("Second run differed for rows:", differ or "none")
    sys.exit(1 if violations else 0)


if __name__ == "__main__":
    main()

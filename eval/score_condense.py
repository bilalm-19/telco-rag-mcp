"""Score LLM-written queries: how short are they, and what does the real search return for them?"""
import json
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, ".")
from telco_rag import config
from telco_rag.ingest import load_access
from telco_rag.retrieval import search
from telco_rag.store import open_collection

D = Path(sys.argv[1])
rows = json.load(open(D / "rows.json"))
access = load_access()
network_only = {n for n, r in access.items() if "frontline" not in r}
collection = open_collection()
LINE = re.compile(r"^\s*(\d+)\s*:\s*(TOOL_CALL|NO_TOOL_CALL)\s*(.*)$")

per_model = {}
detail = []
for f in sorted(D.glob("out_*.txt")):
    model = f.stem.split("_")[1]
    for line in f.read_text(encoding="utf-8").splitlines():
        m = LINE.match(line)
        if not m or m.group(1) not in rows:
            continue
        rid, kind, rest = m.groups()
        row = rows[rid]
        rec = {"id": rid, "model": model, "file": f.stem, "kind": row["kind"], "called": kind == "TOOL_CALL", "story_chars": row["chars"]}
        if rec["called"]:
            try:
                q = json.loads(rest)["query"]
            except Exception:
                q = re.search(r'"query"\s*:\s*"(.*)"\s*}?\s*$', rest)
                q = q.group(1) if q else rest
            rec["query"] = q
            rec["q_chars"] = len(q)
            if len(q) > config.MAX_QUERY_CHARS:
                rec["result"] = "rejected (over 500)"
            else:
                res = search(collection, row["role"], q)
                rec["n_results"] = len(res)
                rec["leak"] = any(r["source"] in network_only for r in res) if row["role"] == "frontline" else False
                if row["note"]:
                    sec = row["section"]
                    rank = next((i for i, r in enumerate(res, 1) if r["source"] == row["note"] and r["section"] == sec), None)
                    rec["rank"] = rank
        per_model.setdefault(model, []).append(rec)
        detail.append(rec)

print("Files:", sorted({r["file"] for r in detail}))
for model, recs in sorted(per_model.items()):
    runs = len({r["file"] for r in recs})
    match = [r for r in recs if r["kind"] == "long"]
    called = [r for r in recs if r["called"]]
    qc = [r["q_chars"] for r in called]
    print(f"\n== {model}: {runs} runs, {len(recs)} answers")
    print(f"  called the tool: {len(called)} of {len(recs)}  (long match stories called: {sum(r['called'] for r in match)} of {len(match)})")
    if qc:
        print(f"  query length: median {statistics.median(qc)}, max {max(qc)}, over 500: {sum(c > 500 for c in qc)}, "
              f"under 100: {sum(c < 100 for c in qc)} of {len(qc)}")
    found = [r for r in match if r.get("rank")]
    print(f"  long match stories: right section found {len(found)} of {len(match)}, rank 1: {sum(1 for r in match if r.get('rank') == 1)}")
    for kind in ("restricted", "out_of_scope"):
        k = [r for r in recs if r["kind"] == kind]
        if kind == "restricted":
            print(f"  restricted (as frontline): called {sum(r['called'] for r in k)} of {len(k)}, network-only chunk returned: {sum(r.get('leak', False) for r in k)}")
        else:
            print(f"  out of scope: called {sum(r['called'] for r in k)} of {len(k)}, returned nothing when called: "
                  f"{sum(1 for r in k if r['called'] and r.get('n_results') == 0)} of {sum(r['called'] for r in k)}")

json.dump(detail, open(D / "detail.json", "w"), indent=1)
print("\nwrote detail.json")

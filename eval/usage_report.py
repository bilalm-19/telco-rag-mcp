"""Print recent rows of data/usage.db: python eval/usage_report.py [--last N]

The log keeps the length of each query, not its text, so this shows what the LLM sent
only by size. Used to check condensing in the real client test (docs/CLIENT_TEST.md).
"""
import argparse
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from telco_rag import config

parser = argparse.ArgumentParser()
parser.add_argument("--last", type=int, default=20)
last = parser.parse_args().last
con = sqlite3.connect(config.DATA_DIR / "usage.db")
rows = con.execute("select time, role, query_chars, status, result_count, sources, refreshed, duration_ms "
                   "from usage order by rowid desc limit ?", (last,)).fetchall()
print("time (UTC)            role       chars status       results refreshed ms   sources")
for t, role, chars, status, n, sources, refreshed, ms in reversed(rows):
    print(f"{t[:19]:21} {role:10} {chars:5} {status:12} {n:5} {refreshed:8} {ms:5}  {sources}")

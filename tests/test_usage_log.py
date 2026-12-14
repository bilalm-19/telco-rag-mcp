"""Usage log tests: columns, no query text, and a logging failure never raises."""
import sqlite3

from telco_rag.usage_log import open_log, record_call

COLUMNS = ["time", "role", "query_chars", "status", "result_count",
           "sources", "refreshed", "duration_ms", "error"]


def rows(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return [dict(r) for r in conn.execute("SELECT * FROM usage")]


def test_open_log_creates_the_table_with_the_planned_columns(tmp_path):
    path = tmp_path / "sub" / "usage.db"
    open_log(path)
    assert list(rows(path)) == []
    cols = [r[1] for r in sqlite3.connect(path).execute("PRAGMA table_info(usage)")]
    assert cols == COLUMNS


def test_record_call_stores_one_row_and_never_the_query_text(tmp_path):
    path = tmp_path / "usage.db"
    conn = open_log(path)
    query = "my secret account number 12345"
    record_call(conn, "frontline", len(query), "ok", 2, ["modem-lights", "slow-speeds"],
                refreshed=True, duration_ms=7)
    [row] = rows(path)
    assert row["role"] == "frontline" and row["query_chars"] == len(query)
    assert row["status"] == "ok" and row["result_count"] == 2
    assert row["sources"] == "modem-lights, slow-speeds"
    assert row["refreshed"] == 1 and row["duration_ms"] == 7 and row["error"] is None
    assert row["time"].endswith("+00:00")
    assert "secret" not in str(row.values()) and "12345" not in str(row.values())


def test_failed_call_keeps_a_short_error(tmp_path):
    path = tmp_path / "usage.db"
    record_call(open_log(path), "network", 5, "error", error="ValueError: boom")
    assert rows(path)[0]["error"] == "ValueError: boom"


def test_a_logging_failure_is_printed_to_stderr_not_raised(tmp_path, capsys):
    conn = open_log(tmp_path / "usage.db")
    conn.close()  # any insert now fails
    record_call(conn, "frontline", 5, "ok")
    captured = capsys.readouterr()
    assert "usage log failed" in captured.err and captured.out == ""

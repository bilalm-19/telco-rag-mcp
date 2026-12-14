"""Server tests: start-up, role filter, refresh, access lock, errors and the usage log.

handle_search has no MCP code, so these call it directly on a temp vault, access.yaml and data folder.
"""
import asyncio
import sqlite3

import pytest

from telco_rag import config, server
from telco_rag.retrieval import NOTHING_FOUND
from telco_rag.server import (LOCKED, NOTICE, UNAVAILABLE, DESCRIPTION, INSTRUCTIONS, StartError,
                              build_server, handle_search, load_role, start)

SECRET = ("Reset the optical node card in rack B7 only after the upstream power check "
          "and log the card serial in the maintenance sheet.")
MODEM = ("A solid red online light means no signal. Restart the modem, then check the cable.")
NEW_MODEM = ("A blinking purple online light means a firmware update. Wait ten minutes "
             "and do not unplug the modem.")
NOTES = {
    "modem": f"# Modem lights\n## Red light\n{MODEM}",
    "node": f"# Node work\n## Card reset\n{SECRET}",
}
ACCESS = {"modem": ["frontline", "network"], "node": ["network"]}


def write_access(paths, access):
    lines = [f"{name}: [{', '.join(roles)}]" for name, roles in access.items()]
    paths["access_file"].write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture
def paths(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    for name, text in NOTES.items():
        (vault / f"{name}.md").write_text(text, encoding="utf-8")
    paths = {"vault_dir": vault, "access_file": tmp_path / "access.yaml",
             "data_dir": tmp_path / "data"}
    write_access(paths, ACCESS)
    return paths


def log_rows(paths):
    conn = sqlite3.connect(paths["data_dir"] / "usage.db")
    conn.row_factory = sqlite3.Row
    return [dict(r) for r in conn.execute("SELECT * FROM usage")]


# --- start-up ---

@pytest.mark.parametrize("value", [None, "", "manager", "Frontline"])
def test_missing_or_unknown_role_refuses_to_start(monkeypatch, capsys, value):
    if value is None:
        monkeypatch.delenv("ROLE", raising=False)
    else:
        monkeypatch.setenv("ROLE", value)
    with pytest.raises(StartError):
        load_role()
    with pytest.raises(SystemExit) as exit_info:
        server.main()
    assert exit_info.value.code != 0
    out, err = capsys.readouterr()
    assert out == "" and "ROLE must be one of" in err


def test_known_role_is_read(monkeypatch):
    monkeypatch.setenv("ROLE", "network")
    assert load_role() == "network"


def test_start_runs_ingest_and_prints_nothing_to_stdout(paths, capsys):
    state = start("frontline", **paths)
    assert state["collection"].count() == 2 and not state["locked"]
    out, err = capsys.readouterr()
    assert out == "" and "rebuilt" in err  # the ingest report went to stderr


def test_failing_ingest_refuses_to_start(paths):
    (paths["vault_dir"] / "extra.md").write_text("# Extra\n## A\nText.", encoding="utf-8")
    with pytest.raises(StartError, match="extra"):
        start("frontline", **paths)


# --- the role filter ---

def test_frontline_never_gets_a_network_only_chunk_and_network_does(paths):
    frontline = handle_search(start("frontline", **paths), SECRET)
    assert "rack B7" not in frontline and "node.md" not in frontline
    network = handle_search(start("network", **paths), SECRET)
    assert "rack B7" in network and "File: node.md" in network


# --- question checks ---

def test_empty_and_overlong_questions_return_their_messages_and_are_logged(paths):
    state = start("frontline", **paths)
    assert handle_search(state, "   ") == "Please provide a question."
    assert handle_search(state, "x" * 501) == ("Question too long. Please ask in under "
                                               "500 characters.")
    rows = log_rows(paths)
    assert [(r["status"], r["query_chars"], r["result_count"]) for r in rows] == [
        ("rejected", 3, 0), ("rejected", 501, 0)]


# --- refresh after a content change ---

def test_content_change_is_served_with_the_notice_once(paths, capsys):
    state = start("frontline", **paths)
    capsys.readouterr()
    (paths["vault_dir"] / "modem.md").write_text(
        f"# Modem lights\n## Purple light\n{NEW_MODEM}", encoding="utf-8")
    first = handle_search(state, NEW_MODEM)
    assert first.startswith(NOTICE + "\n\n") and "blinking purple" in first
    second = handle_search(state, NEW_MODEM)
    assert NOTICE not in second and "blinking purple" in second
    assert "solid red" not in second
    assert capsys.readouterr().out == ""  # the refresh printed only to stderr
    assert [r["refreshed"] for r in log_rows(paths)] == [1, 0]


# --- access lock after a role change ---

@pytest.mark.parametrize("change", [
    {"modem": ["frontline", "network"], "node": ["frontline", "network"]},  # frontline gains
    {"modem": ["network"], "node": ["network"]},                             # frontline loses
])
def test_role_change_locks_every_later_search_until_restart(paths, change):
    state = start("frontline", **paths)
    write_access(paths, change)
    for query in [SECRET, MODEM, "anything at all", "", "x" * 600]:
        assert handle_search(state, query) == LOCKED
    write_access(paths, ACCESS)  # changing it back does not unlock
    assert handle_search(state, MODEM) == LOCKED
    assert {r["status"] for r in log_rows(paths)} == {"locked"}
    assert all(r["result_count"] == 0 and r["sources"] == "" for r in log_rows(paths))

    write_access(paths, change)
    restarted = start("frontline", **paths)  # a restart re-ingests with the new roles
    # Gain case: frontline now sees both notes. Loss case: it sees neither.
    gained = "frontline" in change["node"]
    assert ("rack B7" in handle_search(restarted, SECRET)) == gained
    assert ("solid red" in handle_search(restarted, MODEM)) == gained


def test_lock_message_names_no_role_and_no_note():
    for word in list(config.ROLES) + list(NOTES):
        assert word not in LOCKED.lower()


def test_role_change_is_not_re_ingested(paths):
    state = start("frontline", **paths)
    write_access(paths, {"modem": ["frontline", "network"], "node": ["frontline", "network"]})
    handle_search(state, SECRET)
    tags = state["collection"].get(where={"source": "node"}, include=["metadatas"])["metadatas"]
    assert all(m["role_frontline"] is False for m in tags)


# --- failures ---

def test_refresh_failure_returns_unavailable_and_logs_the_error(paths, capsys):
    state = start("frontline", **paths)
    (paths["vault_dir"] / "extra.md").write_text("# Extra\n## A\nText.", encoding="utf-8")
    assert handle_search(state, MODEM) == UNAVAILABLE
    [row] = log_rows(paths)
    assert row["status"] == "refresh_failed" and "extra" in row["error"]
    assert capsys.readouterr().out == ""


def test_unexpected_error_returns_unavailable_with_no_detail(paths, monkeypatch):
    state = start("frontline", **paths)

    def broken(*args, **kwargs):
        raise RuntimeError("C:/secret/path node.md role_network")

    monkeypatch.setattr(server, "search", broken)
    assert handle_search(state, MODEM) == UNAVAILABLE
    [row] = log_rows(paths)
    assert row["status"] == "error" and row["error"].startswith("RuntimeError: C:/secret")


# --- the usage log ---

def test_log_row_has_role_length_status_sources_and_no_query_text(paths):
    state = start("network", **paths)
    query = f"customer Jane Doe at 1 High Street: {SECRET}"
    handle_search(state, query)
    handle_search(state, "zebra migration patterns in the serengeti")
    ok, nothing = log_rows(paths)
    assert ok["role"] == "network" and ok["query_chars"] == len(query)
    assert ok["status"] == "ok" and ok["result_count"] >= 1 and ok["sources"] == "node"
    assert nothing["status"] == "no_results" and nothing["sources"] == ""
    assert all("Jane" not in str(r.values()) and "zebra" not in str(r.values())
               for r in (ok, nothing))


def test_no_results_text_is_the_nothing_found_message(paths):
    state = start("frontline", **paths)
    assert handle_search(state, "zebra migration patterns in the serengeti") == NOTHING_FOUND


# --- the tool definition ---

def tool_list(state):
    return asyncio.run(build_server(state).list_tools())


def test_description_names_no_role():
    for role in config.ROLES:
        assert role not in DESCRIPTION.lower()


def test_instructions_are_sent_and_name_no_role(paths):
    for role in config.ROLES:
        assert role not in INSTRUCTIONS.lower()
    assert build_server(start("frontline", **paths)).instructions == INSTRUCTIONS


def test_tool_has_one_query_input_and_no_role_input(paths):
    [tool] = tool_list(start("frontline", **paths))
    assert tool.name == "search_knowledge" and tool.description == DESCRIPTION
    schema = tool.input_schema
    assert list(schema["properties"]) == ["query"] and schema["required"] == ["query"]
    assert schema["properties"]["query"]["type"] == "string"
    # The limit is in the field text and enforced by handle_search, not by the schema.
    assert "maxLength" not in schema["properties"]["query"]
    assert str(config.MAX_QUERY_CHARS) in schema["properties"]["query"]["description"]


def test_tool_is_identical_for_both_roles(paths):
    frontline = tool_list(start("frontline", **paths))
    network = tool_list(start("network", **paths))
    assert [t.model_dump() for t in frontline] == [t.model_dump() for t in network]

"""Ingest tests. Each test uses its own temp vault, access.yaml and data folder."""
import shutil

import pytest

from telco_rag import config
from telco_rag.fingerprint import index_matches_files
from telco_rag.ingest import IngestError, ingest
from telco_rag.store import open_collection

NOTES = {
    "alpha": "# Alpha\n## One\nFirst section.\n## Two\nSecond section.\n## Three\nThird.",
    "beta": "# Beta\n## One\nOnly section.",
    "gamma": "# Gamma\n## One\nNetwork stuff.\n## Two\nMore network stuff.",
}
ACCESS = {"alpha": ["frontline", "network"], "beta": ["frontline", "network"],
          "gamma": ["network"]}


def write_access(tmp_path, access):
    lines = [f"{name}: [{', '.join(roles)}]" for name, roles in access.items()]
    (tmp_path / "access.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture
def setup(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    for name, text in NOTES.items():
        (vault / f"{name}.md").write_text(text, encoding="utf-8")
    write_access(tmp_path, ACCESS)
    paths = {"vault_dir": vault, "access_file": tmp_path / "access.yaml",
             "data_dir": tmp_path / "data"}
    return tmp_path, paths


def chunks_of(paths, name):
    return open_collection(paths["data_dir"]).get(where={"source": name},
                                                  include=["documents", "metadatas"])


def test_first_run_builds_every_note_with_counts_and_tags(setup):
    _, paths = setup
    summary = ingest(**paths)
    assert {n: c for n, (c, _) in summary["rebuilt"].items()} == {"alpha": 3, "beta": 1, "gamma": 2}
    assert open_collection(paths["data_dir"]).count() == 6
    for meta in chunks_of(paths, "gamma")["metadatas"]:
        assert meta["role_frontline"] is False and meta["role_network"] is True
    for meta in chunks_of(paths, "alpha")["metadatas"]:
        assert meta["role_frontline"] is True and meta["role_network"] is True
    meta = chunks_of(paths, "beta")["metadatas"][0]
    assert (meta["section"], meta["part"], meta["parts"], meta["repeat"]) == ("One", 1, 1, "")
    assert index_matches_files(open_collection(paths["data_dir"]),
                               paths["vault_dir"], paths["access_file"])


def test_second_run_changes_nothing_and_force_rebuilds_all(setup):
    _, paths = setup
    ingest(**paths)
    summary = ingest(**paths)
    assert summary["rebuilt"] == {} and summary["removed"] == []
    assert summary["unchanged"] == ["alpha", "beta", "gamma"]
    summary = ingest(force=True, **paths)
    assert sorted(summary["rebuilt"]) == ["alpha", "beta", "gamma"]
    assert open_collection(paths["data_dir"]).count() == 6  # no duplicates


def test_editing_one_note_rebuilds_only_that_note(setup):
    _, paths = setup
    ingest(**paths)
    (paths["vault_dir"] / "alpha.md").write_text("# Alpha\n## One\nRewritten.", encoding="utf-8")
    assert not index_matches_files(open_collection(paths["data_dir"]),
                                   paths["vault_dir"], paths["access_file"])
    summary = ingest(**paths)
    assert list(summary["rebuilt"]) == ["alpha"]
    assert chunks_of(paths, "alpha")["documents"] == ["Alpha > One\nRewritten."]  # old 3 gone
    assert open_collection(paths["data_dir"]).count() == 4


def test_changing_roles_rebuilds_only_that_note(setup):
    tmp_path, paths = setup
    ingest(**paths)
    write_access(tmp_path, {**ACCESS, "beta": ["network"]})
    summary = ingest(**paths)
    assert list(summary["rebuilt"]) == ["beta"]
    assert chunks_of(paths, "beta")["metadatas"][0]["role_frontline"] is False


def test_removing_a_note_deletes_its_chunks(setup):
    tmp_path, paths = setup
    ingest(**paths)
    (paths["vault_dir"] / "gamma.md").unlink()
    write_access(tmp_path, {k: v for k, v in ACCESS.items() if k != "gamma"})
    summary = ingest(**paths)
    assert summary["removed"] == ["gamma"] and summary["rebuilt"] == {}
    assert chunks_of(paths, "gamma")["ids"] == []


def test_changing_a_setting_rebuilds_every_note(setup, monkeypatch):
    _, paths = setup
    ingest(**paths)
    monkeypatch.setattr(config, "MAX_TOKENS", 253)
    summary = ingest(**paths)
    assert sorted(summary["rebuilt"]) == ["alpha", "beta", "gamma"]


def test_note_missing_from_access_stops_ingest(setup):
    _, paths = setup
    (paths["vault_dir"] / "delta.md").write_text("# Delta\n## One\nText.", encoding="utf-8")
    with pytest.raises(IngestError, match="'delta' has no entry"):
        ingest(**paths)


def test_access_entry_without_note_stops_ingest(setup):
    tmp_path, paths = setup
    write_access(tmp_path, {**ACCESS, "ghost": ["network"]})
    with pytest.raises(IngestError, match="'ghost'"):
        ingest(**paths)


def test_unknown_role_stops_ingest(setup):
    tmp_path, paths = setup
    write_access(tmp_path, {**ACCESS, "beta": ["frontline", "manager"]})
    with pytest.raises(IngestError, match="note 'beta': unknown role 'manager'"):
        ingest(**paths)


def test_stop_leaves_existing_index_untouched(setup):
    tmp_path, paths = setup
    ingest(**paths)
    write_access(tmp_path, {**ACCESS, "beta": ["manager"]})
    with pytest.raises(IngestError):
        ingest(**paths)
    assert open_collection(paths["data_dir"]).count() == 6


def test_real_notes_in_a_temp_copy(tmp_path):
    vault = tmp_path / "vault"
    shutil.copytree(config.VAULT_DIR, vault)
    shutil.copy(config.ACCESS_FILE, tmp_path / "access.yaml")
    summary = ingest(vault_dir=vault, access_file=tmp_path / "access.yaml",
                     data_dir=tmp_path / "data")
    assert len(summary["rebuilt"]) == 8
    # Every "##" section has a part 1; long sections add more parts.
    sections = sum(p.read_text(encoding="utf-8").count("\n## ") for p in vault.glob("*.md"))
    assert len(open_collection(tmp_path / "data").get(where={"part": 1})["ids"]) == sections
    network_only = {"outage-runbook", "line-diagnostics", "node-maintenance"}
    frontline = open_collection(tmp_path / "data").get(where={"role_frontline": True})
    assert not {m["source"] for m in frontline["metadatas"]} & network_only

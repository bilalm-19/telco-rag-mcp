from telco_rag import config, fingerprint
from telco_rag.fingerprint import compute_fingerprints


def make_vault(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "a.md").write_text("# A\n## One\nText a.", encoding="utf-8")
    (vault / "b.md").write_text("# B\n## One\nText b.", encoding="utf-8")
    access = tmp_path / "access.yaml"
    access.write_text("a: [frontline, network]\nb: [network]\n", encoding="utf-8")
    return vault, access


def test_one_stable_fingerprint_per_note(tmp_path):
    vault, access = make_vault(tmp_path)
    first = compute_fingerprints(vault, access)
    assert set(first) == {"a", "b"}
    assert first == compute_fingerprints(vault, access)


def test_note_edit_changes_only_that_note(tmp_path):
    vault, access = make_vault(tmp_path)
    before = compute_fingerprints(vault, access)
    (vault / "a.md").write_text("# A\n## One\nText a, edited.", encoding="utf-8")
    after = compute_fingerprints(vault, access)
    assert after["a"] != before["a"] and after["b"] == before["b"]


def test_roles_change_changes_only_that_note(tmp_path):
    vault, access = make_vault(tmp_path)
    before = compute_fingerprints(vault, access)
    access.write_text("a: [frontline, network]\nb: [frontline, network]\n", encoding="utf-8")
    after = compute_fingerprints(vault, access)
    assert after["a"] == before["a"] and after["b"] != before["b"]


def test_role_order_does_not_matter(tmp_path):
    vault, access = make_vault(tmp_path)
    before = compute_fingerprints(vault, access)
    access.write_text("a: [network, frontline]\nb: [network]\n", encoding="utf-8")
    assert compute_fingerprints(vault, access) == before


def test_settings_and_chunking_source_change_every_note(tmp_path, monkeypatch):
    vault, access = make_vault(tmp_path)
    before = compute_fingerprints(vault, access)
    for name, value in [("MAX_TOKENS", 200), ("MODEL_NAME", "other-model")]:
        with monkeypatch.context() as m:
            m.setattr(config, name, value)
            after = compute_fingerprints(vault, access)
            assert all(after[n] != before[n] for n in before)
    monkeypatch.setattr(fingerprint, "chunking_source", lambda: "changed rules")
    after = compute_fingerprints(vault, access)
    assert all(after[n] != before[n] for n in before)

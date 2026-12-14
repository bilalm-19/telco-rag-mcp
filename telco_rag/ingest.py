"""Build the search index from the notes: python -m telco_rag.ingest [--force]

Steps (docs/INGEST.md): read access.yaml, check every note has an entry,
fingerprint each note, then rebuild only new or changed notes and delete the
chunks of removed notes.
"""
import argparse
import sys
from pathlib import Path

import chromadb
import yaml
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

from telco_rag import config
from telco_rag.chunking import chunk_note
from telco_rag.fingerprint import compute_fingerprints, indexed_fingerprints


class IngestError(Exception):
    """Ingest stopped; the message names the note at fault."""


def open_collection(data_dir=None):
    """Open (or create) the Chroma collection with our model and cosine distance."""
    client = chromadb.PersistentClient(path=str(data_dir or config.DATA_DIR))
    return client.get_or_create_collection(
        config.COLLECTION,
        embedding_function=ONNXMiniLM_L6_V2(),
        configuration={"hnsw": {"space": "cosine"}},
    )


def load_access(access_file=None):
    """Read access.yaml as {note: [roles]}. Stop on an unknown role or a bad entry."""
    path = Path(access_file or config.ACCESS_FILE)
    access = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(access, dict):
        raise IngestError(f"{path.name} must map note names to lists of roles")
    for note, roles in access.items():
        if not isinstance(roles, list) or not roles:
            raise IngestError(f"note '{note}': access.yaml entry must be a non-empty list of roles")
        for role in roles:
            if role not in config.ROLES:
                raise IngestError(f"note '{note}': unknown role '{role}' in access.yaml "
                                  f"(known roles: {', '.join(config.ROLES)})")
    return access


def check_coverage(note_names, access):
    """Deny by default: every note needs an access.yaml entry, and every entry a note."""
    for name in sorted(set(note_names) - set(access)):
        raise IngestError(f"note '{name}' has no entry in access.yaml, so it cannot be indexed")
    for name in sorted(set(access) - set(note_names)):
        raise IngestError(f"access.yaml has an entry for '{name}' but there is no note {name}.md")


def plan_changes(fingerprints, collection, force=False):
    """Return (rebuild, remove, unchanged) lists of note names."""
    stored = indexed_fingerprints(collection)
    rebuild = sorted(n for n, fp in fingerprints.items() if force or stored.get(n) != {fp})
    remove = sorted(set(stored) - set(fingerprints))
    unchanged = sorted(set(fingerprints) - set(rebuild))
    return rebuild, remove, unchanged


def tag_roles(roles):
    """One true/false tag per known role, so the search can filter on it."""
    return {f"role_{role}": role in roles for role in config.ROLES}


def replace_note(collection, name, text, roles, fingerprint):
    """Delete a note's old chunks and add its new ones. Returns the chunk count."""
    try:
        chunks = chunk_note(name, text)  # chunk first, so a failure leaves the old chunks
    except ValueError as e:
        raise IngestError(str(e)) from e
    # Old chunks go first, so no old role tag or stale part can linger.
    collection.delete(where={"source": name})
    tags = tag_roles(roles)
    collection.add(
        ids=[f"{name}:{i}" for i in range(len(chunks))],
        documents=[c["text"] for c in chunks],
        metadatas=[{"source": name, "section": c["section"], "part": c["part"],
                    "parts": c["parts"], **tags, "note_fingerprint": fingerprint}
                   for c in chunks],
    )
    return len(chunks)


def remove_note(collection, name):
    """Delete all chunks of a note that no longer exists."""
    collection.delete(where={"source": name})


def report(summary, collection):
    """Print what this run did."""
    if not summary["rebuilt"] and not summary["removed"]:
        print(f"Index up to date: {len(summary['unchanged'])} notes, {collection.count()} chunks.")
        return
    for name, (count, roles) in summary["rebuilt"].items():
        print(f"rebuilt  {name:20} {count:3} chunks  roles: {', '.join(roles)}")
    for name in summary["removed"]:
        print(f"removed  {name}")
    print(f"{len(summary['rebuilt'])} rebuilt, {len(summary['removed'])} removed, "
          f"{len(summary['unchanged'])} unchanged. Index now holds {collection.count()} chunks.")


def ingest(force=False, vault_dir=None, access_file=None, data_dir=None):
    """Run the ingest steps. Returns a summary dict; raises IngestError if it stops."""
    vault_dir = Path(vault_dir or config.VAULT_DIR)
    access = load_access(access_file)
    notes = {p.stem: p for p in sorted(vault_dir.glob("*.md"))}
    check_coverage(notes, access)
    fingerprints = compute_fingerprints(vault_dir, access_file)

    collection = open_collection(data_dir)
    rebuild, remove, unchanged = plan_changes(fingerprints, collection, force)
    for name in remove:
        remove_note(collection, name)
    rebuilt = {}
    for name in rebuild:
        text = notes[name].read_text(encoding="utf-8")
        count = replace_note(collection, name, text, access[name], fingerprints[name])
        rebuilt[name] = (count, access[name])

    summary = {"rebuilt": rebuilt, "removed": remove, "unchanged": unchanged}
    report(summary, collection)
    return summary


def main():
    parser = argparse.ArgumentParser(description="Build the search index from vault/.")
    parser.add_argument("--force", action="store_true", help="rebuild every note")
    args = parser.parse_args()
    try:
        ingest(force=args.force)
    except IngestError as e:
        print(f"Ingest stopped: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

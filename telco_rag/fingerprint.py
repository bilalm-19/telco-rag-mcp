"""One fingerprint per note: a hash of everything that decides that note's chunks."""
import hashlib
import json
from pathlib import Path

import yaml

from telco_rag import chunking, config


def chunking_source():
    # read_text normalises line endings, so a CRLF checkout gives the same hash.
    return Path(chunking.__file__).read_text(encoding="utf-8")


def compute_fingerprints(vault_dir=None, access_file=None):
    """Return {note name: hash} for every note in the vault.

    A note's hash covers its text, its roles in access.yaml, the model name,
    MAX_TOKENS and the source of chunking.py, so any of these changing rebuilds it.
    """
    vault_dir = Path(vault_dir or config.VAULT_DIR)
    access_file = Path(access_file or config.ACCESS_FILE)
    access = yaml.safe_load(access_file.read_text(encoding="utf-8")) or {}
    shared = [config.MODEL_NAME, config.MAX_TOKENS, chunking_source()]
    prints = {}
    for path in sorted(vault_dir.glob("*.md")):
        roles = access.get(path.stem)
        roles = sorted(roles) if isinstance(roles, list) else roles
        payload = json.dumps([path.read_text(encoding="utf-8"), roles] + shared)
        prints[path.stem] = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return prints


def indexed_fingerprints(collection):
    """Return {note name: set of fingerprints} as stored on the chunks in Chroma."""
    found = {}
    for meta in collection.get(include=["metadatas"])["metadatas"]:
        found.setdefault(meta["source"], set()).add(meta["note_fingerprint"])
    return found


def index_matches_files(collection, vault_dir=None, access_file=None):
    """True if every note's chunks in the index carry its current fingerprint."""
    current = compute_fingerprints(vault_dir, access_file)
    stored = indexed_fingerprints(collection)
    return stored == {name: {fp} for name, fp in current.items()}

# Ingest plan

Status: planned, not yet written.

## What ingest is
- A script you run before anyone can search: `python -m telco_rag.ingest`.
- It reads the notes in `vault/`, cuts them into chunks, and builds the Chroma index in `data/`.
- The server searches that index. It reads the notes only to check the index is current and to refresh it.
- If nothing changed, it does nothing.

## When it runs

| Moment | What happens |
|---|---|
| Server starts | Ingest runs and rebuilds only changed notes. If it stops (for example, a note missing from `access.yaml`), the server does not start. |
| Every search | The server compares the fingerprints. If a note changed, it re-ingests the changed notes, reopens the index and then answers. If that ingest stops, the search is refused with the error. |
| By hand | `python -m telco_rag.ingest`, for the first build or `--force`. |

- After editing a note or `access.yaml`, nothing needs doing. The next question refreshes the index.
- Only the server's index refreshes. The chat history belongs to the chat app and cannot be cleared by us. After a refresh, the answer carries a notice: "Notes or access rules were updated. Start a new chat to clear earlier results."
- Questions are handled one at a time, and the refresh runs under a lock so two never overlap.
- No file watcher: the check on each question gives the same result without a background process.
## Overview

```
  python -m telco_rag.ingest     (runs automatically at server start; --force rebuilds every note)
        |
        v
  1. load_access()           [ingest.py]       read access.yaml -> {note: [roles]}
        |                                       role names checked against config.py
        v
  2. check_coverage()        [ingest.py]       notes in vault/ == notes in access.yaml?
        |                                       no -> STOP (deny by default)
        v
  3. compute_fingerprints()  [fingerprint.py]  one hash per note: its text + its roles
        |                                       + settings from config.py
        v
  4. plan_changes()          [ingest.py]       compare each note's fingerprint with the
        |                                       one stored in Chroma:
        |                                         same                        -> unchanged
        |                                         different, or not in Chroma -> rebuild
        |                                         in Chroma, not in vault/    -> remove
        |                                       nothing to do (and no --force) -> "up to date", EXIT
        v
  5. each removed note       [ingest.py]       delete its chunks from Chroma
        |
        v
  6. each new/changed note:
        delete its old chunks from Chroma
        chunk_note()         [chunking.py]     cut into chunks, counting tokens
        tag_roles()          [ingest.py]       role_frontline / role_network = true or false
        add chunks           [ingest.py]       Chroma embeds them and stores them,
        |                                       with the note's fingerprint
        v
  7. report()                [ingest.py]       per note: rebuilt or unchanged, chunks, roles
```
## Why per note, not per chunk
- A note's chunks depend on each other (part numbers, overlap, cut points), so one edit can change several.
- To find which chunks changed, the note must be re-chunked anyway.
- The only saving is re-embedding a few chunks: seconds.
- A note is what an author edits and what `access.yaml` controls, so it is the natural unit.

## Files
Everything is run by `ingest.py`. The other files hold the pieces it calls. In the diagram, the brackets show which file holds the code for a step.

| File | Holds | Called by |
|---|---|---|
| `telco_rag/ingest.py` | The script and its functions (below) | you (command), the server (at startup and on a stale search) |
| `telco_rag/config.py` | Settings only: folder paths, role names, collection name, model name, `MAX_TOKENS = 254` | `ingest.py`, `chunking.py`, `fingerprint.py`, the server |
| `telco_rag/fingerprint.py` | `compute_fingerprints()` and `index_matches_files()` | `ingest.py` (steps 3 and 4), the server (every search) |
| `telco_rag/chunking.py` | `chunk_note(name, text)` and its helpers. See `docs/CHUNKING.md` | `ingest.py` (step 6) |
| Chroma (library) | Stores chunks, embeds them, holds each note's fingerprint | `ingest.py` (steps 4, 5, 6), `retrieval.py` (searches) |
`ingest.py` functions:
- `load_access()`: reads `access.yaml`. Stops if a role name is not in `config.py`.
- `check_coverage()`: compares note files with `access.yaml` entries. Stops on any mismatch.
- `plan_changes(current, stored)`: returns the notes to build, the notes to remove, and the unchanged ones.
- `tag_roles(chunks, roles)`: adds `role_frontline` and `role_network` (true or false) to each chunk.
- `replace_note(collection, note, chunks)`: deletes the note's old chunks, adds the new ones.
- `remove_note(collection, note)`: deletes a removed note's chunks.
- `report(...)`: prints what was rebuilt, what was unchanged, chunk counts and roles per note.
- `ingest(force=False)`: runs the steps in order. Called by `main()`, by the server at startup, and by the server when a search finds a stale index.
- `main()`: reads `--force` and calls `ingest()`.

## Rebuild per note
- The unit of change is one note. Only new or changed notes are rebuilt, and a removed note's chunks are deleted.
- A note's old chunks are always deleted before its new ones are added, so a changed role tag cannot linger.
- Why not the whole index: it works, but rebuilds unchanged notes. Per note is a small step up and scales to a larger vault.

## The fingerprint
- One per note: a hash of that note's text, its entry in `access.yaml`, the model name, `MAX_TOKENS`, and the source of `chunking.py`.
- A change to a note's roles counts as a change to that note.
- A change to a global setting or to `chunking.py` changes every note's fingerprint, so every note is rebuilt.
- Stored on each of the note's chunks in Chroma.
- Ingest compares current fingerprints with the stored ones to decide what to rebuild.
- The server checks on every search with `index_matches_files()`. If a note is missing from the index, extra in the index, or has a different fingerprint, it re-ingests (see "When it runs").
- It is a content hash, not a timestamp, so copying files or switching git branches does not fool it.

## What is stored in Chroma
- One entry per chunk: text, 384 numbers (made by Chroma), source note, section heading, part number, the two role tags, and the note's fingerprint.
- Distance is cosine. The embedding model is `all-MiniLM-L6-v2`.
- Files live in `data/`, which is git-ignored.

## When ingest stops
- A note in `vault/` with no entry in `access.yaml`, or an entry with no note.
- A role in `access.yaml` that does not exist.
- A chunk over 254 tokens after splitting (a safety check, only fires on a bug).
- Every message names the note, so it can be fixed straight away.
- If it stops during a search refresh, that search is refused and the server keeps refusing until the problem is fixed.

## Tests
- A note missing from `access.yaml` stops ingest.
- Chunks from a network-only note have `role_frontline = false`.
- Chunk counts match the sections of each note.
- Editing one note rebuilds only that note.
- Changing one note's roles in `access.yaml` rebuilds only that note, with the new tags.
- Removing a note deletes its chunks.
- Changing a setting or `chunking.py` rebuilds every note.
- A second run with no changes rebuilds nothing. `--force` rebuilds all.
- Server start runs ingest, and does not start if ingest stops.
- A search after a note changes refreshes the index, answers from the new content, and adds the "start a new chat" notice.
- If that refresh stops, the search is refused with the error and is not answered from the old index.

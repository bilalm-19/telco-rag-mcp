# Ingest plan

Status: implemented in `telco_rag/`, tests in `tests/`.

## What ingest is
- It builds the search index from the notes.
- Reads `vault/`, cuts notes into chunks, stores them in Chroma (`data/`).
- Command: `python -m telco_rag.ingest`
- The server only searches the index.

## Steps

```
  python -m telco_rag.ingest
        |
  1. load_access()           ingest.py       read access.yaml
  2. check_coverage()        ingest.py       notes match access.yaml? no -> STOP
  3. compute_fingerprints()  fingerprint.py  one hash per note
  4. plan_changes()          ingest.py       each note: same / rebuild / remove
        |                                    nothing to do -> "up to date", EXIT
  5. remove notes            ingest.py       delete their chunks
  6. rebuild notes           ingest.py       for each note:
        |                    chunking.py       cut into chunks (first, so a failure keeps the old ones)
        |                    ingest.py         delete old chunks, tag roles
        |                    Chroma            embed and store
  7. report()                ingest.py       what was rebuilt
```

## Files
- `ingest.py` runs the steps. It calls the others:

```
  ingest.py
    |-- config.py        settings: paths, roles, model name, MAX_TOKENS = 254
    |-- fingerprint.py   compute_fingerprints()
    |-- chunking.py      chunk_note(name, text)
    |-- store.py         open_collection()
    `-- Chroma           delete, embed, store
```

- The server also calls:
  - `ingest()` at startup, and when a search finds a stale index.
  - `index_matches_files(collection)` (in `fingerprint.py`) on every search. It takes the open collection.
- `retrieval.py` opens the index with `store.py` and calls Chroma to search.
- `open_collection()` is still in `ingest.py` and moves to `store.py` when retrieval is built (see `docs/RETRIEVAL.md`).

## Functions in `ingest.py`
- `load_access()`: read `access.yaml`. Stop on an unknown role.
- `check_coverage()`: notes vs `access.yaml` entries. Stop on any mismatch.
- `plan_changes()`: which notes to rebuild, remove, or leave.
- `tag_roles()`: set `role_frontline` and `role_network` to true or false.
- `replace_note()`: chunk the note first, then delete its old chunks and add the new ones. If chunking fails, the old chunks stay.
- `remove_note()`: delete a removed note's chunks.
- `report()`: print what happened.
- `ingest(force=False)`: run the steps. Takes optional folder arguments, which the tests use. Raises `IngestError` if it stops.
- `main()`: read `--force`, call `ingest()`, print the message and exit 1 on `IngestError`.

## When it runs
- Server starts: runs ingest. If ingest stops, the server does not start.
- Every search: compares fingerprints.
  - If a note's roles changed in `access.yaml`: the server locks and refuses every search until it is restarted (docs/SERVER.md).
  - If only a note's content changed:
  - re-ingest the changed notes under a lock
  - reopen the index, then answer
  - add the notice: "Notes or access rules were updated. Start a new chat to clear earlier results."
  - if ingest stops, refuse the search with the error
- By hand: for the first build, or `--force`.
- No file watcher. The check on each search does the same job.
- Chat history belongs to the chat app. We cannot clear it.

## Rebuild per note
- Only new or changed notes are rebuilt. Removed notes lose their chunks.
- Old chunks are deleted before new ones are added, so no old role tag lingers.
- Why not per chunk:
  - A note's chunks depend on each other (part numbers, overlap, cut points).
  - The note must be re-chunked anyway to find what changed.
  - The saving is a few seconds of embedding.
  - A note is what an author edits and `access.yaml` controls.

## Fingerprint
- One per note. A hash of:
  - the note's text
  - its roles in `access.yaml`
  - the model name and `MAX_TOKENS`
  - the source of `chunking.py`
- A roles change counts as a note change.
- A settings or `chunking.py` change rebuilds every note.
- Stored on each of the note's chunks.
- A content hash, not a timestamp, so copying files or switching branches cannot fool it.

## What Chroma stores
- One entry per chunk:
  - text and its 384 numbers
  - source note, section, part and parts (for example 2 of 4)
  - `repeat`: the text copied from the previous part, used to join parts at search time (to be added with retrieval)
  - the two role tags
  - the note's fingerprint
- Cosine distance, model `all-MiniLM-L6-v2`.
- Files in `data/` (git-ignored).

## When ingest stops
- A note with no `access.yaml` entry, or an entry with no note.
- A role in `access.yaml` that does not exist.
- A chunk over 254 tokens (a safety check that only fires on a bug).
- Messages name the note.

## Tests
- A note missing from `access.yaml` stops ingest.
- A network-only note's chunks have `role_frontline = false`.
- Chunk counts match each note's sections.
- Editing one note rebuilds only that note.
- Changing a note's roles rebuilds only that note.
- Removing a note deletes its chunks.
- Changing a setting or `chunking.py` rebuilds every note.
- A second run with no changes rebuilds nothing. `--force` rebuilds all.
- Server start runs ingest, and does not start if ingest stops.
- A search after a note's content changes refreshes, answers from the new content, and adds the notice.
- A search after a note's roles change is refused, and so is every later search until restart.
- If the refresh stops, the search is refused.

# CLAUDE.md

## What this is
telco-rag-mcp: role-scoped search over support documents, served as an MCP tool.
A fictional ISP supplies the documents. All documents are fictional: no real
company names, branding, customer data or internal documents, and every figure
in them is invented.

Roles: `frontline` sees the general support notes. `network` sees those plus the
network-only notes.

Concepts used:
- RAG: retrieve relevant document chunks, then answer from them with citations.
- MCP: a standard protocol; this project is an MCP server exposing one tool.
- Least privilege: each role can only retrieve what it needs, enforced in code.
- Evaluation: a question set checks that the right documents come back per role.
- Usage logging: every tool call is recorded in SQLite.

## How it works
1. `telco_rag/ingest.py` reads `vault/*.md`, cuts each `##` section into chunks
   (split by tokens if too long), and stores them in Chroma with one `role_<name>`
   true/false tag per role. See `docs/INGEST.md` and `docs/CHUNKING.md`.
2. `telco_rag/server.py` is an MCP server with one tool, `search_knowledge(query)`.
3. The role comes from the `ROLE` env var set at server start. It is never a tool
   argument. The filter runs inside the Chroma query in `retrieval.py`.
4. Which roles see each note is set in `access.yaml`, not in the notes. A note with
   no entry is not indexed and ingest fails (deny by default).

## Structure
- `vault/`           Markdown notes, no role information inside
- `access.yaml`      note name -> roles allowed to see it (the only access policy)
- `telco_rag/`       config, store, chunking, fingerprint, ingest, retrieval, usage_log, server
- `eval/`            `questions.csv`, `run_eval.py`
- `tests/`           chunking, ingest and access-control tests
- `docs/DECISION_LOG.md`   append-only log of key decisions
- `docs/CHUNKING.md`       how notes are cut into chunks
- `docs/INGEST.md`         what ingest does, its files and functions
- `docs/RETRIEVAL.md`      how a question is answered from the index
- `docs/EVAL.md`           how retrieval is checked: questions, metrics, cutoff
- `docs/SERVER.md`         the MCP server: role, start-up, refresh, tool, usage log
- `docs/CLIENT_TEST.md`    how the real chat client test is run and recorded
- `README.md`, `AGENT_CARD.md`   written once results are verified
- `data/`            generated Chroma index and usage.db (git-ignored)

## Rules
- Role access is enforced in code, never in a prompt or tool description.
- Role is fixed at server start (env var), never a tool argument. Out-of-role chunks
  are filtered in the query, never returned or refused.
- Ingest rebuilds each changed note and stores a fingerprint per note. The server runs
  ingest at startup, and on a search whose fingerprints no longer match the notes and
  `access.yaml` it re-ingests before answering. If a note's roles changed, the server
  locks and refuses every search until restarted. If ingest stops, it refuses the search.
- Sign-in is out of scope: the client config (`ROLE=...`) stands in for it. The README
  must say so.
- Never invent results or numbers. Any figure in the README comes from a real run.
- Keep code small and readable. Prefer plain functions over abstractions.
- Comments are short and plain: say why, not what. One line where possible.
- Explain what each new piece does before moving on.
- Commit or push only when asked.

## Decision log
Append key decisions to `docs/DECISION_LOG.md`. Append only: never edit or delete
past entries. If a decision changes, add a new entry that refers to the old one.

Entry format:

    ## 2026-12-13 14:05 | Short title
    Decision: what we chose.
    Why: the reason and what we rejected.

Log decisions such as chunking strategy, embedding model, distance cutoff, role
design, and anything that changes results. Do not log routine edits.

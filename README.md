# telco-rag-mcp

**Ask a support question. Get an answer from the right notes, and only the notes your role may see.**

A search tool for support notes, offered by an **MCP server**. A chat assistant calls it and answers from the results, citing the file. The role is enforced **in code, inside the search**, not in a prompt. All documents are fictional and every figure in them is invented.

## How it works in one table

| | **You** | **Chat app (LLM)** | **Our MCP server** | **Chroma index** |
|---|---|---|---|---|
| **Out →** | ask a question | decides to search, writes a short query | checks it, applies your role | finds the nearest chunks, your role only |
| **Back ←** | read the answer | writes the answer, cites the files | drops weak matches, adds file names | returns the chunks |

- The **tool** (`search_knowledge`) comes from **our MCP server**, `telco_rag/server.py`. It is not built into the chat app. The app finds it when it starts the server, and the LLM decides when to use it.
- The **role** is a setting on the server (`ROLE`), never something the LLM or the question can choose.

## Terms
| Term | Meaning |
|---|---|
| **RAG** | Retrieve relevant note pieces first, then answer from them. Not from memory. |
| **MCP** | A standard way for a chat app to find and use outside tools. |
| **Chunk** | One section of a note, searched and returned on its own. |
| **Embedding** | A chunk's meaning as 384 numbers. Similar meaning, similar numbers. |
| **Distance** | How far apart two meanings are. 0 is identical. |
| **Chroma index** | A local database of chunks, their numbers and role tags. It finds the nearest ones fast. |

MCP is *how* the assistant reaches the notes. RAG is *what happens behind it*.

## Quick start
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m telco_rag.ingest          # build the index (downloads a 79 MB model once)
.\.venv\Scripts\python.exe -m pytest -q                 # 84 tests
.\.venv\Scripts\python.exe -m eval.run_eval --adopted   # retrieval check, exit 1 on an access violation
.\.venv\Scripts\python.exe eval\usage_report.py --last 20
```
Start a server: `$env:ROLE="frontline"; python -m telco_rag.server`. A chat app does this for you: [docs/SETUP.md](docs/SETUP.md).

## Project layout
```
telco-rag-mcp/
├── vault/            8 Markdown notes (no role info inside)
├── access.yaml       who sees which note: the ONLY access policy
├── telco_rag/
│   ├── chunking.py     cut notes into chunks
│   ├── ingest.py       build the index
│   ├── retrieval.py    search, cutoff, format results
│   ├── server.py       the MCP server and its one tool
│   └── config, store, fingerprint, usage_log
├── eval/             questions, runner, saved results
├── tests/            84 tests
└── docs/             one page per topic
```
Deeper detail: [CHUNKING](docs/CHUNKING.md) · [INGEST](docs/INGEST.md) · [RETRIEVAL](docs/RETRIEVAL.md) · [SERVER](docs/SERVER.md) · [EVAL](docs/EVAL.md) · [SETUP](docs/SETUP.md) · [SECURITY](docs/SECURITY.md) · [DECISION_LOG](docs/DECISION_LOG.md)

## Chunks: why, and how
```
 notes ──▶ cut into chunks ──▶ embed (384 numbers each) ──▶ Chroma index
 + access.yaml (roles)                                       text + numbers + role tags
```
| Why not search whole notes? | Chunks fix it |
|---|---|
| The model reads only 256 tokens and ignores the rest | Chunks stay under **254 tokens** |
| A note mixes topics, which blurs its numbers | One section is one topic |
| A whole note buries the answer for the LLM | Only the matching section is sent |
| Citations are vague | Each result is `Note > Section` plus the file |

- Each `##` section is one chunk; a longer one is split at paragraphs, then sentences. **8 notes make 74 chunks.**
- Search matches **meaning**, not exact words, so typos and rewordings still work. Model: `all-MiniLM-L6-v2`, local.
- Each note has a fingerprint, so ingest rebuilds only notes that changed.

## The cutoff rule
Something is always "nearest", even when the notes have no answer. The cutoff decides what to return.

| Rule | Value |
|---|---|
| Keep if distance is | **≤ 0.75** (the ceiling) |
| and within | **0.15 of the best chunk** (the window) |
| at most | **8** results |
| If nothing passes | "No relevant notes found." |

Real example, "How do I factory reset the router?": best chunk 0.256, so the window ends at 0.406. Seven chunks (0.256 to 0.400) are kept and "Changing the Wi-Fi name or password" (0.500) is dropped. "Best pizza topping" scored 0.853, so nothing is returned.

**Limit:** one number can't tell "no answer" from "weak answer". "Reset my Netflix password" scored 0.441 and still returns chunks.

## Long questions
- The **server can't shorten** a question (it has no LLM). The **LLM condenses it when it writes the query**, because the tool description says to: key terms only, no names or account numbers.
- The server **refuses queries over 500 characters** with a clear message.
- Tested with three Claude models, 3 runs, 16 long stories: **126 queries, all under 156 characters.** Right section found **106 of 108**, ranked first 59. Raw long text: found 11 of 12, first 6. Hand-written short: found 11, first 10. (Subagents, not a real chat app.)

## How roles work
There are **two copies of the server running**, one per role. Each is started with its own `ROLE` setting and can only ever return that role's notes.

```
 chat app config                     what runs                    what it can search
 ───────────────                     ─────────                    ──────────────────
 support-frontline  (ROLE=frontline) ──▶ server process A  ──▶  5 general notes
 support-network    (ROLE=network)   ──▶ server process B  ──▶  those 5 + 3 network-only notes
```
- **The connector switch only picks which server the chat talks to.** On = the chat can use that server. It is not a permission check by itself.
- **The guarantee is in the server.** Process A filters the search to frontline chunks, so it cannot return network-only text, whatever the question says.
- **So who gets which role?** Whoever has that server's entry switched on. Here you switch it yourself, so this is a **demo of the design, not sign-in**. In real use each person would only have their own role's entry installed, or sign-in would choose it.

## Roles and the server
| Role | Searchable notes |
|---|---|
| `frontline` | 5 general notes |
| `network` | those 5 plus outage runbook, line diagnostics, node maintenance |

| Situation | Server does |
|---|---|
| Normal search | Returns results, logs the call |
| Query empty or over 500 characters | Refuses with a message |
| A note's text changed | Re-ingests, adds "start a new chat" notice |
| **A note's roles changed** | **Locks until restarted**, even if the file is changed back |
| Ingest fails, unexpected error | "Search is temporarily unavailable." |

- `access.yaml` is the only access policy. A note with no entry is **not indexed** (deny by default).
- The usage log (`data/usage.db`) records role, query **length**, status and notes returned. **Never the query text.**

## Connect a chat app and make it search
**1. Add one server entry per role** (Claude Desktop: Settings, Developer, Edit Config). Each entry starts our server with its own role:
```json
"support-frontline": {
  "command": "C:/path/to/project/.venv/Scripts/python.exe",
  "args": ["-m", "telco_rag.server"],
  "env": { "ROLE": "frontline", "PYTHONPATH": "C:/path/to/project" }
}
```
Add a second entry named `support-network` with `"ROLE": "network"`. Restart the app fully.

**2. In each chat, switch on only that role's server**, and turn on "always load tools".

**3. Add this to your preferences** (Settings, Profile), so the LLM searches instead of answering from memory:
> For any question about supporting a customer, such as troubleshooting, equipment, billing or procedures, search the support knowledge base before answering, even when the question seems simple or you think you know the answer. Answer only from the results and cite the note title and file name. If no relevant notes are found, say so plainly and do not guess.

**Why step 3 is needed:** the LLM can read instructions from three places.
| Text the LLM sees | From | Reaches it? |
|---|---|---|
| Tool description | the server | Yes, but only *after* it decides to search |
| Server instructions | the server | **Not in the Claude Desktop chat tested** |
| Preference text | you, in the chat app | **Yes. This worked** |

Real test (Claude Desktop, model Claude Sonnet 5.5): with the preference text, **8 of 8** support questions searched, files cited on 7 of 7 answers, **0** restricted chunks to frontline; 2 of 8 answers were incomplete (a relevant chunk wasn't returned). One run each. [Table](eval/results/client_test.md) · [Full setup and quirks](docs/SETUP.md)

## Security and limits
| | |
|---|---|
| **Enforced in code** | Role from `ROLE` at start · no role input on the tool · role filter inside the Chroma query · lock on role change · fixed error messages · query text never logged |
| **No sign-in** | `ROLE` in the config stands in for it. Anyone who can edit it or switch on the other server gets that role. |
| **Editors control content** | Whoever can edit `vault/` or `access.yaml` controls what is served. |
| **LLM can skip the tool** | Answers are checked by hand, not scored. |
| **Small samples** | One run per chat question. Counts, not percentages. |

## Results
Retrieval only (no LLM), from `eval/results/`. The runner checks each result's file against `access.yaml` itself, and runs every question twice.

| Set | Result |
|---|---|
| 40 questions | answer found **30 of 30**, ranked first 23 |
| 15 unseen questions | plain 7 of 7 first, typo 2 of 2, paraphrase 2 of 2 |
| 28 long-story questions | long found 11 of 12; condensed 11 of 12 (first 10) |
| Restricted (frontline asks network topics) | clean 5 of 5, 2 of 2, 2 of 2 |
| Out of scope | nothing returned for 4 of 5, 1 of 2, 2 of 2 |
| Access violations | **0** in every run |

**Not built:** sign-in, web UI, hybrid (keyword + meaning) search. Reasons: [DECISION_LOG](docs/DECISION_LOG.md).

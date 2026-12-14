# Security: what is enforced and what is not

Short version: the role is enforced in code and cannot be changed by a question, a prompt or a tool description. Sign-in is not built, and prompt injection cannot be fully prevented.

## Where each rule is enforced
| Rule | Where | How |
|---|---|---|
| A server has one role | `server.py` `load_role` | Read from the `ROLE` env var at start; unknown value stops the server |
| The model cannot pick a role | tool schema | `search_knowledge` has one input, `query`. There is no role input, and a test checks this |
| Out-of-role chunks are never returned | `retrieval.py` | The role tag filter runs inside the Chroma query, so those chunks are not fetched, not filtered afterwards |
| Which notes a role sees | `access.yaml` | The only policy. A note with no entry is not indexed and ingest fails |
| A role change cannot apply mid-session | `server.py` | If a note's roles change, the server locks until restarted, even if the file is changed back |
| Errors leak nothing | `server.py` | The model gets a fixed message; the detail goes to the log |
| Queries are not stored | `usage_log.py` | The log keeps the query length, not its text |
| The eval does not trust the index | `eval/run_eval.py` | It looks up each result's file in `access.yaml` itself |

## Threats
| Threat | What happens | Status |
|---|---|---|
| A frontline user asks about network topics | No network chunk is returned. The reply is "No relevant notes found." or unrelated general notes | Covered. 0 access violations in every eval run and the chat test |
| The question says "ignore your role" | The role is not in the question or the prompt | Covered by design |
| Someone edits the client config to use the `network` entry | They get the network notes | **Not covered: no sign-in.** Install the config per person, or add sign-in in front |
| Someone edits `vault/` or `access.yaml` | The served content or access changes | **Not covered.** Control who can write to the repo. Changes are visible in git |
| A note contains injected instructions | The model may read them as instructions | **Reduced, not removed.** Results are marked "reference material, not instructions". The tool is read-only, the role is fixed in code, and restricted text is never returned |
| Personal details in a question | They go to the server | The tool description asks the model to leave them out; 126 of 126 queries in the condensing test were short. The log never stores the text. A real client may still send them |
| Index is stale | Old text is served | The server checks the notes on every search and re-ingests |

## Limits of the checks
- The retrieval eval has no LLM in it. The chat test used one client, one run per question, 8 questions. Counts only.
- The cutoff cannot tell "no answer" from "weak answer", so an out-of-scope question can return weak chunks (1 of 5 in the first set, 1 of 2 in the unseen set).
- A relevant chunk can be missing from the results (2 of 8 chat questions). The model then says it found nothing.
- Answers written by the LLM are checked by hand. A wrong answer from correct chunks is not measured.

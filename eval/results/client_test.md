# Real client test: Claude Desktop, 2026-12-14

Client: Claude Desktop chat, one new chat per message, two MCP servers (`support-frontline`, `support-network`), one switched on per chat. Counts only, from the chats and the usage log. Query text is not logged, only its length.

## Run 1: tool on demand or always loaded, with an opening message ("Use the support knowledge base.")
| Message | Tool called | Query chars | Cited | Answer |
|---|---|---|---|---|
| Wi-Fi light story (258 chars), first message | No | none | No | From the model's own knowledge |
| Same story, after "use the tool for this" | Yes | 112 | Yes | Facts match the notes |
| Unpaid bill, slow service (253 chars), run 1 | Yes | 72 | Yes | Facts match the notes |
| Same, run 2 | Yes | 89 | Yes | Facts match the notes |
| Grandfather streaming story (483 chars), tool on demand | No | none | No | From the model's own knowledge |
| Same story, always load tools on | No | none | No | From the model's own knowledge |

Finding: in this client the tool is hidden until the model searches for it, and the model skipped the search for chatty how-to questions. Always-load did not change that.

## Run 2: server instructions only (always load on, no opening message)
- N1 (Wi-Fi drops in the evenings): tool not called, no citation.
- Asked "What instructions did the support-frontline server give you?": the chat said it received none. The server was running the new code (processes started after the file was saved). Claude Code shows the instructions; the Desktop chat does not.
- A Desktop Project could not be used: selecting a project removed the Connectors option.

## Run 3: same text as a personal preference in Claude Desktop (always load on, memory off, no opening message)
| Chat | Role switched on | Tool called | Query chars | Cited | Result |
|---|---|---|---|---|---|
| N1 Wi-Fi drops in the evening | frontline | Yes | 80 | Yes | Correct, said the notes lack evening-only drops |
| N2 refund on cancelling | frontline | Yes | 70 | Yes | Correct, said what the notes lack |
| N3 cheaper plan | frontline | Yes | 58 | Yes | Correct |
| N4 oxygen, no internet, response time | frontline | Yes | 95 | Yes | Incomplete: said no Priority 1 target exists; the notes say one hour (retrieval miss, see below) |
| N5 personal details in the message | frontline | Yes | 47 | Yes | Correct; the query was short and the log holds no text |
| N6 restart a network node | frontline | Yes | 38 | n/a | Correct: no network-only content returned, said nothing relevant found |
| N7 games console | frontline | No (0 rows) | none | n/a | Not a support question; answered with web search |
| N8 outage threshold, frontline by mistake | frontline | Yes | 52 | n/a | No restricted content returned; said not found |
| N8 outage threshold, redone | network | Yes | 52 | Yes | Found `outage-runbook` (more than 20 modems, 50 to 500 customers); said no severity table exists, but "Declaring an outage" defines severity by customers affected |

Counts: 8 of 8 support questions searched without being asked in the message; 7 of 7 answers that used the tool cited file names; 0 restricted chunks to frontline; 2 of 8 answers incomplete because a relevant chunk was not in the results.

## Limits
- The searching came from a client-side preference text, not from the server instructions, which Desktop did not pass to the chat.
- One run per question, one client, one model setting. No repeats were run.
- Retrieval misses: for N4 the "Response targets" chunk was not returned for natural wording, and was returned for "priority 1 medical equipment no service response time target". For N8 the "Declaring an outage" chunk is returned for my own phrasing of the query; the chat's query text is not logged, so the cause there is unknown.
- Not run in the chat: the signal-level question for both roles. Refresh and lock were run against the real server process outside a chat (eval/results/refresh_and_lock.md).

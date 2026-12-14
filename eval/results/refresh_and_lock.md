# Refresh and lock, 2026-12-14

Run against the real server process (`python -m telco_rag.server`) through the MCP client library, on a temporary copy of the project, so the real notes and `access.yaml` were not touched. Frontline role. The test question was about the late payment fee. Not run in a chat client.

## Refresh after a note edit
| Step | Reply | Fee in reply | Log row |
|---|---|---|---|
| Before the edit | Search results from `billing-faq.md` | $10 | ok, refreshed 0 |
| After changing the note to a $12 fee | Starts with "Notes or access rules were updated. Start a new chat to clear earlier results." | $12 | ok, refreshed 1 |
| Second search after the edit | Search results, no notice | $12 | ok, refreshed 0 |

## Lock after a role change
| Step | Reply | Log row |
|---|---|---|
| Before the change | Search results from `billing-faq.md` | ok |
| After removing frontline from `billing-faq` in `access.yaml` | "Access rules were updated. Restart the server to continue." | locked |
| A different question | Same message | locked |
| After putting `access.yaml` back | Same message (stays locked) | locked |
| Restart as frontline, `billing-faq` network-only | "No relevant notes found." | no_results |
| Restart as network, same file | Search results from `billing-faq.md` | ok |

Result: all steps behaved as planned in `docs/SERVER.md`. 9 log rows: 4 ok for frontline before the lock, 3 locked, 1 no_results, 1 network ok. One run, one note, one role change.

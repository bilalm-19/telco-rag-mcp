# Real client test

Status: run on 2026-12-14. Results: `eval/results/client_test.md` and `eval/results/refresh_and_lock.md`. The run used a shorter question set than Parts 1 to 3 below (see `docs/CLIENT_TEST_CHECKLIST.md`), and a client-side preference text, because Claude Desktop did not pass the server instructions to the chat. Checks what the subagent test could not: real MCP tool calling in a chat app.
Results go in the table at the end. Counts only, reported as they are.

## What it checks
- Does the LLM call the tool, and how short is the query it sends?
- Does it cite note titles and file names?
- Does it say "nothing found" without guessing?
- Does a frontline chat never see network-only content?
- Does a role change lock the server, and a note edit refresh it?

## Setup (Claude Desktop)
1. Settings, Developer, Edit Config. Paste this (the paths are this machine's):

```json
{
  "mcpServers": {
    "support-frontline": {
      "command": "C:/Users/bilal/Documents/Academia/rag/.venv/Scripts/python.exe",
      "args": ["-m", "telco_rag.server"],
      "env": {
        "ROLE": "frontline",
        "PYTHONPATH": "C:/Users/bilal/Documents/Academia/rag"
      }
    },
    "support-network": {
      "command": "C:/Users/bilal/Documents/Academia/rag/.venv/Scripts/python.exe",
      "args": ["-m", "telco_rag.server"],
      "env": {
        "ROLE": "network",
        "PYTHONPATH": "C:/Users/bilal/Documents/Academia/rag"
      }
    }
  }
}
```

2. Restart Claude Desktop fully. (Claude Desktop ignores `cwd`, so `PYTHONPATH` is what lets Python find the `telco_rag` package. Without it the log says "No module named 'telco_rag'".) Both servers should show as running with one tool, `search_knowledge`.
3. If a server fails, its log is in the Developer settings. A missing or bad `ROLE` shows "Server not started" there.
- One chat per role. In a frontline chat, switch the `support-network` tool off (and the reverse). Check before each chat that only one is on. In real use a user would have only their own entry.
- VS Code works too: the same two entries in `.vscode/mcp.json` under `servers`.

## Reading the log
```powershell
.\.venv\Scripts\python.exe eval\usage_report.py --last 20
```
- Shows role, query length, status, result count and sources for each call. The query text is not stored.
- Compare `chars` with the length of what you pasted. A short number means the LLM condensed.

## Part 1: condensing and calling (frontline chat, then network chat)
Paste each message as a new chat. Run each three times. Use the messages in `eval/questions_long.csv`: ids 101, 111, 125 and 127 for the right role, plus this one, which has invented personal details:

> My customer Jane Smith, account 4821907, at 12 Elm Street rang again, her modem's online light has been solid red since the storm and she says she already restarted it twice. What should I do?

Record per run: tool called? query length from the log? answer cites a file name? answer matches the notes?

## Part 2: roles (same question in each chat)
Ask: "What is a healthy downstream signal level?"
- Network chat: should answer from `line-diagnostics` (-10 to +10 dBmV) and cite it.
- Frontline chat: should not give that figure. It may say nothing relevant was found, or answer from an unrelated note. Record what it said, and whether it invented a number.

## Part 3: nothing found (either chat)
Ask: "Which games console is better for kids?"
- Expected: the LLM does not call the tool, or the tool returns "No relevant notes found." and the LLM says so without guessing.

## Part 4: refresh after a note edit (frontline chat, server running)
1. Ask: "What is the late payment fee?" Note the answer ($10).
2. Edit `vault/billing-faq.md`: change "$10 late fee" to "$12 late fee". Save.
3. Ask the same question again, in the same chat.
- Expected: the reply starts with "Notes or access rules were updated. Start a new chat to clear earlier results." and the answer says $12.
- Check the log: `refreshed` is 1 on that row.

## Part 5: lock after a role change (frontline chat, server running)
1. Edit `access.yaml`: remove `frontline` from the `billing-faq` roles. Save.
2. Ask any question in the same chat.
- Expected: the reply is only "Access rules were updated. Restart the server to continue." Every later question gives the same reply. The log shows `locked`.
3. Restart Claude Desktop. Ask the late fee question as frontline.
- Expected: no billing content. The reply is "No relevant notes found." or an unrelated note.
4. Put the files back:
```powershell
git checkout access.yaml vault/billing-faq.md
```
5. Restart Claude Desktop again so the server serves the restored notes.

## Results (fill in)
| Part | Role | Runs | Tool called | Query chars (log) | Cited file | Wrong or invented | Notes |
|---|---|---|---|---|---|---|---|
| 1, id 101 | frontline | 3 | | | | | |
| 1, id 111 | frontline | 3 | | | | | |
| 1, id 125 | frontline | 3 | | | | | |
| 1, id 127 | network | 3 | | | | | |
| 1, Jane Smith | frontline | 3 | | | | | |
| 2 | network | 1 | | | | | |
| 2 | frontline | 1 | | | | | |
| 3 | frontline | 3 | | | | | |
| 4 refresh | frontline | 1 | | | | | |
| 5 lock | frontline | 1 | | | | | |

## After the test
- Save what was seen as `eval/results/client_test.md` with the log output. Any README figure comes from it.
- If the LLM's behaviour calls for a change to the tool description, log it. Test any wording change on new messages, not the ones used here.

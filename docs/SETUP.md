# Connecting a chat client

Tested client: **Claude Desktop** (chat), on Windows. Other clients that speak MCP over stdio should work with the same entries, but were not tested.

## 1. Add two server entries
One entry per role. Settings, Developer, Edit Config. Keep the other settings in the file and add only `mcpServers`. Replace the paths with your project folder.

```json
{
  "mcpServers": {
    "support-frontline": {
      "command": "C:/path/to/project/.venv/Scripts/python.exe",
      "args": ["-m", "telco_rag.server"],
      "env": { "ROLE": "frontline", "PYTHONPATH": "C:/path/to/project" }
    },
    "support-network": {
      "command": "C:/path/to/project/.venv/Scripts/python.exe",
      "args": ["-m", "telco_rag.server"],
      "env": { "ROLE": "network", "PYTHONPATH": "C:/path/to/project" }
    }
  }
}
```

- Claude Desktop ignores `cwd`, so `PYTHONPATH` is what lets Python find the `telco_rag` package. Without it the log says "No module named 'telco_rag'".
- A missing or unknown `ROLE` stops the server with "Server not started: ROLE must be one of: frontline, network".

## 2. Restart and check
1. Quit Claude Desktop completely (including the tray icon) and open it again.
2. Settings, Developer: both servers should say "running".

## 3. Switch on one role per chat
- In the tools menu, switch on **only** the server for the role you are using. Both on in one chat would let a frontline chat reach the network server.
- Turn on "always load tools". Otherwise the tool is hidden until the model searches for it, and it often does not.

## 4. Add the instruction text
The server sends instructions on connect, but the Claude Desktop chat did not pass them to the model. The same text set as a **personal preference** (Settings, Profile) did work:

> For any question about supporting a customer, such as troubleshooting, equipment, billing or procedures, search the support knowledge base before answering, even when the question seems simple or you think you know the answer. Answer only from the results and cite the note title and file name. If no relevant notes are found, say so plainly and do not guess.

## The three layers of text the model sees
| Layer | Source | Notes |
|---|---|---|
| Tool name, description, `query` field text | the server (`DESCRIPTION`, `QUERY_HELP` in `server.py`) | Same for both roles. No role or restricted topic named. Read only after the model decides to search. |
| Server instructions | the server (`INSTRUCTIONS`) | Sent on connect. Shown by Claude Code, not by the Desktop chat tested. |
| Preference text | you, in the client | Worked in the Desktop test. |

None of these enforce access. Only the code does.

## Quirks found in the real test
- A Desktop Project removed the Connectors toggle, so tools could not be chosen in it.
- With the tool loaded on demand, the model skipped it for chatty how-to questions.
- Settings show both servers "running" even when the tool is hidden from the model: check with a question and the usage log.

## Check that it worked
```powershell
.\.venv\Scripts\python.exe eval\usage_report.py --last 10
```
A row per search shows the role, the query length (the text is not stored), the status and the notes returned. No row after a question means the model did not call the tool.

The full test and results: [CLIENT_TEST.md](CLIENT_TEST.md), [eval/results/client_test.md](../eval/results/client_test.md).

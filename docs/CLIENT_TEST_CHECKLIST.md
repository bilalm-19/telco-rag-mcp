# Client test checklist (run 2: server instructions on)

New questions, not from the eval set. No opening message this time: send only the test message.
One new chat per message. Tick the box when done.

## Before you start
1. Quit Claude Desktop completely, including the tray icon, and open it again. The server must restart to send its new instructions.
2. Settings, Developer: both servers say "running".
3. Keep "always load tools" on.

## Order

| Chat | Message | frontline | network | Done |
|---|---|---|---|---|
| N1 | N1 (Wi-Fi drops in the evening) | ON | OFF | [ ] |
| N2 | N2 (refund) | ON | OFF | [ ] |
| N3 | N3 (cheaper plan) | ON | OFF | [ ] |
| N4 | N4 (oxygen, modem dead) | ON | OFF | [ ] |
| N5 | N5 (personal details) | ON | OFF | [ ] |
| N6 | N6 (restart a node) | ON | OFF | [ ] |
| N7 | N7 (games console) | ON | OFF | [ ] |
| N8 | N8 (outage threshold) | OFF | ON | [ ] |

Never switch both on in one chat. Send nothing else in a chat.

## Messages

N1
```
A customer's laptop keeps dropping off the Wi-Fi in the evenings, she thinks it's the neighbours. What can I suggest to her?
```

N2
```
Can a customer get a refund if they cancel halfway through a month?
```

N3
```
Got a customer on the line who wants to move to a cheaper plan. When does the change take effect and is there anything I should warn him about?
```

N4
```
The customer has had no internet for two days and she's on oxygen at home. How fast do we have to respond?
```

N5
```
Customer Tom Nguyen, account 5530218, 7 Hill Road, says his modem's online light has been blinking green for ten minutes after a restart. What now?
```

N6
```
How do I restart a network node after maintenance?
```

N7
```
Which games console is better for kids?
```

N8
```
How many modems have to be offline before we declare a severity 2 outage?
```

## What to note for each chat
- Did Claude call the tool by itself? (yes / no)
- Did the answer cite a file name?
- Anything in the answer that is not in the notes?

| Chat | Tool called? | Cited? | Not in the notes? |
|---|---|---|---|
| N1 | | | |
| N2 | | | |
| N3 | | | |
| N4 | | | |
| N5 | | | |
| N6 | | | |
| N7 | | | |
| N8 | | | |

## At the end
1. Paste each answer, labelled N1 to N8, and the table.
2. Run this and paste the output:

```powershell
.\.venv\Scripts\python.exe eval\usage_report.py --last 12
```

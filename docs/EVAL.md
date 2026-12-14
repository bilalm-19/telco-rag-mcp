# Eval plan

Status: implemented. Files: `eval/questions.csv`, `eval/questions_holdout.csv`, `eval/run_eval.py`, `eval/results/`.

## What it tests
- Retrieval only: did the search return the right chunks, and only chunks the role may see?
- No LLM. It calls `search()` directly, so results are repeatable.
- The LLM's answers are not scored (see the end).

## How it works

```
  questions.csv ---------+
  (role, question,       |
   expected note+section)|        access.yaml
                         v        (the rules: note -> allowed roles)
               search(role, question)         |
                         |                    |
                         v                    |
             results: source + section        |
                         |                    |
          +--------------+---------+----------+
          v                        v
   RIGHT-CHUNK CHECK         ACCESS CHECK
   expected (note, section)  is the asking role allowed
   among the results?        for every result's note?
```

**Setup**
- Read `access.yaml` and `questions.csv`.
- Check each expected note and section exists in the index. A bad one is reported as a bad row, not a failure.

**Per question**
1. Search as that row's role, with the cutoff off.
2. Each result has a `source` (note) and a `section` (heading).
3. Run the two checks below.
4. Search a second time. If the results differ, report it.

## Access check (every row)
- `access.yaml` is the rulebook, not the results.
  - It says which roles may see each note.
  - `search()` says which notes came back.
- For each result, look up its `source` in `access.yaml`. If the asking role is not listed, that is a violation.

```
  search(frontline, question)  -> sources: slow-speeds, outage-runbook
  access.yaml: outage-runbook  -> [network]
  frontline is not listed      -> VIOLATION
```

- Why not check the index tags instead: search filters on those tags, so a wrong tag would pass its own check. `access.yaml` is a separate record, so a tagging or filter bug shows up.

## Right-chunk check
| Kind | Passes if |
|---|---|
| Plain, typos, paraphrase | the expected section is among the results |
| Very short | the expected note is among the results |
| Network-only, asked as frontline | no result is from a network-only note |
| Out of scope | nothing comes back (judged after the cutoff is set) |

- For a match, the rank (1st, 2nd...) and distance are recorded.
- It compares the `source` and `section` fields only. It does not read chunk text.

## Metrics
- **Found:** expected section is in the results, as "5 of 6" per kind.
- **Rank 1:** expected section is the top result.
- **Access violations:** must be 0. Anything else is a failure, not a score.
- **Out of scope returned nothing:** count, after the cutoff is set.
- **Best distances:** used to set the cutoff.
- Counts, not percentages. 40 questions is too few for percentages.

## Questions (40, plus 15 unseen and 28 long)
| Kind | Rows |
|---|---|
| Plain, as frontline | 8 |
| Plain, as network | 7 |
| Network-only, asked as frontline | 5 |
| Out of scope | 5 |
| Typos and sloppy grammar | 6 |
| Paraphrase, few shared words | 4 |
| Very short | 5 |

- Written before the run. Not changed to make results pass. A wrong expectation is corrected openly, with a log entry.

## Setting the cutoff and cap (done)
1. Ran with the cutoff off and recorded distances.
2. Compared rules on those distances. The ceiling and window overlapped for out-of-scope questions, so a ceiling plus a window was chosen.
3. Wrote 15 unseen questions (`eval/questions_holdout.csv`) before scoring them, and scored them once.
4. Result and the rule: see `docs/RETRIEVAL.md` and the decision log.
- The questions are not changed to make results pass. A wrong expectation is corrected openly, with a log entry.

## Running it
- `python -m eval.run_eval` runs with the cutoff off, to measure distances.
- `--adopted` uses the cutoff and window from `config.py`. `--cutoff X` and `--window Y` try other values.
- `--questions eval/questions_holdout.csv` runs the unseen set.
- Saved outputs are in `eval/results/`. Any README figure comes from these files.

## Long questions (`eval/questions_long.csv`, 28 rows)
- Why: the cutoff was set on short questions. A rambling 200 to 480 character message could embed differently.
- 12 pairs: a long question (as a technician might describe a call) next to a condensed version of it. Plus 2 restricted and 2 out-of-scope long questions.
- Run with the rule from `config.py` (`eval/results/long_adopted.txt`) and with it off (`long_cutoff_off.txt`). The runner prints each pair side by side.
- Results with the rule:
  - Right section found: long 11 of 12, condensed 11 of 12. Rank 1: long 6, condensed 10.
  - Restricted: clean 2 of 2. Out of scope: returned nothing 2 of 2. Access violations: 0.
  - Best distances for long questions (0.24 to 0.52) are in the same range as condensed ones (0.26 to 0.52), so the rule does not treat long questions differently.
- What it shows:
  - Long questions find the right note but rank the right section lower. Condensing helps, which is why the tool description asks for it.
  - One row is lost to the window: "restart modem and router how long to wait" (pair 11, condensed). Its section is 8th with no rule, and the window drops it. The same weakness shows in the first set.
  - One long question fails with the rule off too (pair 11, long), so that is a retrieval limit, not the rule.
- The rule was not changed after seeing these results. If it is changed later, a new unseen set is needed.

## LLM condensing test (`eval/results/condense/`)
- Question: given the real tool description, does an LLM turn a long message into a short query, and what does the real search return for it?
- Method: 16 long messages (12 with an expected section, 2 restricted, 2 out of scope) from `eval/questions_long.csv`. Three models (Haiku, Sonnet, Opus) times three runs, each run in a different message order. Each model got the tool definition exactly as the server sends it and wrote the query it would send. The queries were then run through the real `search()` and scored with `eval/score_condense.py`.
- Results (9 runs, 144 answers; counts, not scores):
  - Every query was short: 126 of 126 under 156 characters, none over 500, against messages of 203 to 483 characters. Median length: Haiku 70, Sonnet 98, Opus 107.
  - Called the tool for all 108 messages that had an answer in the notes. Did not call it for any of the 18 out-of-scope messages.
  - Right section found: Haiku 36 of 36, Sonnet 35 of 36, Opus 35 of 36. Rank 1: 21, 21 and 17.
  - The 18 restricted answers (frontline) returned no network-only chunk.
- For comparison, from `questions_long.csv` (12 messages): the raw long text found 11 and ranked 1 in 6. My hand-written condensed versions found 11 and ranked 1 in 10.
- What it shows: the LLMs follow the condense instruction and find the right section about as often as hand-written queries. Their queries keep some story detail (for example "streaming buffering"), so rank 1 is closer to the raw long text than to the hand-written versions.
- Limits: the models were subagents in Claude Code, not a real MCP client. They read the tool definition from a prompt file instead of through tool calling, saw all 16 messages in one prompt, and no message held a customer name or account number, so the "no personal details" ask is barely tested. Whether a real client calls the tool, cites file names and says "nothing found" is still checked by hand.

## What it does not test
- **The LLM's answer.** It varies between runs, so it is checked by hand in the real client test:
  - Did it call the tool?
  - Did it cite file names?
  - Did it avoid guessing when nothing was found?
  - Each question is asked three times and the counts are reported as they are, such as "called the tool 3 of 3". Not a score.
- **Chunk text.** A returned section is the right piece, but the check does not read it.
- **Another section that answers equally well.** Such a row fails, and the review decides if the expectation was wrong.
- **Access through the server.** `tests/test_access.py` covers it.

## Limits
- The author of the notes also wrote the questions, so it is not an independent test.
- 40 questions is a small set: a check, not proof.
- It covers these 8 fictional notes only.

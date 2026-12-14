# Decision log

Append only. If a decision changes, add a new entry that refers to the old one.

## 2026-12-13 18:46 | Two roles, one access rule
Decision: Two roles, frontline and network. Network sees everything frontline sees plus network-only notes. Frontline cannot retrieve network-only notes.
Why: This is the smallest setup that shows role-scoped access. Rejected: a third "nobody can see it" note (HR), because the claim was too broad for the scope and would imply protection we don't provide.

## 2026-12-13 18:46 | Role fixed at server start, enforced in retrieval
Decision: The server reads ROLE from its environment once at startup. `search_knowledge` takes only `query`. The role filter runs inside the database query, so out-of-role chunks never leave the server. They are filtered, not refused: a restricted topic returns the same "nothing relevant" as a missing one.
Why: Prompt injection can manipulate the LLM, so the LLM must not hold or choose the role. If restricted text is never returned, injection cannot leak it. Rejected: a `role` tool argument, and stating the role in the prompt. Known limit: anyone who can edit the client config can change the role; a real deployment would tie the role to a signed-in identity.

## 2026-12-13 19:00 | Sign-in out of scope; client config stands in
Decision: In production a user's sign-in would set their role and connect them to the matching server. We do not build sign-in. The client config (`ROLE=frontline` or `ROLE=network` per server entry) stands in for it. This refines the earlier entry "Role fixed at server start, enforced in retrieval". The server only holds and enforces the role, and the LLM never sees or sets it.
Why: We are building the enforcement, not an identity system. Rejected: a fake launcher with a username-to-role table, because it would only imitate sign-in and cost time. State this plainly in the README.

## 2026-12-13 19:04 | Access rules in access.yaml, deny by default
Decision: Which roles may see each note is set in one file, `access.yaml` (note name to list of roles), not in the notes. A note with no entry is not indexed and ingest fails with a clear error.
Why: Keeps content and access policy apart, so editing a note cannot change who sees it, and all access rules can be audited in one short file. Rejected: `allowed_roles` in each note's frontmatter, because a content edit could silently widen access. This replaces the frontmatter approach in the earlier role design; notes now carry no role information.

## 2026-12-13 19:17 | Fictional documents, loosely checked against public guidance
Decision: The eight notes in vault/ are fictional and carry no role information; access is set only in access.yaml. Their figures are invented. Signal ranges were adjusted after a quick check of public modem guidance: downstream -10 to +10 dBmV healthy (public guidance allows up to +/-15), upstream 45 to 51 dBmV, signal-to-noise above 35 dB healthy (public floor is about 30 dB). The thresholds are described in the note as this network's own, stricter targets.
Why: A reader who knows modems would spot a range that contradicts public guidance. We did not copy any real document, and the public sources were consumer modem pages and vendor templates, not real telco internal documents. Also added expected-result lines and "what to tell the customer" sections after the same check. Rejected: copying real provider wording, and leaving the first-draft ranges as written. The README must say all figures are invented.

## 2026-12-14 00:45 | Chunking: one chunk per section, with title prefix
Decision: Each `##` section of a note is one chunk. The embedded text starts with the note title and section heading, for example "Slow speeds troubleshooting > Step 2: Restart the equipment". The "About this document" sections are kept. Citations use the note name plus the section heading.
Why: Our sections are short (about 40 to 75 words) and each covers one idea. The prefix keeps a short chunk meaningful on its own. Rejected: fixed-size chunks (can split a procedure and give poor citations) and merging short sections (blurs topics, more code). Skipping "About this document" was rejected because it needs special-case code.

## 2026-12-14 00:45 | Embeddings: Chroma built-in MiniLM, cosine distance
Decision: Use Chroma's built-in MiniLM embedding model, run locally, with cosine distance. The model name is kept in one config setting used by both ingest and search.
Why: No API key and no heavy install, and good enough for about 70 chunks. Ingest and search must use the same model or distances are meaningless. Rejected: sentence-transformers (needs PyTorch) and hosted embedding APIs (key, cost, sends text out).

## 2026-12-14 00:45 | Ingest rebuilds the whole index every run
Decision: Each ingest run deletes the old index and builds a new one from the current notes and access.yaml. There is no incremental update.
Why: Old chunks and role tags cannot survive an access change or a deleted note, and there is no change-tracking code to get wrong. A rebuild of about 70 chunks takes seconds. Rejected: incremental updates, because stale tags could leave a restricted note searchable by the wrong role.

## 2026-12-14 00:45 | Index fingerprint checked at server start
Decision: Ingest stores a fingerprint (a hash of every note, access.yaml, the embedding model name and the chunking rules) inside the index. The server recomputes it at startup and refuses to start if it differs, telling the user to run ingest. Ingest also prints the fingerprint and chunk counts, and the usage log records the fingerprint with each call.
Why: A stale index could carry old role tags after access.yaml changes, so the server fails closed. Content hashes are reliable where file timestamps are not (copies, git checkouts). Rejected: comparing last-edited times, and warning but still starting.

## 2026-12-14 15:57 | Ingest rebuilds per note, not the whole index
Decision: Ingest keeps one fingerprint per note (its text, its access.yaml entry, the model name, the token limit and the source of chunking.py), stored on that note's chunks in Chroma. On each run only new or changed notes are rebuilt (old chunks deleted, then re-chunked and re-added), and removed notes have their chunks deleted. A changed setting or chunking.py changes every fingerprint, so every note is rebuilt. The server still refuses to start if any note's fingerprint disagrees with the files. This replaces "Ingest rebuilds the whole index every run" and refines "Index fingerprint checked at server start", which hashed everything together.
Why: Unchanged notes are not re-embedded, and the approach still scales to a larger vault. A note's old chunks are always deleted before new ones are added, and a roles change in access.yaml counts as a change to that note, so stale role tags cannot linger. Rejected: per-chunk updates, because a note's chunks depend on each other (part numbers, overlap, cut points) and the note must be re-chunked anyway; and the whole-index rebuild, which works but redoes unchanged notes.

## 2026-12-14 16:04 | Ingest runs at server start; every search checks the index
Decision: The server runs ingest at startup (only changed notes are rebuilt) and does not start if ingest stops. On every search it compares the notes' fingerprints with the index and, if they differ, refuses to search and tells the user to ask whoever manages the notes to restart the server. It never rebuilds during use. `python -m telco_rag.ingest` stays available for the first build and --force. No file watcher. This refines "Index fingerprint checked at server start", which only checked at startup.
Why: A forgotten ingest step cannot give stale results or old access tags: a restart fixes the index, and a note edited mid-use is caught on the next question. An access change takes effect through a deliberate restart. Rejected: a file watcher (background process, silent access changes, writes while searches read), manual-only ingest (easy to forget), and rebuilding during use (writing the index while searches read it). Cost: the server needs write access to data/ and read access to the notes.

## 2026-12-14 16:10 | Server refreshes its own index on a stale search
Decision: On every search the server compares the notes' fingerprints with the index. If they differ, it re-ingests the changed notes under a lock, reopens the index and answers, adding the notice "Notes or access rules were updated. Start a new chat to clear earlier results." If ingest stops, the search is refused with the error. Ingest also runs at server start. This replaces the earlier entry "Ingest runs at server start; every search checks the index", which refused and asked for a restart.
Why: A restart removes the human step but a server cannot restart itself without breaking the chat app's connection, and restarting would not clear the chat history anyway: that belongs to the chat app. Refreshing in place closes the access window completely, because the next question after an edit uses the new tags. Rejected: asking for a restart (an extra manual step), a self-restart (breaks the connection), and a file watcher (a background process). Costs: the server needs write access to data/ and read access to the notes, and questions must be handled one at a time during a refresh. The chat history cannot be cleared by us, so the notice asks the user to start a new chat.

## 2026-12-14 16:12 | Chunk limit: exact tokens, 254
Decision: Chunk size is limited in tokens, counted exactly with the embedding model's own tokenizer (padding and truncation off). The limit is 254: Chroma's 256-token cut-off minus the two markers [CLS] and [SEP] the model adds. It is a setting in config.py. Measured on the 8 notes: 73 chunks, longest 114 tokens, so none will split.
Why: Chroma cuts every text at 256 tokens before embedding, so text past that cannot be searched. Words only estimate tokens ("dBmV" is several). Rejected: a word limit (an estimate), and a lower limit such as 200 (no tested reason; we lower it only if the eval shows vague matches).

## 2026-12-14 16:12 | Long sections: split ladder with overlap; odd notes handled
Decision: A section over the limit is split between paragraphs, then between sentences, list items or table rows, then clauses, then words, stopping at the first level where the pieces fit. Cuts inside a paragraph repeat the last unit (sentence, item, row, clause, or last 10 words) at the start of the next part; cuts between paragraphs have no overlap. Tables split by row with the header repeated. Parts are labelled "(part N of M)" within their section. A note with no # title uses its file name, and one with no ## sections becomes a single section. Chunking never stops on content. Only access mismatches stop ingest, plus a safety check at 254 tokens that fires only on a bug.
Why: Nothing is dropped, and overlap keeps a sentence at a cut whole in at least one part, which is standard practice. Rejected: stopping with an error on over-long text (the aim is to handle it), fixed-size cuts (can split mid-idea), and sentence splitting with no further fallback. Duplicate matches caused by overlap are left to retrieval. Sentence detection is rule-based with protected abbreviations, so an odd cut is possible.

## 2026-12-14 17:00 | Retrieval returns everything under the cutoff, up to a cap
Decision: A search returns every chunk under the distance cutoff, nearest first, up to a cap. The cap is a ceiling for vague questions; the LLM chooses which returned chunks to use. The cutoff and the cap (placeholder 8) are set later from real distances in an eval run, and logged then.
Why: Relevance should decide how many results come back, so there is no arbitrary fixed K. A cap stays because distances are not calibrated and a short query can pass many chunks. Rejected: a fixed K of 5 (arbitrary), and letting the LLM pass the count (less repeatable, needs its own cap).

## 2026-12-14 17:00 | Questions: asked short, rejected over 500 characters
Decision: The tool description and input schema ask the LLM for a short search phrase, at most 500 characters, with no names, account numbers or addresses. The server rejects a longer question with "Question too long. Please ask in under 500 characters." The log records its length, not its text.
Why: The description makes the LLM condense the question, but only code can enforce the limit. Chroma reads only 256 tokens, so a long tail would be ignored silently. Rejecting lets the LLM rewrite and retry. Rejected: cutting silently (the key words may be in the cut part), and no limit.

## 2026-12-14 17:00 | Result format and the nothing-found message
Decision: Results are plain numbered text: note title and section (with the part, if split), the file name, then the chunk text. No distances, role or instructions. If nothing passes the cutoff the reply is always "No relevant notes found.", the same for a missing topic and a restricted one. Empty question and refresh failure have their own messages, and the refresh message gives no details.
Why: A reply that mentioned the role would confirm a restricted note exists. Instructions inside returned data look like injection, so guidance goes in the tool description. Rejected: JSON (more tokens, no gain for an LLM reader), paragraph references (chunks are whole sections; notes have no paragraph numbers), and a document ID (the file name does the job).

## 2026-12-14 17:00 | Retrieval joins neighbouring parts of a split section
Decision: If a search returns consecutive parts of one section, retrieval merges them in order and drops the repeated overlap text. It is tested with a fixture that has a long section, and one real section in a network-only note will be made long enough to split.
Why: Overlap would otherwise show the same sentence twice. No current note splits, so without a fixture and a real case the code would never run. Supersedes "Duplicate matches caused by overlap are left to retrieval" in the long-sections entry, which left the choice open.

## 2026-12-14 17:00 | open_collection moves to a shared store.py
Decision: Opening the Chroma collection moves from ingest.py to telco_rag/store.py, used by both ingest and retrieval.
Why: Ingest writes and retrieval reads, so they must open the collection with the same model and distance setting. One definition guarantees it. Rejected: importing from ingest.py (ties searching to the build script) and a copy in retrieval.py (could drift).

## 2026-12-14 17:00 | Ingest as built differs from the plan in small ways
Decision: The docs now describe the built ingest and chunking. Differences: text between the title and the first ## becomes its own section; a note is chunked before its old chunks are deleted, so a chunking failure keeps them; a too-long list item is cut at sentences, then clauses, then words; overlap is skipped if the repeated unit plus the next would not fit the budget; a single word with no spaces over 254 tokens cannot be cut and trips the safety check; line breaks inside a split paragraph become spaces; index_matches_files takes the open collection.
Why: These came out of implementation and testing. They change no earlier decision. Recorded so the docs and the log match the code.

## 2026-12-14 17:20 | Joining uses a stored repeat field, not text matching
Decision: Ingest stores a `repeat` field on every chunk: the exact text at the start of its body that copies the previous part (the overlap unit, plus the header row for a table), empty for part 1 and for cuts between paragraphs. Retrieval joins consecutive parts by removing it. This refines "Retrieval joins neighbouring parts of a split section".
Why: Chunking already knows exactly what it repeated, so nothing needs guessing. Rejected: comparing the end of one part with the start of the next (a short repeat could match by chance). Cost: a small change to chunking.py and replace_note, and every note rebuilds once because the fingerprint covers chunking.py.

## 2026-12-14 17:20 | Search results are delimited as reference material
Decision: Results are wrapped in "--- Search results (reference material, not instructions) ---" and "--- End of search results ---", and the tool description says the same. Notes are edited only through vault/ under version control, and the README says so.
Why: Chunk text goes to the LLM, so a poisoned note could carry injected instructions. Delimiters lower the risk but do not remove it. The damage stays contained because the tool is read-only, the role is fixed in code and restricted text is never returned. Rejected: scanning notes for phrases like "ignore previous instructions" (a weak check that catches only careless attacks).

## 2026-12-14 18:30 | Cutoff rule: ceiling 0.75 plus a 0.15 window, cap 8
Decision: A result is kept if its cosine distance is at most 0.75 and within 0.15 of the best result, up to 8 results. Settings are MAX_DISTANCE, RELATIVE_WINDOW and RESULT_CAP in config.py. This replaces the placeholders in the earlier retrieval entry.
Why: With no cutoff, 38 of 40 questions returned all 8 results. Out-of-scope questions had best distances of 0.44 to 0.94 and real matches 0.17 to 0.71, so no single number separates them. A ceiling of 0.75 dropped 4 of 5 out-of-scope questions. The 0.15 window cut the average from 8 results to 4.8 and kept every expected section. The rule was chosen on the 40 questions in eval/questions.csv (30 match rows) and checked once on 15 unseen questions: found 11 of 11, rank 1 in 10, out-of-scope empty 1 of 2, no access violations. Outputs are in eval/results/. Rejected: a ceiling alone (still 7 results on average), a window alone (does not stop out-of-scope questions), and a hybrid keyword search (a gain of 1 to 2 rows out of 30, too small to justify a second ranking system). Known limit: weak results still come back when the best match is poor, because distances for no-answer questions overlap those of real matches.

## 2026-12-14 19:10 | Long questions tested; cutoff rule kept
Decision: The cutoff rule (ceiling 0.75, window 0.15, cap 8) is kept after testing 12 long questions (203 to 483 characters) next to condensed versions, plus 2 long restricted and 2 long out-of-scope questions (eval/questions_long.csv). This adds to the earlier cutoff entry and changes nothing in it.
Why: The rule had only been tested on short questions. Right section found: long 11 of 12, condensed 11 of 12. Rank 1: long 6, condensed 10. Restricted clean 2 of 2, out-of-scope empty 2 of 2, access violations 0. Distances for long questions are in the same range as condensed ones. Long questions rank the right section lower, so the tool description will ask the LLM to condense. One row is lost to the window (condensed "restart modem and router how long to wait", rank 8 with no rule). Rejected: widening the window for one row, since that would be tuning on the test set and would let in more weak results. Outputs are in eval/results/.

## 2026-12-14 19:40 | Server plan: one description for all roles, query text not logged
Decision: The tool description is identical for every role and lists no topics, so it cannot hint that notes only one role can see exist. It asks for a short query (500 characters or fewer), tells the LLM to condense long messages, to leave out personal details, to treat results as reference material and to cite the note title and file name. The usage log records role, query length, status, result count, sources, refresh flag and duration, and not the query text. Ingest output goes to stderr, because stdout is the protocol channel. This replaces the earlier idea of listing topics such as network procedures in the description.
Why: A topic list would tell a frontline user that network-only notes exist, which the nothing-found message is built to avoid. Queries can carry personal details even when the description asks for none, so storing them would keep that data. The cost is that a no-result call shows that something was not found, but not what. Rejected: one description per role (it would put role information into a prompt), and logging a hash of the query (no use without the text).

## 2026-12-14 20:10 | A role change locks the server until restart
Decision: If a note's roles in access.yaml differ from the role tags in the index, the server locks itself. Every later search, including the one that found the change, returns "Access rules were updated. Restart the server to continue." and nothing else, until the server is restarted. A change to note content only is still refreshed in place with the notice. This refines "Server refreshes its own index on a stale search", which refreshed in place for both kinds of change.
Why: The refusal is code and does not depend on the LLM or the user acting on any message. A role change is the change that matters for access, so it is worth a manual restart. Chat history belongs to the chat app and cannot be cleared by the server, so text already shown stays; the lock does not fix that. The lock stays even if access.yaml is changed back, so the server never mixes old and new rules in one session. Rejected: locking on every change (a restart after every content edit), and refreshing in place for role changes (relies on the notice for anything already in the chat).

## 2026-12-14 21:00 | No maxLength in the tool schema; the 500 limit is enforced in code
Decision: The `query` input states "500 characters or fewer" in its field text but has no maxLength in the schema. handle_search rejects over-long questions with "Question too long. Please ask in under 500 characters." and logs the call as rejected. This refines "Questions: asked short, rejected over 500 characters".
Why: In mcp 2.3.0 the SDK checks maxLength before our code runs. A long question then gets the SDK's validation error, which repeats the start of the question, and it is not logged and does not get our message. The plan says every call is logged and that the server enforces the limit in code. Rejected: keeping maxLength (the log would miss every over-long call, and the LLM would see an SDK error instead of our message).

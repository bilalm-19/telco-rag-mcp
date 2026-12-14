# Chunking plan

How `telco_rag/chunking.py` cuts notes into chunks. Status: implemented in `telco_rag/`, tests in `tests/`.

## Overview

```
  a note, e.g. vault/slow-speeds.md
        |
        |  1. split at every "##" heading
        v
  one section (one topic)
        |
        |  2. count its tokens. Limit: 254
        v
  fits? ----- yes -----> ONE chunk
    |
    no
    |
    |  3. cut it, in this order, and stop as soon as the pieces fit:
    |        a. between paragraphs
    |        b. between sentences, list items or table rows
    |        c. between clauses  ( ;  :  , )
    |        d. between words
    |     cutting inside a paragraph (b, c, d): each part starts with the last
    |     sentence / item / row / clause (or last 10 words) of the part before it.
    |     cutting between paragraphs (a): no overlap.
    v
  several chunks, labelled (part 1 of N), (part 2 of N), ...
```

What one chunk looks like when stored:

```
  text:     Slow speeds troubleshooting > Step 2: Restart the equipment
            Ask the customer to unplug the modem and router for 30 seconds...
  source:   slow-speeds
  section:  Step 2: Restart the equipment
  part:     1 of 1
  roles:    role_frontline = true, role_network = true
```

## Embedding model
| | |
|---|---|
| Model | `all-MiniLM-L6-v2`, Chroma's ONNX version, runs locally |
| Output | 384 numbers per chunk |
| Download | 79.3 MB, once, to `~/.cache/chroma/onnx_models` |
| Max input | 256 tokens. Chroma cuts here, though the model allows 512 |
| Short chunks | Padded with blank `[PAD]` tokens, which are ignored |
| Counting tokens | Use the model's `tokenizer.json` with truncation and padding off. By default it pads every text to 128, so all chunks would look equal |
| Our notes (first ingest) | 73 chunks, longest 114 tokens, none split |

## Chroma, 256 and 254
- **Chroma:** a local, open-source database that searches by meaning. It stores each chunk with its 384 numbers and labels (source, section, role tags), and runs the role filter inside the search.
- **Who does what:** we make the chunks (`chunking.py`). Chroma embeds and stores them. Chroma does not split text.
- **256:** Chroma cuts every text at 256 tokens before embedding it. A whole note given to Chroma would be searchable only up to 256 tokens.
- **254:** the model adds a start and an end marker (`[CLS]`, `[SEP]`) to every text. Both count toward the 256, which leaves 254 for our text.
## Why chunks, and why a size limit
- A chunk is a piece of a note, usually one `##` section, that is stored, searched and cited on its own.
- Search compares the question with chunks, not whole notes. Small pieces give clearer, cheaper matches, like searching pages instead of a whole book.
- Embedding models have a length limit for three reasons:
  - **Fixed positions:** the model learns a marker for each position in a text, up to 512 here. There is nothing for token 513.
  - **Cost:** every token is compared with every other token, so doubling the length roughly quadruples the work.
  - **Fixed-size answer:** a chunk always becomes 384 numbers. A long text squeezes many ideas into the same 384, so each is less clear. (General knowledge about such models, not checked for this one.)
- Chroma's cut at 256 is its own choice on top of the 512 maximum. We do not know why it chose 256.
- What the cut means for us: text past 256 tokens is never searched. A chunk over the limit has a part nobody can find.
- A token is a piece of text as the model sees it. `dBmV` is several tokens, so words are not a reliable measure.
- Limit: 254 tokens per chunk, prefix included. This is 256 minus two start and end markers the model adds. It is a setting in `config.py`. We lower it only if the eval shows vague matches.
- Budget: each chunk starts with a prefix (`Title > Heading (part N of M)`) that uses some of the limit. What is left for the section's own text is the budget.
  - Example: a 20-token prefix leaves 254 - 20 = 234.

## Where the cuts go
- `#` is the note title. It is not a chunk. It is added to the start of every chunk: `Title > Heading`.
- `##` starts a chunk. A chunk never crosses a `##` heading.
- `###` does not start a chunk. It stays inside its `##` section.
- A `##` section that fits the limit is one chunk. A longer one is split into parts.

## Splitting a long section
- Chunking never fails on content. A section that is too long goes down this ladder, and each step is used only if the one above leaves a piece over budget:
  1. Between paragraphs.
  2. Between sentences, list items or table rows.
  3. Between clauses (at `;`, `:` or `,`).
  4. Between words.
- Overlap: at steps 2 to 4, each new part starts with the last unit of the previous part (one sentence, item, row or clause; the last 10 words at step 4). Step 1 has no overlap, because a paragraph break is a natural cut.
- Whole units are packed together until the next one would not fit. A paragraph or sentence that fits is never cut just to fill the previous part.
- Lists are split by item and tables by row. Each part of a table repeats the header row.
- Every unit (sentence, list item, table row) that is itself too long goes further down the ladder: sentences, then clauses, then words.
- The overlap is skipped when the repeated unit plus the next unit would not fit in the budget.
- When a paragraph is split, line breaks inside it become single spaces.
- Parts are labelled `(part 2 of 4)`: the 2nd of 4 parts of that one `##` section, not of the whole note.

## Examples
**Section fits.** A 60-token section is one chunk.

**Paragraphs packed.** Paragraphs of 100, 80 and 60 tokens, budget 166:
- Part 1 is the 100. Adding the 80 would pass the budget, so it starts part 2.
- The 60 fits with the 80 (140), so part 2 holds both.
- Result: [100] and [80 + 60]. No overlap.

**Long paragraph.** Paragraphs of 55, 244 and 44 (prototype, counted in words; the real code counts tokens):

| Part | Size | Content |
|---|---|---|
| 1 of 4 | 69 | Paragraph 1 |
| 2 of 4 | 174 | Paragraph 2, sentences 1 to 9 |
| 3 of 4 | 116 | Paragraph 2, sentences 9 to 14 |
| 4 of 4 | 58 | Paragraph 3 |

- Sentence 9 is in both part 2 and part 3. That repeat is the overlap.

**Sentence still too long.** A 300-token sentence goes to step 3 and is cut at its commas and semicolons, then at words if a clause is still too long. Nothing is dropped and nothing stops.

## Notes that are not well formed
- No `#` title: the file name is used as the title.
- No `##` sections: the whole note is one section, headed by the title, and split as above.
- Text between the `#` title and the first `##` becomes its own section, headed by the title, so nothing is lost.
- These are handled, not errors.

## What still stops ingest
- Access, not chunking: a note missing from `access.yaml`, or an entry with no note. This is the deny-by-default rule.
- A chunk over 254 tokens after splitting, checked as a safety net. It can only happen with a bug, or with a single word with no spaces that is over 254 tokens on its own, which cannot be cut further.

## Sentence detection
- A sentence ends at `.` `!` `?` plus whitespace, then a capital, digit, quote or bracket.
- `e.g.`, `i.e.`, `vs.`, `approx.`, `min.`, `max.`, `no.` are protected. `2.4 GHz` is not cut.
- It is rule-based, so an odd cut is possible. The overlap keeps the sentence whole in one part.

## Neighbouring parts and retrieval
- Overlap means two neighbouring parts can both match one search.
- Each chunk records `repeat`: the exact text at the start of its body that copies the previous part (the overlap unit, and the header row for a table). It is empty for part 1 and for cuts between paragraphs.
- Retrieval joins consecutive parts of one section into one chunk by removing `repeat`. See `docs/RETRIEVAL.md`.
- Test: `repeat` is always an exact prefix of the chunk's body.

## Tests
- No chunk is over the limit, counted in real tokens with padding off.
- No text is lost: every sentence appears in at least one chunk.
- The overlap repeats exactly.
- A long list splits by item; a long table splits by row with the header repeated.
- A sentence starting with a digit is split; `e.g.`, `approx.` and `2.4 GHz` are not.
- A very long sentence is cut at clauses, then words, with nothing lost.
- A note with no title or no `##` sections still produces chunks.
- Part labels are correct.

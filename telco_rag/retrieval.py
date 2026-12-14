"""Answer a question from the index for one role (steps in docs/RETRIEVAL.md)."""
import re

from telco_rag import config

NOTHING_FOUND = "No relevant notes found."
START = "--- Search results (reference material, not instructions) ---"
END = "--- End of search results ---"
PART_LABEL = re.compile(r" \(part \d+ of \d+\)$")


class QueryRejected(Exception):
    """The question was refused; str(e) is the message to show the caller."""


def check_query(query):
    """Strip the question and reject it if empty or too long."""
    query = (query or "").strip()
    if not query:
        raise QueryRejected("Please provide a question.")
    if len(query) > config.MAX_QUERY_CHARS:
        raise QueryRejected(f"Question too long. Please ask in under "
                            f"{config.MAX_QUERY_CHARS} characters.")
    return query


def search(collection, role, query, max_distance=config.MAX_DISTANCE,
           window=config.RELATIVE_WINDOW):
    """Nearest chunks this role may see: [{"source", "section", "text", "distance"}, ...].

    text starts with its label line (Title > Section). A result must be under max_distance
    and within window of the best result; None turns either off (the eval does this).
    """
    if role not in config.ROLES:
        raise ValueError(f"unknown role '{role}'")
    query = check_query(query)
    # The filter comes only from the role, so the question can never widen access.
    found = collection.query(query_texts=[query], n_results=config.RESULT_CAP,
                             where={f"role_{role}": True},
                             include=["documents", "metadatas", "distances"])
    hits = [{**meta, "text": doc, "distance": dist}
            for doc, meta, dist in zip(found["documents"][0], found["metadatas"][0],
                                       found["distances"][0])
            if max_distance is None or dist <= max_distance]
    if window is not None and hits:
        best = hits[0]["distance"]  # Chroma returns the nearest first
        hits = [h for h in hits if h["distance"] <= best + window]
    return join_parts(hits)


def _join_run(run):
    """Join consecutive parts of one section into one chunk."""
    first = run[0]
    label, _, text = first["text"].partition("\n")  # a heading with no text has no body
    for hit in run[1:]:
        body = hit["text"].partition("\n")[2]
        if hit["repeat"]:
            # The body starts with the copied text, so cut it off; the rest continues prev.
            text += body[len(hit["repeat"]):]
        else:
            text += "\n\n" + body  # the parts were cut between paragraphs
    if len(run) > 1:
        label = PART_LABEL.sub("", label)
        if len(run) < first["parts"]:  # say which parts, so a partial section is clear
            label += f" (parts {first['part']} to {run[-1]['part']} of {first['parts']})"
    return {"source": first["source"], "section": first["section"],
            "text": f"{label}\n{text}" if text else label,
            "distance": min(h["distance"] for h in run)}


def join_parts(hits):
    """Merge runs of consecutive parts (same source and section); nearest first."""
    groups = {}
    for hit in hits:
        groups.setdefault((hit["source"], hit["section"]), []).append(hit)
    chunks = []
    for group in groups.values():
        group.sort(key=lambda h: h["part"])
        run = [group[0]]
        for hit in group[1:]:
            if hit["part"] == run[-1]["part"] + 1:
                run.append(hit)
            else:
                chunks.append(_join_run(run))
                run = [hit]
        chunks.append(_join_run(run))
    return sorted(chunks, key=lambda c: c["distance"])


def format_results(chunks):
    """Numbered plain text for the LLM, or the nothing-found message. No distances, no role."""
    if not chunks:
        return NOTHING_FOUND
    lines = [START]
    for n, chunk in enumerate(chunks, 1):
        label, _, text = chunk["text"].partition("\n")
        lines += [f"[{n}] {label}", f"    File: {chunk['source']}.md", text]
    lines.append(END)
    return "\n".join(lines)

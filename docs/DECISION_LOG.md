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

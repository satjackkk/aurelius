# transcribe-notes: follow-ups on an existing notes.json

Read this only when notes.json already exists. These edits change notes.json directly (not spec.json), so read `references/schema.md` first. Run `scripts/validate_notes.py` with `--prev notes_prev.json` after every write.

## Unreadable words and misreads

The user tells you an unreadable word ("65 is strategies"), or volunteers that something was misread ("claim-5 says methods", "you missed a note after claim-3: …", "claim-9 isn't on the page"). Apply it; don't ask follow-up questions about other claims.

**Allowed:** an `[unclear]` the user can read, a misread word, a missed note, a segment that isn't on the page, a wrong split, anchor or context, a typo fix the user points out (rule 9's limits still apply), and untagged typed claims the user says aren't AI ("claims 49–64 are from the textbook"): set those claims to `source: "external"`, and change nothing else. Don't add a tag to the raw text yourself. A tag always wins: to change a tagged block, the user edits the tag in the note app and re-scans.

**Not allowed:** changing what the notes say. If the user asks for a content change ("make claim-23 say Principle", "reword claim-31 so it makes sense"), don't apply it. Say in one line that `notes.json` records what's written, and that they can change it in their note app and re-scan the page, or leave it for the auditor to flag.

1. Save a copy of the current file as `notes_prev.json`.
2. For an unreadable word or misread, apply the change to **both** the raw region text and the claim (`original` too, if it has one), so the substring rule still holds. Remove the flag it resolves.
3. New claim → next ID, `position` between its neighbours (renumber positions if needed, never IDs). Delete → move ID to `retired_ids`.
4. Run the validator with `--prev notes_prev.json`.
5. Show only the changed lines.
6. When no `unclear_word` flags remain, set `status: "final"`.

## Re-scan of a page

Transcribe the new page into a scratch file, then match its claims to the existing claims on that page by content. Show the user the proposed mapping (kept / changed / new / removed) and wait for confirmation before changing `notes.json`. Matched claims keep their IDs.

**Upgrading an older file to v1.8 (code text).** Not a re-scan: the claims are not touched. For every `kind: "code"` screenshot, add `code_text`, `language` and `continues` from its image in `images/`, following **Code screenshots**. Save `notes_prev.json` first, set `schema_version` to `1.8`, validate with `--prev`, and report only the code screenshots changed. An `[unclear]` in code sets `status` back to `needs_input`.

**Adding tags or sources to an older file** is a re-scan: the user adds any `SRC:` tags in the note app and re-exports. Match the claims as above, split regions at the tags, give every claim a `source`, add code text (above), and write the file as v1.8.

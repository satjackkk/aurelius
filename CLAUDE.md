# Aurelius — study agent

Aurelius turns one week of my handwritten lecture notes into a checked study page in Obsidian:
transcribe → audit → final notes → publish to the vault → quiz bank.

## Mode

**mode: test**

- **test:** the vault root is `C:\Users\Admin\Documents\Obsidian Vault\Test\`. Publish only there, and never touch my real course folders. Say "(test mode)" when reporting where a page went.
- **live:** the vault root is `C:\Users\Admin\Documents\Obsidian Vault\`. Switch only when I say Aurelius is live: change the line above and commit.

## Paths

| What | Where | Access |
|---|---|---|
| Inputs | `C:\Users\Admin\OneDrive - The University of Sydney (Students)\aurelius_access\<COURSE>\w<NN>\` | **read only**, never write, move or rename anything here |
| Outputs | `data\<COURSE>\w<NN>\` in this repo (the skills' "lecture folder") | read/write; ignored by git, never pushed |
| Obsidian vault | `<vault root>\<COURSE>\` (see Mode) | write only the published page, its attachments and archive, the course's `review.md` and `quiz_bank\` |
| Quiz log | `<vault root>\Aurelius\log\answers.jsonl` | append only, never edit: the quiz plugin adds `answer` lines; Aurelius adds `explain` lines, only through explain-back's `log_explain.py` |
| Quiz plugin | source in `obsidian_plugin\`; built copy in `C:\Users\Admin\Documents\Obsidian Vault\.obsidian\plugins\aurelius-quiz\` | write the built copy only with `npm run deploy`, never anything else in `.obsidian\` |
| Python | `.venv\Scripts\python` (packages in `requirements.txt`) | run every skill script with this, from the repo root |

Each input week folder holds:
- `notes\`: my iPad notes PDF(s)
- `resources\`: Canvas downloads (slides PDFs, annotated slides, transcripts)
- `tutorials\` (optional): tutorial sheets, with solutions if I have them, filed under the lecture week they practise. Quiz only.

## Rules

- **I start every run.** Only process the course and week named in my message ("SOFT2201 w04", "COMP2022 week 3"). Never process other weeks you notice, even unprocessed ones. (`explain <COURSE>` may read every published week's quiz bank.) Never set up scheduled tasks, watchers or loops.
- **New tutorials:** at the start of every run, list the other weeks whose `tutorials\` has a file newer than their quiz bank (`build-quiz`'s `bank_status.py --scan`). Mention them in one line; don't process them.
- **Inputs are read in place.** The skills say to copy inputs into the lecture folder: don't. Read them from `aurelius_access`. Only outputs go in `data\`.
- **The workspace keeps the lecture folder** (`data\<COURSE>\w<NN>\`), so skip every skill's "deliver a zip" step.
- **One week = one run = one page.** A week with several lectures (3A, 3B) is processed as one lecture folder.
- **Git:** history lives in `.git` here; the remote is the private repo `satjackkk/aurelius` on my personal GitHub, never the uni account. **Ask me before every push**, saying which commits will go up, and wait for my yes. `.claude/settings.json` also makes every `git push` prompt me. `data\` is never committed.
- **Python on Windows:** transcribe-notes' `prepare.py` does all PDF extraction with PyMuPDF (`pdfimages` isn't installed). `PYTHONUTF8=1` is set in `.claude/settings.json`; keep it.

## Naming

All file and folder names Aurelius writes are **lowercase, with underscores for spaces**. The only uppercase part is the course code. Weeks are always two digits (`w04`).
- Outputs: `notes.json`, `notes_review.md`, `audit.json`, `audit_v2.json`, `SOFT2201_w04.md`, `slides_index\4a\`
- Vault page: `w04_<topic>.md`. Build the topic from the first deck's main title: drop punctuation and apostrophes, spaces become `_` ("CFG's part 2" → `cfgs_part_2`). For two lectures, use `<a>_and_<b>` if that's 6 words or fewer, else the first topic alone.
- Citations inside notes stay readable: `4A p.12`.
- Never rename my input files or my older vault notes.

## Starting a run

1. Parse the course (uppercase) and week (`w<NN>`) from my message.
2. If `aurelius_access\<COURSE>\w<NN>\` doesn't exist, stop and say so. That also catches typos.
3. Check the week:
   - **No PDF in `notes\`:** stop and say so.
   - **Several PDFs in `notes\`:** transcribe them in file-name order as one set of notes.
   - **No slides PDF in `resources\`:** stop, because the audit needs them.
   - **No transcript:** carry on.
4. Create `data\<COURSE>\w<NN>\` if missing.
5. Work out where the run is from the files in that folder (below), and continue from there.

## Pipeline and resume

The files in the lecture folder are the progress record. Nothing is remembered between sessions.

| Lecture folder state | Next step |
|---|---|
| No `notes.json` | **Transcribe** (transcribe-notes) |
| `notes.json` with `status: "needs_input"` | Ask me only for the unreadable words still open, then continue |
| `notes.json` final, and this run just transcribed it | **Pause.** Tell me to check `notes_review.md` and fix misreads. Continue only when I say so |
| `notes.json` final, no audit | **Audit** (audit-notes), against every slides PDF in `resources\` |
| Latest audit older than `notes.json` | Re-audit, which writes `audit_vN.json` |
| Audit done, no `<COURSE>_w<NN>.md`, or the page is older than the latest audit | **Final notes** (final-notes) |
| Page rendered but not yet in the vault, or newer than the vault copy | **Publish** (below) |
| Page published, no `quiz_bank.json`, or the page is newer than the bank | **Quiz bank** (build-quiz), then publish the bank |
| Bank's `schema_version` is older than build-quiz's current one | **Upgrade the bank** (below), then publish the bank |
| Bank up to date, but a tutorial in `tutorials\` is newer than it | **Quiz bank** for the tutorial only: no re-audit, no republish of the page |
| Everything up to date | Say so, and link the vault page |

- **Pause once**, after the first transcription. After that, audit → final notes → publish → quiz bank run without stopping.
- **A fix flows downstream.** Any change to `notes.json` (a misread fix or re-scan) makes the audit and page stale: re-audit, rebuild the page, republish, update the bank (only the concepts whose section changed).

## Publish to Obsidian

1. **New course in the vault:** if `<vault root>\<COURSE>\` doesn't exist, ask me once before creating it.
2. **Archive the old page:** if a page for this week already exists (`w<NN>_*.md`), move it to `<COURSE>\archive\w<NN>_<topic>_<yyyy>_<mm>_<dd>.md`, using today's date. Never overwrite a page, because I may have edited it.
3. **Copy the new page** to `<COURSE>\w<NN>_<topic>.md`, and its `attachments\` files to `<COURSE>\attachments\w<NN>\`. Obsidian finds embedded images by file name, and the names are already unique.
4. **Report:** which audit was used, the counts, and the vault path.

## Quiz bank

The design is in `docs\quiz_design.md`. The skill is build-quiz; it works in the lecture folder and writes `quiz_bank.json` there.

1. **Build or update** the bank with build-quiz. Its validator must pass.
2. **Publish the bank:** copy `quiz_bank.json` to `<vault root>\<COURSE>\quiz_bank\w<NN>.json`, replacing the old copy (the bank is Aurelius's file, not mine; my history is in the log).
3. **Review page:** if `<vault root>\<COURSE>\review.md` doesn't exist, create it from build-quiz's template. Never change an existing one.
4. **Report:** `quiz bank: N kept, N updated, N new, N retired`, and the number of tutorial concepts if any.
- **"Refresh COMP2022 quizzes"** (or one week): build-quiz's refresh mode, then publish the bank again.
- **Older bank format:** when I run a week whose bank has an older `schema_version`, add only what the new format is missing (`bank_status.py` lists it). Keep every existing question, concept id and version id.
- **After a change to build-quiz:** if the change raises the schema version, list the weeks whose bank is still on an older one, and let me choose which to upgrade. Never upgrade them unasked.

## Explain-back

The design is in `docs\explain_design.md`. The skill is explain-back: a conversation where I explain concepts and Claude keeps asking until I've got them.

- **Starts only when my message begins with "explain":** `explain COMP2022` (every published week), `explain COMP2022 w12` (one week), `explain decidability` (one concept). It never starts or resumes the notes pipeline, so skip "Starting a run", including the new-tutorials check.
- It needs a published quiz bank with checklists. It writes nothing except lines in the quiz log.

## Skills

The skills live in `.claude\skills\`: transcribe-notes, audit-notes, final-notes, build-quiz, explain-back. This repo is their only copy.
- **One-off use:** I may ask for a single step ("just audit COMP2022 w11"). Do only that step; don't force the whole pipeline.
- **Changes:** edit the skills here and commit, so git keeps their history.

## Planned, not built

The rest of the quiz plugin (build steps 3–5 in `docs\quiz_design.md`; step 2, run a quiz and log answers, is built), cheatsheet summariser, a vault backup to Google Drive, and cloud runs. `data\` is never pushed, so a cloud run won't have past notes.

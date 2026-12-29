# Aurelius

Aurelius turns one week of handwritten lecture notes into a checked study page in Obsidian:

**transcribe → audit → final notes → publish → quiz bank**

It runs in the Claude desktop app (Code tab) with this folder open. You start every run yourself; nothing runs on a schedule.

## Quick start

1. Put the week's files in the input folder (below).
2. In the Code tab, type the course and week:
   > SOFT2201 w04
3. Aurelius transcribes your notes, then **pauses**. Check `notes_review.md`, tell it about any misread words, then say **continue**.
4. It audits, builds the page and publishes it to the vault, builds the week's quiz bank, then reports the counts and where the page went.

## Inputs (read only)

```
OneDrive - The University of Sydney (Students)\aurelius_access\
└── <COURSE>\
    └── w<NN>\
        ├── notes\       your iPad notes PDF(s)
        ├── resources\   Canvas downloads: slides PDF(s), transcript (optional)
        └── tutorials\   tutorial sheets, with solutions if you have them (optional, quiz only)
```

- A tutorial goes in the week of the lecture it practises, not the week it was held.

- At least one notes PDF and one slides PDF are needed; a transcript is optional.
- A week with two lectures (4A, 4B): put both slides PDFs (and both notes PDFs, if separate) in the same week folder. It becomes one page.
- Aurelius never changes, moves or renames anything here.

## What you can say

| You say | What happens |
|---|---|
| `SOFT2201 w04` | Runs (or resumes) the whole pipeline for that week |
| `continue` | Carries on after the transcription pause |
| `claim-12 says "method", not "methods"` | Fixes a misread, then re-audits and rebuilds the page |
| `just audit COMP2022 w11` | Runs only that one step |
| `move claim-8 under "Structure"` | Changes the page layout and re-renders it |
| `add an example for the Command pattern` | Adds a short code example, marked as agent-generated |
| `explain COMP2022` | You explain about 5 concepts from the course; Claude asks follow-ups until you've got them |
| `explain COMP2022 w12` | The same, for one week |
| `explain decidability` | The same, for one concept |
| `add checklists to SOFT2201 w04` | Prepares an older quiz bank for explaining |
| `refresh COMP2022 quizzes` | Adds question versions for the concepts you keep missing |

Aurelius only asks you about words it can't read. It never rewrites your notes: wrong notes stay on the page, struck through, with the correction from the slides under them.

## Resuming

The files in the week's output folder are the progress record, so you can stop at any point and come back later: type the course and week again and it carries on from where it stopped. If everything is already done, it says so and links the page.

Any fix to the notes (a misread, a re-scanned page) makes the audit and page out of date; Aurelius redoes both and republishes.

## Outputs

Working files go to `data\<COURSE>\w<NN>\` in this folder. They're ignored by git and never pushed.

| File | What it is |
|---|---|
| `notes_review.md` | Readable transcription: check this at the pause |
| `notes.json` | The transcription |
| `audit.md` / `audit.json` | Incorrect, imprecise and missing points, with slide citations |
| `<COURSE>_w<NN>.md` | The study page before publishing |

The published page goes to `<vault>\<COURSE>\w<NN>_<topic>.md`, its images to `<COURSE>\attachments\w<NN>\`. An older page for the same week is moved to `<COURSE>\archive\` with today's date, never overwritten.

## Quizzes

Each published week gets a quiz bank: multiple-choice questions on its concepts, written from the study page and the audit (including your own past mistakes as wrong options), and from any tutorials. An Obsidian plugin (being built) runs them as adaptive, spaced-repetition reviews from each course's `review.md`, and logs every answer to `Aurelius\log\answers.jsonl`. Reviewing costs no tokens; only building and refreshing banks does. Full design: `docs\quiz_design.md`.

**Plugin status:** version 0.2.2 (reads v0.2 and v0.3 banks) runs a practice session (every concept once, random order, asking the version answered least often) with confidence, feedback, source links and the answer log. Spaced scheduling, difficulty and flag/undo come next.

**Plugin setup (once):**
```powershell
cd obsidian_plugin
npm install
npm run deploy
```
Then in Obsidian: Settings → Community plugins → turn them on → enable **Aurelius quiz**. Its setting "Vault root" is `Test` in test mode and empty when live. After a code change, `npm run deploy` again and reload the plugin.

## Explaining concepts

The other way to test yourself, here in the Code tab rather than Obsidian. Start a new chat, type `explain COMP2022`, and explain what Claude asks about, typed or dictated. It asks up to 3 follow-ups per concept, then teaches what's missing and has you explain it again. Say `teach me`, `skip`, `keep going` or `stop` at any time.

It starts with the concepts your notes got wrong, and ends with a summary of what to reread. Each explanation is judged against a fixed checklist in the week's quiz bank, and results go in the same log as the quiz. It uses your normal Claude usage. Full design: `docs\explain_design.md`.

## Test mode

`CLAUDE.md` says `mode: test`, so pages go to `Obsidian Vault\Test\` and your real course folders aren't touched. To go live, tell Aurelius "Aurelius is live"; it switches the vault root and commits the change.

## Naming

Everything Aurelius writes is lowercase with underscores; only the course code is uppercase. Weeks are two digits (`w04`). Citations read `4A p.12`.

## Setup (once per PC)

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

`.claude\settings.json` sets `PYTHONUTF8=1` and the folder permissions. Keep it.

## Repo layout

```
aurelius\
├── CLAUDE.md          the agent's instructions (paths, rules, pipeline)
├── README.md          this file
├── .claude\
│   ├── settings.json  permissions; every git push asks for approval
│   └── skills\        transcribe-notes, audit-notes, final-notes, build-quiz, explain-back
├── docs\              design notes (quiz_design.md, explain_design.md)
├── obsidian_plugin\   the Aurelius quiz plugin (TypeScript)
├── requirements.txt   Python packages (PyMuPDF)
└── data\              outputs (ignored by git)
```

To change how a step works, edit its skill in `.claude\skills\` and commit. The tag `pre-refactor` marks the skills before the script restructure.

## Git

- Remote: the private repo `satjackkk/aurelius` on the personal GitHub account.
- Aurelius asks before every push and says which commits will go up.
- `data\` and anything from your notes stay off GitHub.

## Planned

The Obsidian quiz plugin, cheatsheet summariser, vault backup to Google Drive, cloud runs.

# Aurelius

Aurelius turns a week of handwritten lecture notes into a checked study page in Obsidian, then quizzes me on it.

I'm a computer science student at the University of Sydney. I built it because I wasn't sure if my notes were accurate, or if I understood the content correctly. I also wanted one place for all my notes, to make revising for final exams easier.

Aurelius isn't a shortcut to faster learning. I still write the notes myself. The audit checks that they're accurate, and the quizzes check that I understand them. The idea comes from the principles in the book *Make It Stick* (Brown et al., 2014).

![Audit summary at the top of a study page](docs/images/study_page_summary.png)

![Review page in Obsidian](docs/images/review.png)

## What it does

1. **Transcribes** handwritten iPad notes word for word, fixing only plain typos.
2. **Audits** them against the lecture slides, with a citation for every correction.
3. **Builds a study page** that keeps my own words, with corrections underneath.
4. **Writes a quiz bank** that tests understanding and problem-solving.
5. **Runs explain-back sessions.** I explain a concept and Claude asks up to 3 follow-ups. Then it teaches me anything I still missed.

## How it works

```mermaid
flowchart LR
    A[Notes and slides] --> B[Transcribe]
    B --> C{{I check for misreads}}
    C --> D[Audit]
    D --> E[Study page]
    E --> F[Quiz bank]
    F --> G[Quiz in Obsidian]
    F --> H[Explain-back]
```

Claude does the reading and writing. Ordinary code checks its output and runs the quiz.

| Part | Built with |
|---|---|
| Pipeline steps | Claude Code skills |
| PDF extraction, validators, page rendering | Python, PyMuPDF |
| Quiz plugin | TypeScript, Obsidian API |

## Design decisions

- **Code checks the AI's output.** Python validators catch problems such as missing notes or citations to slides that don't exist.
- **The validator runs code answers.** When a quiz question asks what a Python program prints, it runs the program and compares the result.
- **The study page keeps my mistakes visible.** A wrong note stays on the page, struck through, with the correction below it.
- **The files record the progress.** Each run checks which files exist and which are newer, then starts at the next step. I can stop and resume at any point.
- **The quiz uses no AI.** The plugin picks and grades questions in plain code, so a quiz costs no Claude usage.

More detail: [quiz design](docs/quiz_design.md) and [explain-back design](docs/explain_design.md).

## Status

The full pipeline, the quiz and explain-back work. I've designed spaced repetition, adaptive difficulty and exam mode, but I haven't built them yet.

This is a personal tool, set up for my own Windows folders. The repo doesn't include lecture slides, my notes or the generated quizzes.

I designed and built it with [Claude Code](https://claude.com/claude-code).

## Reference

Brown, P. C., Roediger, H. L., III, & McDaniel, M. A. (2014). *Make it stick: The science of successful learning*. Belknap Press of Harvard University Press.

---

# User guide

Aurelius runs in the Claude desktop app (Code tab) with this folder open. You start every run yourself. Nothing runs on a schedule.

- **[Part 1: Using Aurelius](#part-1-using-aurelius)**: how to run a week and revise from it.
- **[Part 2: Running and changing it](#part-2-running-and-changing-it)**: how it's built, and what to edit when something needs to change.

# Part 1: Using Aurelius

## Run a week

It stops once, for you to check the transcription. Everything after that runs without stopping.

1. **Add the files** to the week's input folder:

   ```
   C:\Users\Admin\Documents\aurelius_access\
   └── <COURSE>\
       └── w<NN>\
           ├── notes\       your iPad notes PDF(s): required
           ├── resources\   slides PDF(s): required; transcript: optional
           └── tutorials\   tutorial sheets, with solutions if you have them: optional
   ```

2. **Type the course and week** in the Code tab: `SOFT2201 w04`
3. **Check the transcription** when it pauses. Open `notes_review.md`, tell it about any misread words, then type `continue`.
4. **Read the page** in Obsidian. Aurelius reports what it found and where the page went.

Good to know:

- **Two lectures in a week (4A, 4B):** put all the PDFs in the same week folder. They become one page.
- **Tutorials** go in the week of the lecture they practise, not the week they were held. They're only used for quizzes. You can add one later: type the course and week again and only the tutorial questions are added.
- **Your notes are never rewritten.** A wrong note stays on the page, struck through, with the correction from the slides under it.
- **You can stop at any point.** Type the course and week again and it carries on from there.

## Revise

| | Quiz | Explain-back |
|---|---|---|
| **Where** | Obsidian: open `<COURSE>\review.md`, press **Start** | Code tab: type `explain COMP2022` |
| **What you do** | Answer multiple-choice questions and say how sure you are | Explain a concept in your own words, typed or dictated |
| **What it does** | Shows why each option is right or wrong | Asks up to 3 follow-ups, then teaches what's missing and has you explain it again |
| **Which concepts** | All of them, in random order, using the question you've answered least | Weak ones first |
| **Claude usage** | None | Yes |

Questions come from the **slides and tutorials** and test understanding and problem-solving, not memory of your notes. Your notes' mistakes only decide which concepts count as weak, and can become wrong options. An **agent-solved** badge means Claude worked the answer out itself, so check it if it looks wrong.

During explain-back you can say `teach me`, `skip`, `keep going` or `stop`.

## What you can say

| You say | What happens |
|---|---|
| `SOFT2201 w04` | Runs or resumes the whole week |
| `continue` | Carries on after the transcription check |
| `claim-12 says "method", not "methods"` | Fixes a misread, then redoes the audit and page |
| `just audit COMP2022 w11` | Runs only that step |
| `move claim-8 under "Structure"` | Changes the page layout |
| `add an example for the Command pattern` | Adds a short code example, marked as agent-generated |
| `explain COMP2022` | Explain-back on the whole course |
| `explain COMP2022 w12` | Explain-back on one week |
| `explain decidability` | Explain-back on one concept |
| `add checklists to SOFT2201 w04` | Makes an older quiz bank usable for explain-back |

# Part 2: Running and changing it

## How it's built

Aurelius is a set of instructions that Claude follows, plus scripts that check its work.

| Piece | Job |
|---|---|
| `CLAUDE.md` | The rulebook: paths, mode, order of steps, what's off limits. Claude reads it in every session. |
| `.claude\skills\` | One folder per step. `SKILL.md` says how to do it, `references\` holds file formats, `scripts\` holds the Python that prepares inputs and checks outputs. |
| `obsidian_plugin\` | The quiz itself. Ordinary TypeScript with no AI. |
| `docs\` | Why the quiz and explain-back work the way they do. |

| Step | Skill | Reads | Writes |
|---|---|---|---|
| Transcribe | `transcribe-notes` | notes PDF | `notes.json`, `notes_review.md` |
| Audit | `audit-notes` | `notes.json`, slides, transcript | `audit.json`, `audit.md`, `slides_index\` |
| Final notes | `final-notes` | `notes.json`, latest audit | `final.json`, `<COURSE>_w<NN>.md`, `attachments\` |
| Publish | rules in `CLAUDE.md` | the page | the vault |
| Quiz bank | `build-quiz` | slide text, tutorials, audit, page headings | `quiz_bank.json` |
| Explain-back | `explain-back` | published banks, slide text, quiz log | lines in the quiz log |

**The files are the progress record.** Aurelius works out the next step from which files exist in `data\<COURSE>\w<NN>\` and which are newer. That's why fixing a misread makes the audit and page out of date, and why moving or deleting those files makes it redo work.

## Where things live

| What | Where | On GitHub? |
|---|---|---|
| Inputs (Aurelius never changes these) | `aurelius_access\<COURSE>\w<NN>\` in `Documents` on this PC | No |
| Working files | `data\<COURSE>\w<NN>\` in this repo | No |
| Study page | `<vault root>\<COURSE>\w<NN>_<topic>.md` | No |
| Replaced pages | `<vault root>\<COURSE>\archive\`, with the date | No |
| Published quiz bank | `<vault root>\<COURSE>\quiz_bank\w<NN>.json` | No |
| Quiz and explain-back results | `<vault root>\Aurelius\log\answers.jsonl` | No |
| Installed plugin | `Obsidian Vault\.obsidian\plugins\aurelius-quiz\` | Source only |
| Instructions, skills, plugin source | this repo | Yes |

**GitHub only backs up the code.** The inputs, the vault, the quiz log and `data\` need a backup of their own, which isn't set up yet.

Names Aurelius writes are lowercase with underscores, except the course code. Weeks have two digits (`w04`).

## If you want to change something

| To change | Edit | Then |
|---|---|---|
| Folder paths, step order, when it pauses | `CLAUDE.md` | Check `.claude\settings.json` too if a path changed: it holds the folder permissions |
| How a step behaves | That skill's `SKILL.md` | Try it on one week |
| What a step's output file contains | The skill's `references\` and its validator in `scripts\` | Change both together, or the validator rejects the new format |
| Question style | `build-quiz\SKILL.md` | Only new questions change; existing banks stay as they are |
| Quiz bank format | `bank_schema.md`, `SCHEMA_VERSION` in `bank_lib.py`, `validate_bank.py`, and `SCHEMA_VERSIONS` in the plugin's `main.ts` | Keep the old version in the plugin's list, or older banks stop loading |
| Explain-back tone or rules | `explain-back\SKILL.md` and `references\conversation.md` | Try one concept |
| What's on the quiz screen | `obsidian_plugin\src\main.ts`, `styles.css` | Deploy (below) |
| Which question gets asked | `obsidian_plugin\src\rotation.ts` | Deploy (below) |

You can also ask Aurelius to make the change. Commit afterwards, so git keeps the history.

**Don't break these:**

- **Never edit `answers.jsonl`.** It's the only record of your results, and it's only ever added to.
- **Never reuse or renumber concept and question ids.** The log refers to them.
- **Never rewrite a question you've answered.** Retire it and add a new one. The validator checks this when it's given the previous bank and the log.

## Check a quiz bank

After changing a bank or the `build-quiz` skill, from the repo root:

```powershell
.venv\Scripts\python .claude\skills\build-quiz\scripts\validate_bank.py data\COMP2022\w12
```

It should end with `0 errors`. To see what a week's bank still needs:

```powershell
.venv\Scripts\python .claude\skills\build-quiz\scripts\bank_status.py data\COMP2022\w12
```

## Setup on a new PC

1. **Python packages**, from the repo root:

   ```powershell
   py -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

2. **Quiz plugin** (needs Node.js):

   ```powershell
   cd obsidian_plugin
   npm install
   npm run deploy
   ```

3. **In Obsidian:** Settings → Community plugins → turn them on → enable **Aurelius quiz**.
4. **If your Windows username or folders differ,** update the paths in `CLAUDE.md`, `.claude\settings.json` and `obsidian_plugin\deploy.mjs`.

After any plugin change, run `npm run deploy` again and switch the plugin off and on in Obsidian.

## Test mode and going live

`CLAUDE.md` has a `mode:` line. In **test** mode the vault root is `Obsidian Vault\Test\`, so your real course folders aren't touched. To go live:

1. Tell Aurelius "Aurelius is live". It changes the mode and commits.
2. In Obsidian, clear the plugin's **Vault root** setting (it's `Test` in test mode).

Live starts with a fresh quiz log; test results stay in `Test\`.

## Git

The remote is the repo `satjackkk/aurelius` on the personal GitHub account. Aurelius asks before every push and says which commits will go up. The tag `pre-refactor` marks the skills before their scripts were restructured.

## If something goes wrong

| Problem | Likely cause |
|---|---|
| "Folder doesn't exist" | A typo, or the week isn't at `aurelius_access\<COURSE>\w<NN>\` |
| A file you added isn't found | It's in the old OneDrive folder, or not in `notes\`, `resources\` or `tutorials\` |
| It starts transcribing a week you've already done | `data\<COURSE>\w<NN>\` was moved or deleted |
| The quiz block shows as plain text | The plugin is off |
| A plugin change doesn't show | The plugin needs switching off and on in Obsidian |
| The review page says a bank has the wrong schema | The bank's format isn't in the plugin's `SCHEMA_VERSIONS` |
| A week can't be used for explain-back | Its bank has no checklists: `add checklists to <COURSE> w<NN>` |

## Not built yet

- **Quiz:** spaced scheduling, difficulty that adapts, flag and undo, `refresh COMP2022 quizzes` (new questions for concepts you keep missing), new-tutorial notices in Obsidian, a weak-spots dashboard and exam mode. Build order: `docs\quiz_design.md`.
- **Aurelius:** cheatsheet summariser, vault backup to Google Drive, cloud runs.

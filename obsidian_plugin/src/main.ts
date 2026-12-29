import {
  App,
  DataAdapter,
  MarkdownRenderChild,
  MarkdownRenderer,
  Plugin,
  PluginSettingTab,
  Setting,
  normalizePath,
} from "obsidian";
import { History, pickVersion, readHistory } from "./rotation";

// ---------- bank format (quiz_bank.json, written by build-quiz) ----------

/** v0.3 only adds explain-back checklists, which the plugin ignores. */
const SCHEMA_VERSIONS = ["0.2", "0.3"];

interface Option { text: string; correct: boolean; why: string; output?: string }
interface Version {
  id: string;
  level: "easy" | "medium" | "hard";
  skill: "understand" | "apply" | "solve" | "debug";
  status: "active" | "flagged" | "retired";
  context?: string;
  stem: string;
  code: { language: string; text: string } | null;
  options: Option[];
  cite: string;
  agent_solved: boolean;
}
interface Concept {
  id: string;
  title: string;
  status: "active" | "retired";
  source: "lecture" | "tutorial";
  link: { topic: string; heading: string | null } | null;
  tutorial: { id: string; question: string } | null;
  weak: boolean;
  versions: Version[];
}
interface Bank { schema_version: string; course: string; week: string; page: string; concepts: Concept[] }

interface Settings { root: string }
const DEFAULT_SETTINGS: Settings = { root: "Test" };

interface BlockOptions { course: string; week: string | null }

interface Item {
  bank: Bank;
  concept: Concept;
  version: Version;
  order: number[]; // bank option indexes, in the order shown
}

interface Result { item: Item; choice: number; correct: boolean; confidence: Confidence }
type Confidence = "guess" | "unsure" | "sure";

// ---------- plugin ----------

export default class AureliusQuiz extends Plugin {
  settings: Settings = DEFAULT_SETTINGS;

  async onload() {
    await this.loadSettings();
    this.addSettingTab(new QuizSettingTab(this.app, this));
    this.registerMarkdownCodeBlockProcessor("aurelius-review", (source, el, ctx) => {
      ctx.addChild(new ReviewView(this, el, ctx.sourcePath, parseBlock(source)));
    });
  }

  async loadSettings() {
    this.settings = Object.assign({}, DEFAULT_SETTINGS, await this.loadData());
  }

  async saveSettings() {
    await this.saveData(this.settings);
  }

  logPath(): string {
    const root = this.settings.root.trim().replace(/^\/+|\/+$/g, "");
    return normalizePath(`${root ? root + "/" : ""}Aurelius/log/answers.jsonl`);
  }

  /** Append one line to the answer log. The log is only ever added to. */
  async appendLog(entry: Record<string, unknown>) {
    const adapter = this.app.vault.adapter;
    const path = this.logPath();
    await mkdirs(adapter, path.substring(0, path.lastIndexOf("/")));
    const line = JSON.stringify(entry) + "\n";
    if (await adapter.exists(path)) await adapter.append(path, line);
    else await adapter.write(path, line);
  }

  /** How often and when each version was answered. An unreadable log only turns rotation off. */
  async loadHistory(): Promise<History> {
    const adapter = this.app.vault.adapter;
    const path = this.logPath();
    try {
      return readHistory((await adapter.exists(path)) ? await adapter.read(path) : "");
    } catch (e) {
      console.error("Aurelius quiz: can't read the answer log", e);
      return new Map();
    }
  }

  /** Banks for a course: <folder of the review note>/quiz_bank/*.json */
  async loadBanks(notePath: string, course: string): Promise<{ banks: Bank[]; problems: string[] }> {
    const adapter = this.app.vault.adapter;
    const folder = notePath.includes("/") ? notePath.substring(0, notePath.lastIndexOf("/")) : "";
    const dir = normalizePath(`${folder ? folder + "/" : ""}quiz_bank`);
    const banks: Bank[] = [];
    const problems: string[] = [];
    if (!(await adapter.exists(dir))) return { banks, problems: [`No quiz_bank folder next to this note (${dir}).`] };
    const listing = await adapter.list(dir);
    for (const file of listing.files.filter((f) => f.endsWith(".json")).sort()) {
      try {
        const bank = JSON.parse(await adapter.read(file)) as Bank;
        if (!SCHEMA_VERSIONS.includes(bank.schema_version)) problems.push(`${file}: schema ${bank.schema_version}, expected ${SCHEMA_VERSIONS.join(" or ")} (rebuild it with build-quiz)`);
        else if (bank.course !== course) problems.push(`${file}: course ${bank.course}, not ${course}`);
        else banks.push(bank);
      } catch (e) {
        problems.push(`${file}: can't be read (${(e as Error).message})`);
      }
    }
    return { banks, problems };
  }
}

// ---------- the review block ----------

class ReviewView extends MarkdownRenderChild {
  private banks: Bank[] = [];
  private week: string | null;
  private items: Item[] = [];
  private results: Result[] = [];
  private index = 0;
  private session = "";

  constructor(private plugin: AureliusQuiz, containerEl: HTMLElement, private notePath: string, private opts: BlockOptions) {
    super(containerEl);
    this.week = opts.week;
  }

  async onload() {
    this.containerEl.addClass("aurelius-quiz");
    if (!this.opts.course) {
      this.containerEl.createEl("p", { text: "Add a line 'course: <COURSE>' to this block.", cls: "aq-error" });
      return;
    }
    const { banks, problems } = await this.plugin.loadBanks(this.notePath, this.opts.course);
    this.banks = banks;
    for (const p of problems) this.containerEl.createEl("p", { text: p, cls: "aq-error" });
    this.renderDashboard();
  }

  private activeConcepts(bank: Bank): Concept[] {
    return bank.concepts.filter((c) => c.status === "active" && c.versions.some((v) => v.status === "active"));
  }

  private selectedBanks(): Bank[] {
    return this.banks.filter((b) => !this.week || b.week === this.week);
  }

  // ----- dashboard -----

  private renderDashboard() {
    const el = this.containerEl;
    el.querySelectorAll(".aq-screen").forEach((n) => n.remove());
    const screen = el.createDiv({ cls: "aq-screen" });

    const head = screen.createDiv({ cls: "aq-row aq-head" });
    head.createEl("span", { text: `${this.opts.course} review`, cls: "aq-title" });
    const select = head.createEl("select", { cls: "dropdown" });
    select.createEl("option", { text: "All weeks", value: "" });
    for (const b of this.banks) select.createEl("option", { text: b.week, value: b.week });
    select.value = this.week ?? "";
    select.onchange = () => {
      this.week = select.value || null;
      this.renderDashboard();
    };

    const banks = this.selectedBanks();
    const concepts = banks.flatMap((b) => this.activeConcepts(b));
    const stats = screen.createDiv({ cls: "aq-stats" });
    stat(stats, "Concepts", String(concepts.length));
    stat(stats, "Weak", String(concepts.filter((c) => c.weak).length));
    stat(stats, "Weeks", String(banks.length));

    screen.createEl("p", {
      cls: "aq-muted",
      text: "Practice run: every concept once, in random order, with the question you've answered least.",
    });

    if (!concepts.length) {
      screen.createEl("p", { text: "No quiz banks for this selection yet.", cls: "aq-muted" });
      return;
    }
    const start = screen.createEl("button", { text: `Start (${concepts.length})`, cls: "mod-cta" });
    start.onclick = () => {
      start.disabled = true;
      void this.startSession();
    };
  }

  // ----- session -----

  private async startSession() {
    const history = await this.plugin.loadHistory();
    this.items = shuffle(
      this.selectedBanks().flatMap((bank) =>
        this.activeConcepts(bank).map((concept) => {
          const version = pickVersion(concept.versions, history);
          return { bank, concept, version, order: shuffle(version.options.map((_, i) => i)) };
        }),
      ),
    );
    this.results = [];
    this.index = 0;
    this.session = Date.now().toString(36);
    this.renderQuestion();
  }

  private renderQuestion() {
    const el = this.containerEl;
    el.querySelectorAll(".aq-screen").forEach((n) => n.remove());
    const screen = el.createDiv({ cls: "aq-screen" });
    const item = this.items[this.index];
    const { bank, concept, version } = item;
    const shownAt = Date.now();

    const meta = screen.createDiv({ cls: "aq-row aq-meta" });
    meta.createEl("span", { text: `${this.index + 1} / ${this.items.length}` });
    pill(meta, bank.week);
    pill(meta, version.level);
    pill(meta, version.skill);
    if (concept.weak) pill(meta, "weak spot", "aq-pill-warn");
    if (version.agent_solved) pill(meta, "agent-solved", "aq-pill-warn");

    if (version.context) {
      const ctxEl = screen.createDiv({ cls: "aq-context" });
      MarkdownRenderer.render(this.plugin.app, version.context, ctxEl, this.notePath, this);
    }
    screen.createDiv({ cls: "aq-stem", text: version.stem });
    if (version.code) {
      const codeEl = screen.createDiv({ cls: "aq-code" });
      MarkdownRenderer.render(this.plugin.app, "```" + version.code.language + "\n" + version.code.text + "\n```", codeEl, this.notePath, this);
    }

    let choice = -1;
    let confidence: Confidence | null = null;
    const optsEl = screen.createDiv({ cls: "aq-options" });
    const optionButtons = item.order.map((bankIndex, shownIndex) => {
      const b = optsEl.createEl("button", { cls: "aq-option" });
      b.createEl("span", { text: String.fromCharCode(65 + shownIndex) + ")", cls: "aq-letter" });
      b.createEl("span", { text: version.options[bankIndex].text });
      b.onclick = () => {
        choice = bankIndex;
        optionButtons.forEach((x) => x.removeClass("is-selected"));
        b.addClass("is-selected");
        error.setText("");
      };
      return b;
    });

    const confRow = screen.createDiv({ cls: "aq-row aq-conf" });
    confRow.createEl("span", { text: "How sure are you?", cls: "aq-muted" });
    const confButtons = (["guess", "unsure", "sure"] as Confidence[]).map((c) => {
      const b = confRow.createEl("button", { text: c[0].toUpperCase() + c.slice(1) });
      b.onclick = () => {
        confidence = c;
        confButtons.forEach((x) => x.removeClass("is-selected"));
        b.addClass("is-selected");
        error.setText("");
      };
      return b;
    });

    const error = screen.createDiv({ cls: "aq-error" });
    const check = screen.createEl("button", { text: "Check answer", cls: "mod-cta" });

    const keys = (ev: KeyboardEvent) => {
      const i = "abcd".indexOf(ev.key.toLowerCase());
      if (i >= 0 && i < optionButtons.length) optionButtons[i].click();
      const c = "123".indexOf(ev.key);
      if (c >= 0) confButtons[c].click();
      if (ev.key === "Enter") check.click();
    };
    screen.tabIndex = 0;
    screen.addEventListener("keydown", keys);
    screen.focus();

    check.onclick = () => {
      if (choice < 0) return error.setText("Pick an answer first.");
      if (!confidence) return error.setText("Choose how sure you are (1–3).");
      screen.removeEventListener("keydown", keys);
      const correct = version.options[choice].correct;
      const ms = Date.now() - shownAt;
      this.results.push({ item, choice, correct, confidence });

      optionButtons.forEach((b, shownIndex) => {
        const opt = version.options[item.order[shownIndex]];
        b.disabled = true;
        if (opt.correct) b.addClass("is-correct");
        else if (item.order[shownIndex] === choice) b.addClass("is-wrong");
        b.insertAdjacentElement("afterend", createDiv({ cls: "aq-why", text: opt.why }));
      });
      confButtons.forEach((b) => (b.disabled = true));
      check.remove();
      confRow.remove();

      const fb = screen.createDiv({ cls: "aq-feedback" });
      fb.createDiv({ cls: correct ? "aq-good" : "aq-bad", text: correct ? "Correct" : "Not quite" });
      const src = fb.createDiv({ cls: "aq-muted" });
      MarkdownRenderer.render(this.plugin.app, sourceLine(bank, concept, version), src, this.notePath, this);

      let why: HTMLTextAreaElement | null = null;
      if (!correct || confidence === "guess") {
        why = fb.createEl("textarea", { cls: "aq-why-box", attr: { placeholder: "Why did you pick that? (optional)" } });
      }
      const next = fb.createEl("button", { text: this.index + 1 < this.items.length ? "Next question" : "Finish", cls: "mod-cta" });
      next.onclick = async () => {
        next.disabled = true;
        await this.plugin.appendLog({
          type: "answer",
          v: 2,
          ts: new Date().toISOString(),
          session: this.session,
          mode: "practice",
          course: bank.course,
          week: bank.week,
          concept: concept.id,
          version: version.id,
          level: version.level,
          skill: version.skill,
          choice,
          shown: item.order,
          correct,
          confidence,
          why: why?.value.trim() ?? "",
          ms,
        });
        this.index++;
        if (this.index < this.items.length) this.renderQuestion();
        else this.renderSummary();
      };
      (why ?? next).focus();
    };
  }

  // ----- summary -----

  private renderSummary() {
    const el = this.containerEl;
    el.querySelectorAll(".aq-screen").forEach((n) => n.remove());
    const screen = el.createDiv({ cls: "aq-screen" });
    screen.createDiv({ cls: "aq-title", text: "Session done" });

    const right = this.results.filter((r) => r.correct).length;
    const confidentMisses = this.results.filter((r) => !r.correct && r.confidence === "sure");
    const stats = screen.createDiv({ cls: "aq-stats" });
    stat(stats, "Correct", `${right} / ${this.results.length}`);
    stat(stats, "Confident misses", String(confidentMisses.length));
    stat(stats, "Guessed right", String(this.results.filter((r) => r.correct && r.confidence === "guess").length));

    const review = [...confidentMisses, ...this.results.filter((r) => !r.correct && r.confidence !== "sure")];
    if (review.length) {
      screen.createDiv({ cls: "aq-muted", text: "Look at these on your study pages (confident misses first):" });
      const list = screen.createDiv();
      const md = review
        .map((r) => `- ${r.item.concept.title}: ${pageLink(r.item.bank, r.item.concept) ?? r.item.version.cite}`)
        .join("\n");
      MarkdownRenderer.render(this.plugin.app, md, list, this.notePath, this);
    }
    screen.createDiv({ cls: "aq-muted", text: `Answers saved to ${this.plugin.logPath()}` });
    const again = screen.createEl("button", { text: "Back to review" });
    again.onclick = () => this.renderDashboard();
  }
}

// ---------- settings ----------

class QuizSettingTab extends PluginSettingTab {
  constructor(app: App, private plugin: AureliusQuiz) {
    super(app, plugin);
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();
    new Setting(containerEl)
      .setName("Vault root")
      .setDesc("Folder Aurelius publishes into. 'Test' while Aurelius is in test mode; empty when live. The answer log goes in <root>/Aurelius/log/.")
      .addText((t) =>
        t.setValue(this.plugin.settings.root).onChange(async (v) => {
          this.plugin.settings.root = v;
          await this.plugin.saveSettings();
        }),
      );
  }
}

// ---------- helpers ----------

function parseBlock(source: string): BlockOptions {
  const opts: BlockOptions = { course: "", week: null };
  for (const line of source.split("\n")) {
    const m = line.match(/^\s*(\w+)\s*:\s*(.*?)\s*$/);
    if (!m) continue;
    if (m[1] === "course") opts.course = m[2].toUpperCase();
    if (m[1] === "week") opts.week = m[2].toLowerCase() || null;
  }
  return opts;
}

function pageLink(bank: Bank, concept: Concept): string | null {
  if (!concept.link) return null;
  const target = [bank.page, concept.link.topic, concept.link.heading].filter(Boolean).join("#");
  return `[[${target}|${concept.link.heading ?? concept.link.topic}]]`;
}

function sourceLine(bank: Bank, concept: Concept, version: Version): string {
  const parts: string[] = [];
  const link = pageLink(bank, concept);
  if (link) parts.push(link);
  if (version.cite) parts.push(version.cite);
  return "Source: " + parts.join(" · ");
}

function shuffle<T>(xs: T[]): T[] {
  const a = [...xs];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

function stat(parent: HTMLElement, label: string, value: string) {
  const s = parent.createDiv({ cls: "aq-stat" });
  s.createDiv({ cls: "aq-stat-label", text: label });
  s.createDiv({ cls: "aq-stat-value", text: value });
}

function pill(parent: HTMLElement, text: string, cls = "") {
  parent.createEl("span", { text, cls: `aq-pill ${cls}` });
}

async function mkdirs(adapter: DataAdapter, dir: string) {
  let path = "";
  for (const part of dir.split("/")) {
    path = path ? `${path}/${part}` : part;
    if (!(await adapter.exists(path))) await adapter.mkdir(path);
  }
}

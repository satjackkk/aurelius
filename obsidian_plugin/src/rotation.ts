// Which version of a concept to ask: the one answered least often, so repeats test the idea, not the answer.

type Level = "easy" | "medium" | "hard";
interface Rotatable { id: string; level: Level; status: string }

interface Seen { count: number; last: string } // last: ISO time of the latest answer
export type History = Map<string, Seen>;

/** Order for versions never answered: start at medium. */
const FIRST: Record<Level, number> = { medium: 0, easy: 1, hard: 2 };

/** Answers per version id, from the text of answers.jsonl. Other line types and broken lines are skipped. */
export function readHistory(log: string): History {
  const history: History = new Map();
  for (const line of log.split("\n")) {
    if (!line.trim()) continue;
    let entry: { type?: string; version?: string; ts?: string } | null;
    try {
      entry = JSON.parse(line);
    } catch {
      continue;
    }
    if (entry?.type !== "answer" || !entry.version) continue;
    const seen = history.get(entry.version) ?? { count: 0, last: "" };
    const ts = entry.ts ?? "";
    history.set(entry.version, { count: seen.count + 1, last: ts > seen.last ? ts : seen.last });
  }
  return history;
}

/** Fewest answers first, then answered longest ago, then medium → easy → hard, then bank order. */
export function pickVersion<V extends Rotatable>(versions: V[], history: History): V {
  const seen = (v: V) => history.get(v.id) ?? { count: 0, last: "" };
  return versions
    .filter((v) => v.status === "active")
    .sort((a, b) => {
      const [x, y] = [seen(a), seen(b)];
      if (x.count !== y.count) return x.count - y.count;
      if (x.last !== y.last) return x.last < y.last ? -1 : 1;
      return FIRST[a.level] - FIRST[b.level];
    })[0];
}

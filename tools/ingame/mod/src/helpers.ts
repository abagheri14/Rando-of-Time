// What the tests read back from the driver's log lines (src/driver.ts).
import type { FakeGame } from "longshot/testing";
import type { Outcome } from "./driver.ts";

/** The driver's outcome for case `i`, once it's in the log; null until then. */
export function outcome(game: FakeGame, i: number): Outcome | null {
  const head = `rot case {"i":${i},`;
  const logs = game.logs;
  for (let k = logs.length - 1; k >= 0; k--) {
    const t = logs[k].text;
    if (!t.startsWith(head)) continue;
    try {
      return JSON.parse(t.slice(9)) as Outcome;
    } catch {
      return { i, status: "failed", why: `the driver's line came through cut short: ${t.slice(0, 120)}`,
        granted: [], side: null, owned: null, done: null };
    }
  }
  return null;
}

/** Whether the game's item is one of the names the plan allows ("Item_Dungeon_SmallKey*" takes any dungeon's). */
export function matches(item: string, accept: readonly string[]): boolean {
  return accept.some((a) => (a.endsWith("*") ? item.startsWith(a.slice(0, -1)) : item === a));
}

// What the tests read back from the driver's log lines (src/driver.ts).
import type { FakeGame } from "longshot/testing";
import type { Outcome, SignOutcome } from "./driver.ts";

/** The driver's outcome for chest `i`, once it's in the log; null until then. */
export function outcome(game: FakeGame, i: number): Outcome | null {
  return line(game, `rot case {"i":${i},`, i) as Outcome | null;
}

/** The driver's outcome for sign `i`, once it's in the log; null until then. */
export function signOutcome(game: FakeGame, i: number): SignOutcome | null {
  return line(game, `rot sign {"i":${i},`, i) as SignOutcome | null;
}

function line(game: FakeGame, head: string, i: number): Outcome | SignOutcome | null {
  const logs = game.logs;
  for (let k = logs.length - 1; k >= 0; k--) {
    const t = logs[k].text;
    if (!t.startsWith(head)) continue;
    try {
      return JSON.parse(t.slice(t.indexOf("{"))) as Outcome | SignOutcome;
    } catch {
      return { i, status: "failed", why: `the driver's line came through cut short: ${t.slice(0, 120)}`,
        granted: [], again: [], side: null, owned: null, done: null };
    }
  }
  return null;
}

/** Whether the game's item is one of the names the plan allows ("Item_Dungeon_SmallKey*" takes any dungeon's). */
export function matches(item: string, accept: readonly string[]): boolean {
  return accept.some((a) => (a.endsWith("*") ? item.startsWith(a.slice(0, -1)) : item === a));
}

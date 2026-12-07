// The seed's plain signs (src/cases.ts), one test each, in the driver's order. The driver reads each one twice
// (src/driver.ts); the first read has to give the item the spoiler puts there, and the second nothing.
import type { Tests, TestSpec } from "longshot/testing";
import { signs } from "../src/cases.ts";
import { matches, signOutcome } from "../src/helpers.ts";

const tests: Record<string, TestSpec> = {};
signs.forEach((s, i) => {
  tests[`sign ${String(i + 1).padStart(3, "0")} ${s.name}`] = {
    game: true,
    timeout: 60 * 60 * 4,
    run: async (game, assert) => {
      let n = 0; // (the log is read twice a second: a test has 5 ms a frame)
      const o = await game.waitFor(() => (++n % 30 === 0 ? signOutcome(game, i) : null), 60 * 60 * 4);
      if (o.status === "skipped") game.skip(o.why);
      assert.equal(o.status, "read", o.why);
      // ammo with no container for it gives what the seed says instead (a Blue Rupee or nothing), like a chest's
      const want = s.ammo && o.owned === false ? s.ammo.without : s.accept;
      const said = want === s.accept ? s.expect
        : `${want.join("/") || "nothing"}, since Link has no ${s.ammo!.owners[0]} yet`;
      assert.ok(want.length ? o.granted.some((g) => matches(g, want)) : o.granted.length === 0,
        `the first read gave ${o.granted.join(", ") || "nothing"}, and it should be ${said} (${s.note})`);
      assert.equal(o.again.length, 0, `reading it again gave ${o.again.join(", ")} (${s.note})`);
    },
  };
});

export default tests satisfies Tests;

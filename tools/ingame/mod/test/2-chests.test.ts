// The seed's chests (src/cases.ts), one test each, in the driver's order (grouped by map). The driver opens them
// (src/driver.ts); each test waits for its chest's outcome and checks that the game gave what the plan put there.
import type { Tests, TestSpec } from "longshot/testing";
import { chests } from "../src/cases.ts";
import { matches, outcome } from "../src/helpers.ts";

const tests: Record<string, TestSpec> = {};
chests.forEach((c, i) => {
  tests[`chest ${String(i + 1).padStart(3, "0")} ${c.name}`] = {
    game: true,
    timeout: 60 * 60 * 4,
    run: async (game, assert) => {
      let n = 0; // (the log is read twice a second: a test has 5 ms a frame)
      const o = await game.waitFor(() => (++n % 30 === 0 ? outcome(game, i) : null), 60 * 60 * 4);
      if (o.status === "skipped") game.skip(o.why);
      assert.equal(o.status, "opened", o.why);
      // ammo with no container for it turns into its Blue Rupee (the seed's setting), so that's what it gives then
      const want = c.ammo && o.owned === false ? c.ammo.without : c.accept;
      const said = want === c.accept ? c.expect : `${want.join("/")}, since Link has no ${c.ammo!.owners[0]} yet`;
      assert.ok(o.granted.some((g) => matches(g, want)),
        `it gave ${o.granted.join(", ") || "nothing"}, and it should be ${said} (${c.note})`);
    },
  };
});

export default tests satisfies Tests;

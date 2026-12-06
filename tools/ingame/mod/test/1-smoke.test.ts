// The seed loads: Link is in play on a map, and nothing of the test mod faulted on the way.
import type { Tests } from "longshot/testing";
import log from "longshot/log";

export default {
  "00 smoke: Link is in play": {
    game: true,
    run: async (game, assert) => {
      const s = game.state();
      const p = game.player();
      log.info(`rot smoke ${JSON.stringify({ state: s, life: p?.life, rupees: p?.rupees, pos: p?.position })}`);
      assert.equal(s.mode, "play", "the game isn't in play");
      assert.ok(s.map, "no map");
      assert.ok(p, "no Link");
      assert.equal(game.faults.length, 0, `the test mod faulted: ${JSON.stringify(game.faults)}`);
    },
  },
} satisfies Tests;

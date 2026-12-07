// The driver: takes Link to each chest of the seed (src/cases.ts) and opens it, one after another, then to each sign
// and reads it twice, and writes how each one went to the log for test/2-chests.test.ts and test/3-signs.test.ts.
//
// Why the mod does this and not the tests: Longshot's test mode runs the tests' code on its own, and the moves it
// makes from there (setPosition, setRotation) never reach Link. The same calls from the mod itself work.
import log from "longshot/log";
import items from "longshot/items";
import player from "longshot/player";
import actors from "longshot/actors";
import { pad } from "longshot/input";
import type { PadButton } from "longshot/input";
import { flags, frame, state } from "longshot/game";
import { destinations, travel } from "longshot/world";
import { chests, signs } from "./cases.ts";
import type { Chest, Sign, SignSpot, Spot } from "./cases.ts";

export interface Outcome {
  i: number;
  status: "opened" | "skipped" | "failed";
  why: string;
  granted: string[];       // what reached Link's inventory from the press on
  side: number | null;     // which side of the chest he opened it from (0: in front)
  owned: boolean | null;   // for ammo: whether Link had its container when he opened it
  done: boolean | null;    // flags.placement afterwards (this game build doesn't keep chests there: for the record)
}

export interface SignOutcome {
  i: number;
  status: "read" | "skipped" | "failed";
  why: string;
  granted: string[];       // what reached Link's inventory from the first read
  again: string[];         // and from the second
  side: number | null;     // which way round the sign he read it from (0: straight in front)
  owned: boolean | null;   // for ammo: whether Link had its container when he read it
}

const STAND = 1.1;               // metres from the chest's middle, where a player stands to open it
// Where Link tries to read a sign from: [degrees round from its front, metres from it]. Straight in front first, then a
// little to each side (a sign beside a door: there A may take the door), then behind and beside it in case its front
// is the other way. A read from anywhere but the front gives nothing and leaves the item there.
const READ_AT: [number, number][] = [[0, 1.0], [0, 1.6], [0, 2.3], [35, 1.3], [-35, 1.3], [180, 1.0], [180, 1.6],
  [90, 1.2], [-90, 1.2]];
const SIDES = [0, 90, 180, -90]; // which side of the chest to try: the one that worked most so far goes first
const wins: Record<number, number> = {};

// ---- frames ----

let tick = 0;
const waiting: { at: number; go: () => void }[] = [];
frame.on(() => {
  tick++;
  for (let i = waiting.length - 1; i >= 0; i--) {
    if (waiting[i].at <= tick) {
      waiting[i].go();
      waiting.splice(i, 1);
    }
  }
});

function frames(n: number): Promise<void> {
  return new Promise((go) => waiting.push({ at: tick + n, go }));
}

async function until(ok: () => boolean, most: number): Promise<boolean> {
  for (let i = 0; i < most; i++) {
    if (ok()) return true;
    await frames(1);
  }
  return ok();
}

const inPlay = () => state().mode === "play" && !state().loading;

/** Asks run.py (with --shots) for a screenshot now, named for the chest and `what`. */
function look(i: number, what: string) {
  log.info(`rot look ${JSON.stringify({ i, what })}`);
}

// ---- what Link checks and gets ----

const seen: { tick: number; checked?: string; granted?: string }[] = [];
items.checked.on((e) => {
  seen.push({ tick, checked: e.id });
  log.info(`rot checked ${JSON.stringify(e)}`);
});
items.granted.on((e) => {
  seen.push({ tick, granted: e.item });
  log.info(`rot granted ${JSON.stringify(e)}`);
});

// ---- the controller: only the driver's presses reach the game while it runs (a pad on the PC is ignored) ----

const held: Partial<Record<PadButton, number>> = {};
let padFilter: { off(): void } | null = null;

function takePad() {
  let named = false;
  padFilter = pad.intercept((d) => {
    const b = d.buttons as unknown as Record<string, boolean>;
    if (!named) {
      named = true;
      log.info(`rot pad ${Object.keys(b).join(",")}`); // (the names tap() can press)
    }
    for (const k of Object.keys(b)) b[k] = false;
    d.left.x = 0;
    d.left.y = 0;
    d.right.x = 0;
    d.right.y = 0;
    for (const [k, n] of Object.entries(held)) {
      if (n && n > 0) {
        b[k] = true;
        held[k as PadButton] = n - 1;
      }
    }
  }, { exclusive: true }) as unknown as { off(): void };
}

async function tap(button: PadButton, hold = 6) {
  held[button] = hold;
  await frames(hold + 2);
}

// ---- Link ----

function link() {
  return actors.list({ type: "Player", limit: 1 })[0] ?? null;
}

let lastMiss = "";

async function place(to: { x: number; y: number; z: number }): Promise<boolean> {
  for (let t = 0; t < 10; t++) {
    const took = player.setPosition(to);
    await frames(4);
    const p = player.state()?.position;
    if (p && Math.hypot(p.x - to.x, p.z - to.z) < 0.7) return true;
    lastMiss = `asked ${fmt(to)} (${took ? "taken" : "turned down"}, ${state().mode}), he's at ${p ? fmt(p) : "?"}`;
    await frames(10);
  }
  return false;
}

function fmt(p: { x: number; y: number; z: number }) {
  return `${p.x.toFixed(1)} ${p.y.toFixed(1)} ${p.z.toFixed(1)}`;
}

/** Text boxes and cutscenes: A and B in turn (Plus first in a cutscene, to skip it) until the game is back in play,
 * for up to `seconds`. Some chests start a long scene once their item is in (the Silver Gauntlets' one). */
async function unstick(seconds: number) {
  const end = tick + seconds * 60;
  for (let k = 0; tick < end && !inPlay(); k++) {
    await tap(state().mode === "movie" && k % 3 === 0 ? "plus" : k % 2 ? "b" : "a");
    await frames(20);
  }
}

function turn(yaw: number) {
  const l = link();
  if (l) actors.setRotation(l.actor, { yaw, pitch: 0, roll: 0 });
}

function around(x: number, y: number, z: number) {
  const near = actors.list({ near: { position: { x, y, z }, within: 8 }, nearest: true, limit: 8 });
  return near.map((a) => `${a.file} ${Math.hypot(a.position.x - x, a.position.z - z).toFixed(1)} m`)
    .join(", ") || "nothing";
}

function chestAt(x: number, y: number, z: number) {
  return actors.list({ near: { position: { x, y, z }, within: 2 }, nearest: true, limit: 16 })
    .some((a) => a.file.startsWith("Obj_TBox"));
}

// ---- one chest ----

async function arrive(i: number, c: Spot): Promise<string | null> {
  for (let t = 0; t < 4 && c.age && state().age !== c.age; t++) {
    const r = await player.setAge(c.age as "child" | "adult");
    if (!r.done) {
      if (t === 3) return `Link couldn't switch to ${c.age} (${r.why})`;
      await unstick(30);
      await frames(60 * 9); // one teleport or age switch every 8 s
      continue;
    }
    await frames(30);
    await until(inPlay, 60 * 90);
    await frames(60);
  }
  for (let t = 0; t < 6 && state().map !== c.map; t++) {
    const r = await travel(c.map);
    if (r.done) {
      await until(() => state().map === c.map && inPlay(), 60 * 90);
      await frames(60);
      look(i, "arrived");
    } else {
      log.info(`rot travel to ${c.map} turned down: ${r.why} (${state().mode})`);
      if (t === 0) look(i, "travel-turned-down");
      await unstick(45);
      await frames(60 * 4); // the game takes one travel every 8 s
    }
  }
  if (state().map !== c.map) return `Link couldn't get to ${c.map} (he's in ${state().map})`;
  return (await settle()) ? null : `a scene in ${c.map} didn't end (${state().mode})`;
}

async function open(i: number, c: Chest): Promise<Outcome> {
  let last: Outcome = { i, status: "skipped", why: "", granted: [], side: null, owned: null, done: null };
  for (const spot of c.spots) {
    last = await openAt(i, c, spot);
    if (last.status !== "skipped") break;
  }
  return last;
}

async function openAt(i: number, c: Chest, spot: Spot): Promise<Outcome> {
  const out: Outcome = { i, status: "failed", why: "", granted: [], side: null, owned: null, done: null };
  let from = tick;
  const since = () => seen.filter((s) => s.tick >= from);
  // (a chest's opening sends no items.checked in this game build: what it gives, or its flag, says it opened)
  const opened = () => since().some((s) => s.granted || s.checked === c.id) || flags.placement(c.id) === true;
  try {
    const away = await arrive(i, spot);
    if (away) return { ...out, why: away };
    from = tick; // (not what a scene on the way gave)
    if (flags.placement(c.id) === true) {
      return { ...out, status: "skipped", why: "the test save has it opened already" };
    }
    const [x, y, z] = spot.pos;
    for (const side of [...SIDES].sort((a, b) => (wins[b] ?? 0) - (wins[a] ?? 0))) {
      const a = ((spot.yaw + side) * Math.PI) / 180;
      if (!(await place({ x: x + Math.sin(a) * STAND, y: y + 0.15, z: z + Math.cos(a) * STAND }))) {
        out.why = `Link couldn't be put beside the chest: ${lastMiss}`;
        look(i, `place-failed-${side}`);
        await unstick(10);
        continue;
      }
      turn(spot.yaw + side + 180);
      if (!(await until(() => chestAt(x, y, z), 90))) {
        look(i, `no-chest-${spot.map}`);
        log.info(`rot near ${JSON.stringify({ i, map: spot.map, near: around(x, y, z) })}`);
        return { ...out, status: "skipped", why: spot.later
          ? `it only shows up once its room's enemies, switch or puzzle are done (not in the test save)`
          : `no chest there in ${spot.map}` };
      }
      if (c.ammo) out.owned = c.ammo.owners.some((o) => (items.held(o) ?? 0) > 0);
      await emptyWallet();
      // A every 40 frames for up to 12 s: it opens the chest, then moves the item's scene and text along (a big
      // item counts as given only once its text goes)
      look(i, `side-${side}`);
      for (let k = 0; k < 18 && !opened(); k++) {
        await tap("a");
        await until(opened, 40);
      }
      if (opened()) {
        out.side = side;
        wins[side] = (wins[side] ?? 0) + 1;
        break;
      }
    }
    if (!opened()) {
      look(i, "not-opened");
      return { ...out, why: out.why || "pressing A in front of it, behind it and at both sides didn't open it" };
    }
    // through the item's scene and its text
    for (let k = 0; k < 24; k++) {
      if (k >= 4 && inPlay() && since().some((s) => s.granted)) break;
      await tap("a");
      await frames(20);
    }
    await frames(30);
    return {
      ...out,
      status: "opened",
      why: "",
      granted: since().filter((s) => s.granted).map((s) => s.granted!).slice(0, 8),
      done: flags.placement(c.id),
    };
  } catch (e) {
    return { ...out, why: `the driver threw: ${e}` };
  }
}

// ---- one sign ----

// Each read starts with an empty wallet. A few dozen signs' rupees fill it, and then a rupee from a sign only says
// "Your wallet is stuffed", with no item to see.
async function emptyWallet(): Promise<void> {
  if ((player.state()?.rupees ?? 0) > 0 && player.set({ rupees: 0 })) await frames(2);
}

// Play has to hold for a moment first. Arriving can start a scene of its own (Saria on the Kokiri Forest bridge), and
// A pressed for a sign would only move that scene along.
async function settle(seconds = 90): Promise<boolean> {
  const end = tick + seconds * 60;
  let steady = 0;
  while (steady < 90 && tick < end) {
    if (inPlay()) {
      steady++;
      await frames(1);
    } else {
      steady = 0;
      await unstick(5);
    }
  }
  return steady >= 90;
}

// When the last readFrom pressed A: what was granted from then on came from the sign.
let pressedAt = 0;

/** Puts Link `dist` m from the sign on `side` (0: in front), facing it, and presses A until a scene starts. Then A
 * through the text and any item's scene until he's back in play. False when no scene started. */
async function readFrom(spot: SignSpot, side: number, dist: number): Promise<boolean> {
  const [x, y, z] = spot.pos;
  const a = ((spot.yaw + side) * Math.PI) / 180;
  if (!(await place({ x: x + Math.sin(a) * dist, y: y + 0.15, z: z + Math.cos(a) * dist }))) return false;
  turn(spot.yaw + side + 180);
  await frames(8);
  if (!(await settle())) return false;
  pressedAt = tick;
  for (let k = 0; k < 4 && inPlay(); k++) {
    await tap("a");
    await until(() => !inPlay(), 30);
  }
  if (inPlay()) return false;
  for (let k = 0; k < 40 && !inPlay(); k++) {
    await tap("a");
    await frames(20);
  }
  await unstick(20);
  await frames(30);
  return true;
}

async function read(i: number, s: Sign): Promise<SignOutcome> {
  let last: SignOutcome = { i, status: "skipped", why: "", granted: [], again: [], side: null, owned: null };
  for (const spot of s.spots) {
    last = await readAt(i, s, spot);
    if (last.status !== "skipped") break;
  }
  return last;
}

async function readAt(i: number, s: Sign, spot: SignSpot): Promise<SignOutcome> {
  const out: SignOutcome = { i, status: "failed", why: "", granted: [], again: [], side: null, owned: null };
  const got = (from: number) => seen.filter((e) => e.tick >= from && e.granted).map((e) => e.granted!).slice(0, 8);
  try {
    let at: [number, number] | null = null;
    for (const [side, dist] of READ_AT) {
      const away = await arrive(i, spot); // (again after each try: a door beside the sign may have taken him in)
      if (away) return { ...out, why: away };
      if (s.ammo && out.owned === null) out.owned = s.ammo.owners.some((o) => (items.held(o) ?? 0) > 0);
      await emptyWallet();
      if (!(await readFrom(spot, side, dist))) continue;
      look(i, `read-${side}-${dist}`);
      at = [side, dist];
      out.side = side;
      out.granted = got(pressedAt);
      if (out.granted.length) break;
    }
    if (at === null) {
      look(i, "not-read");
      log.info(`rot near ${JSON.stringify({ i, map: spot.map, near: around(...spot.pos) })}`);
      return { ...out, why: "pressing A all round it didn't start a scene" };
    }
    if (await arrive(i, spot)) return { ...out, why: "Link couldn't get back for the second read" };
    await emptyWallet();
    if (!(await readFrom(spot, at[0], at[1]))) return { ...out, why: "it didn't read a second time" };
    out.again = got(pressedAt);
    return { ...out, status: "read" };
  } catch (e) {
    return { ...out, why: `the driver threw: ${e}` };
  }
}

// ---- the run ----

async function run() {
  if (!chests.length && !signs.length) return;
  // the save loads, and the test mode's own start settles first
  let steady = 0;
  while (steady < 240) {
    await frames(1);
    steady = inPlay() ? steady + 1 : 0;
  }
  log.info(`rot destinations ${JSON.stringify(destinations())}`);
  takePad();
  for (let i = 0; i < chests.length; i++) {
    const o = await open(i, chests[i]);
    o.why = o.why.slice(0, 110); // (the tests read a log line's first 200 characters or so)
    log.info(`rot case ${JSON.stringify(o)}`);
  }
  for (let i = 0; i < signs.length; i++) {
    const o = await read(i, signs[i]);
    o.why = o.why.slice(0, 110);
    log.info(`rot sign ${JSON.stringify(o)}`);
  }
  padFilter?.off();
  log.info(`rot done ${chests.length + signs.length}`);
}

export function start() {
  run().catch((e) => log.info(`rot driver stopped: ${e}`));
}

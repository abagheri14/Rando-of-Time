"""In-game tests on Longshot 4.0: the game plays a seed by itself and checks it. No window, and nothing of yours is
touched.

  python tools/ingame/run.py SEED [--chests N|all] [--signs N|all|MAP] [--shots] [--save SLOT_FOLDER]
                             [--timeout SECONDS] [--longshot FOLDER]

SEED is a folder generate.py made, with make_patch's patch in it (plan.json and patch/). Longshot's test mode does the
playing: it loads a save, runs the tests in tools/ingame/mod/test (TypeScript, Longshot's own test API), writes the
results and quits. What the tests check:
- smoke: the seed's files load and Link gets into play.
- chests: Link goes to some of the seed's chests (6 unless --chests says otherwise, `all` for every one), opens each
  one, and the item the game hands him has to be the one the plan put there. The test mod walks him there itself
  (mod/src/driver.ts) and the tests read how each one went from its log.
- signs (with --signs): Link reads the seed's plain signs (the ones on the game's shared sign scene, Shuffle Signs)
  from the front, and each has to give its own item, and nothing when he reads it again. --signs takes a number, all,
  or a map's name (KokiriForest_Child) for that map's signs.

It all lives in <launcher folder>/rando-of-time/tests, away from your own profile and builds:
- game/: a copy of the game Longshot builds just for the tests (about 3 GB, once per Longshot version). It's built
  without upscalers, so it needs no licence you haven't accepted.
- profile/: the tests' own profile, made again each run: a copy of one save (your newest unless --save names a
  slot folder), default settings, nothing trusted.
- run/: this run's mods (the seed, and the test mod with its cases), the game's log and the results, and with --shots
  a screenshot of each item Link got (it talks to the game over Longshot's control bridge for those).

Seeds that change the game's code (the D-pad wheels, the map tracker in the game's map, unequipping) aren't covered
yet: the test copy of the game is built without any mod's code.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import longshot_game  # noqa: E402

TEMPLATE = os.path.join(TOOLS, "ingame", "mod")  # the test mod; run/ gets a copy with this run's cases
from cases import TEST_MOD  # noqa: E402
MARK = ".rando-of-time-tests.json"  # in each folder this tool makes: it only ever deletes folders holding it
PROFILE_NAME = "Rando of Time tests"
# Every test run: no window, no sound device, no Discord status
GAME_ENV = {"HOS_HEADLESS": "1", "HOS_AUDIO": "0", "HOS_SYSTEM_MODS_OFF": "discord"}


def say(*a):
    print(*a, flush=True)


def _json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _ours(d):
    return os.path.isfile(os.path.join(d, MARK))


def _fresh(d):
    """An empty folder at d. One that's there already goes only if this tool made it."""
    if os.path.lexists(d):
        if os.path.islink(d) or not _ours(d):
            sys.exit(f"Stopped: {d} is there and isn't a folder these tests made, so I'm leaving it alone")
        shutil.rmtree(d)
    os.makedirs(d)
    _mark(d)


def _mark(d, **info):
    with open(os.path.join(d, MARK), "w", encoding="utf-8") as f:
        json.dump(info, f)


def find_game(path):
    game = longshot_game.find(path) if path else None
    if not game:
        import romtools
        game = longshot_game.of_romfs(romtools.longshot_romfs())
    if not game or not game.builder or not os.path.isfile(game.builder):
        sys.exit("Stopped: these tests need Longshot 4.0 or later (its launcher folder: --longshot FOLDER)")
    if not game.nup or not os.path.isfile(game.nup):
        sys.exit(f"Stopped: Longshot's game file isn't where its profile says ({game.nup})")
    return game


def builder(game, *args, env=None, log=None, timeout=None):
    """Runs Longshot's builder. Its command always comes first: anything else in front of it makes the builder play
    your game instead."""
    assert args and not args[0].startswith("-"), args
    e = dict(os.environ, **GAME_ENV, **(env or {}))
    out = open(log, "w", encoding="utf-8") if log else subprocess.PIPE
    try:
        p = subprocess.run([game.builder, *args], cwd=game.version_dir, env=e, stdout=out, stderr=subprocess.STDOUT,
                           stdin=subprocess.DEVNULL, timeout=timeout, text=True, encoding="utf-8", errors="replace")
    finally:
        if log:
            out.close()
    return p


def builder_stamp(game):
    info = builder(game, "info").stdout or ""
    try:
        return json.loads(info[info.index("{"):]).get("version", {}).get("stamp")
    except ValueError:
        return None


def game_copy(game, home):
    """The tests' own build of the game: made the first time and again after a Longshot update."""
    d = os.path.join(home, "game")
    stamp = builder_stamp(game)
    have = _json(os.path.join(d, MARK)) or {}
    exe = os.path.join(d, "longshot-game.exe")
    if os.path.isfile(exe) and have.get("builder") == stamp and have.get("nup") == game.nup:
        return d
    say(f"building the tests' copy of the game into {d} (once per Longshot version, a few minutes)")
    if os.path.lexists(d):
        if os.path.islink(d) or not _ours(d):
            sys.exit(f"Stopped: {d} is there and isn't a folder these tests made, so I'm leaving it alone")
        shutil.rmtree(d)
    log = os.path.join(home, "game-build.log")
    p = builder(game, "dev", "build", "--game", game.nup, "--out", d, "--upscaler", "none", "--output", "json",
                log=log, timeout=3600)
    if p.returncode != 0 or not os.path.isfile(exe):
        sys.exit(f"Stopped: Longshot couldn't build the tests' copy of the game (exit {p.returncode}, its log: {log})")
    _mark(d, builder=stamp, nup=game.nup)
    return d


def newest_save(game):
    """Your newest save in any of the launcher's profiles (the Rando of Time one has none until you play a seed
    there). Only read."""
    best = None
    for prof in longshot_game.profiles_of(game.home) or [game.profile]:
        saves = os.path.join(prof, "saves", "save")
        for acct in os.listdir(saves) if os.path.isdir(saves) else []:
            for slot in os.listdir(os.path.join(saves, acct)):
                sav = os.path.join(saves, acct, slot, "progress.sav")
                if slot.startswith("slot_") and os.path.isfile(sav):
                    if best is None or os.path.getmtime(sav) > os.path.getmtime(os.path.join(best, "progress.sav")):
                        best = os.path.join(saves, acct, slot)
    return best


def make_profile(game, home, save):
    """The tests' profile: the game file, no mods of its own (test mode brings them), one copied save as slot 00."""
    d = os.path.join(home, "profile")
    _fresh(d)
    you = _json(os.path.join(game.profile, "profile.json")) or {}
    prof = {"v": 1, "name": PROFILE_NAME, "color": "#7F9D53", "version": os.path.basename(game.version_dir),
            "game": game.nup, "language": you.get("language") or "en-US", "mods": []}
    with open(os.path.join(d, "profile.json"), "w", encoding="utf-8") as f:
        json.dump(prof, f, indent=2)
    account = os.path.basename(os.path.dirname(os.path.abspath(save)))
    dst = os.path.join(d, "saves", "save", account, "slot_00")
    os.makedirs(dst)
    for fn in os.listdir(save):  # only reads your save
        src = os.path.join(save, fn)
        if os.path.isfile(src) and not os.path.islink(src):
            shutil.copyfile(src, os.path.join(dst, fn))
    return d


def seed_mod(romfs, seed, dest):
    """The seed as Longshot loads it: romfs/ with Longshot's PC wording in the texts, and the map switches (cheats/),
    the way tools/install.py puts it in a profile."""
    import install
    from romtools import Romfs
    patch = os.path.join(seed, "patch")
    # the file-select card's code comes with every seed, and no test needs it: the tests play without it
    if set(install.exefs_files(patch)) - {"rando_of_time_file_card.pchtxt"}:
        sys.exit("Stopped: this seed changes the game's code, and the tests' copy of the game has no mod code in it "
                 "yet. Test a seed without the D-pad wheels, the map tracker in the game's map and unequipping.")
    fs = Romfs(romfs, install.ORIGINAL)
    pc = _json(install.PC_TEXT)
    pc = pc["messages"] if pc else install.derive_pc_text(romfs)
    for rel, src in sorted(install.patch_files(patch).items()):
        raw = open(src, "rb").read()
        if os.path.normpath(rel).startswith("Mals" + os.sep) and rel.endswith(".Product.110.sarc.zs"):
            raw = install.pc_worded(fs, rel, raw, pc)
        out = os.path.join(dest, "romfs", rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "wb") as f:
            f.write(raw)
    for name, src in install.cheats_files(patch).items():
        os.makedirs(os.path.join(dest, "cheats"), exist_ok=True)
        shutil.copyfile(src, os.path.join(dest, "cheats", name))


def test_mod(dest, cases):
    """The test mod with this run's cases in src/cases.ts."""
    shutil.copytree(TEMPLATE, dest, ignore=shutil.ignore_patterns("types", "node_modules", "*.d.ts"))
    path = os.path.join(dest, "src", "cases.ts")
    text = open(path, encoding="utf-8").read()
    for name, items in cases.items():
        empty = f"export const {name}: readonly "
        at = text.index(empty)
        end = text.index("= [];", at) + len("= [];")
        text = text[:end - 3] + json.dumps(items, indent=1, ensure_ascii=False) + ";" + text[end:]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def results_file(game_dir, since):
    best = None
    for dp, _, fns in os.walk(game_dir):
        if "results.json" in fns and os.path.basename(dp) == "mod-tests" or \
                "results.json" in fns and "mod-tests" in dp.replace("\\", "/").split("/"):
            p = os.path.join(dp, "results.json")
            if os.path.getmtime(p) >= since and (best is None or os.path.getmtime(p) > os.path.getmtime(best)):
                best = p
    return best


def game_log(game_dir):
    for rel in (("diagnostics", "logs", "longshot_log.txt"), ("logs", "longshot_log.txt")):
        p = os.path.join(game_dir, *rel)
        if os.path.isfile(p):
            return p
    return None


def _safe(name):
    return "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name)[:60]


def watch(address, shots, stop):
    """While the game runs, over Longshot's control bridge (tools/ingame/bridge.py): a screenshot each time Link gets
    an item during the chests, named for the chest (shots/012-01-Item_Bomb.png is chest 12's first item), and one
    whenever the driver asks for a look (012-look-arrived.png)."""
    import bridge
    try:
        events = bridge.Bridge(address, wait=180)
        ask = bridge.Bridge(address, wait=30)
    except bridge.BridgeError as e:
        say(f"no screenshots: {e}")
        return
    events.subscribe(events=["log"], log="rot ")
    case, n, started = 0, 0, False
    try:
        while not stop.is_set():
            msg = events.line()
            if msg is None:
                break
            line = (msg.get("line") or "") if msg.get("event") == "log" else ""
            try:
                if "rot destinations " in line:
                    started = True
                elif "rot look " in line:
                    o = json.loads(line[line.index("rot look ") + 9:])
                    ask.shot(os.path.join(shots, f"{o.get('i', case) + 1:03d}-look-{_safe(o.get('what') or '')}.png"))
                elif "rot case " in line:
                    case, n = int(re.search(r'"i":(\d+)', line).group(1)) + 1, 0
                elif "rot granted " in line and started:
                    item = re.search(r'"item":"([^"]*)"', line)
                    n += 1
                    name = _safe(item.group(1) if item else "item")
                    ask.shot(os.path.join(shots, f"{case + 1:03d}-{n:02d}-{name}.png"))
            except (ValueError, AttributeError, bridge.BridgeError):
                continue  # (a line cut short, or one shot the game didn't take: the next one may still work)
    except (bridge.BridgeError, OSError):
        pass
    finally:
        events.close()
        ask.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("seed", help="a folder generate.py made, with its patch built")
    ap.add_argument("--chests", default="6", help="how many of the seed's chests to open, or all")
    ap.add_argument("--signs", default="0", help="how many of the seed's plain signs to read, all, or a map's name")
    ap.add_argument("--save", help="the slot folder to copy as the tests' save (default: your newest save)")
    ap.add_argument("--timeout", type=int,
                    help="seconds before the run is stopped (default: 10 min, plus 40 s a chest, 60 s a sign)")
    ap.add_argument("--longshot", help="Longshot's launcher folder (default: the one the tools find)")
    ap.add_argument("--shots", action="store_true", help="a screenshot of each item Link gets (run/shots/)")
    a = ap.parse_args()

    import cases as casemod
    game = find_game(a.longshot)
    romfs = longshot_game.export(game, log=say)
    home = os.path.join(game.home, longshot_game.SIDE, "tests")
    os.makedirs(home, exist_ok=True)
    seed = os.path.abspath(a.seed)
    if not os.path.isfile(os.path.join(seed, "plan.json")) or not os.path.isdir(os.path.join(seed, "patch")):
        sys.exit(f"Stopped: {seed} needs plan.json and patch/ (generate.py, then make_patch.py)")
    save = a.save or newest_save(game)
    if not save or not os.path.isfile(os.path.join(save, "progress.sav")):
        sys.exit("Stopped: no save to start from (play the game once, or name a slot folder with --save)")

    gdir = game_copy(game, home)
    prof = make_profile(game, home, save)
    run = os.path.join(home, "run")
    _fresh(run)
    mods = os.path.join(run, "mods")
    seed_mod(romfs, seed, os.path.join(mods, longshot_game.MOD_FOLDER))
    limit = None if a.chests == "all" else int(a.chests)
    sign_pick = None if a.signs == "all" else int(a.signs) if a.signs.isdigit() else a.signs
    cases = {"chests": casemod.chests(romfs, seed, limit) if limit != 0 else [],
             "signs": casemod.signs(romfs, seed, sign_pick) if sign_pick != 0 else []}
    test_mod(os.path.join(mods, TEST_MOD), cases)
    with open(os.path.join(run, "cases.json"), "w", encoding="utf-8") as f:
        json.dump(cases, f, indent=1)

    timeout = a.timeout or 600 + 40 * len(cases["chests"]) + 60 * len(cases["signs"])
    say(f"playing seed {os.path.basename(seed)} from a copy of {save}: {len(cases['chests'])} chest(s), "
        f"{len(cases['signs'])} sign(s)")
    start = time.time()
    exe = os.path.join(gdir, "longshot-game.exe")
    env = {"LONGSHOT_PROFILE": prof, "HOS_MOD_TESTS_TIMEOUT": str(timeout)}
    stop, watcher = threading.Event(), None
    if a.shots:
        import bridge
        address = bridge.pipe_name("tests")
        env.update(HOS_CONTROL=address, RX_VK_SHOT_W="960", RX_VK_SHOT_H="540")
        os.makedirs(os.path.join(run, "shots"))
        watcher = threading.Thread(target=watch, args=(address, os.path.join(run, "shots"), stop), daemon=True)
        watcher.start()
    try:
        p = builder(game, "game", exe, "--mod-tests", mods, log=os.path.join(run, "game.out"), env=env,
                    timeout=timeout + 120)
        code = p.returncode
    except subprocess.TimeoutExpired:
        code = None
    stop.set()
    if watcher:
        watcher.join(10)
    took = time.time() - start
    log = game_log(gdir)
    if log:
        shutil.copyfile(log, os.path.join(run, "longshot_log.txt"))
    res = results_file(gdir, start)
    if res:
        shutil.copyfile(res, os.path.join(run, "results.json"))
    report = casemod.report(_json(res) if res else None, os.path.join(run, "longshot_log.txt"), cases)
    for line in report["lines"]:
        say(line)
    # (the game itself exits 1 on every run: test mode counts the seed, which has no script, as a mod that didn't
    # start. So its exit code only says something when a test failed)
    why = ("the game ran past --timeout and got stopped; " if code is None
           else f"game exit {code}; " if report["failed"] else "")
    say(f"{report['passed']} passed, {report['failed']} failed, {report['skipped']} skipped in {took / 60:.1f} min"
        f" ({why}everything is in {run})")
    sys.exit(0 if res and report["failed"] == 0 else 1)


if __name__ == "__main__":
    os.environ.setdefault("PYTHONHASHSEED", "0")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()

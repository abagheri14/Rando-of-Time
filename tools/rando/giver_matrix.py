"""Put one item at every spot that takes it, build the whole mod and read it all back. Chests, pots, shops, scrubs, cows,
songs, fairies, people, minigames: each hands out some kinds of item its own way, and this finds the pairs that don't
work. The seed isn't meant to be played.

usage: python tools/rando/giver_matrix.py OUT_DIR SETTINGS [ITEM ...]      (no items: every kind in ITEMS)

Each item gets OUT_DIR/<item>, with the logs and a one-line verdict in OUT_DIR/results.txt. The flow check
(flow_problems) runs on every patch too: a call into an entry that isn't there and a preload list that names something
else both freeze an event without a word."""
import contextlib
import glob
import io
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, os.path.join(HERE, "tools", "rando"))

# one of each kind that's handed over its own way
ITEMS = ("Small Key (Forest Temple)", "Boss Key (Fire Temple)", "Map (Deku Tree)", "Compass (Jabu Jabus Belly)",
         "Progressive Hookshot", "Progressive Strength Upgrade", "Progressive Scale", "Progressive Wallet", "Bomb Bag",
         "Bow", "Slingshot", "Magic Meter", "Deku Nut Capacity", "Deku Stick Capacity", "Ocarina", "Zeldas Lullaby",
         "Bombs (5)", "Arrows (10)", "Deku Seeds (30)", "Bombchus (10)", "Deku Nuts (5)", "Deku Stick (1)",
         "Piece of Heart", "Heart Container", "Recovery Heart", "Rupees (200)", "Rupee (1)", "Bottle", "Rutos Letter",
         "Bottle with Big Poe", "Gold Skulltula Token", "Forest Medallion", "Kokiri Emerald", "Weird Egg",
         "Zeldas Letter", "Keaton Mask", "Cojiro", "Claim Check", "Gerudo Membership Card", "Kokiri Sword",
         "Biggoron Sword", "Mirror Shield", "Deku Shield", "Goron Tunic", "Iron Boots", "Fire Arrows", "Dins Fire",
         "Megaton Hammer", "Double Defense", "Stone of Agony", "Ice Trap", "Magic Bean", "Bombchus")

# what the forced seed can't have: the entries of items it took out, masks nobody can own, and chest sizes that were
# picked for the items the fill had put there
GONE = re.compile(r"GetPouchContent:Rando_(SR_Silver_\d+|IceTrapFool), which isn't there$")
FORCED = re.compile(r"mask button: .* isn't owned there$|appearance: .*: became \w+ but opens with ")


def force(world, name):
    """The item at every location whose rules take it (the plugins' own rules included). Returns how many."""
    from Item import ItemFactory
    count = 0
    for loc in world.get_locations():
        if loc.item is None or loc.locked or loc.type in ("Event", "Drop", "Hint", "HintStone") or \
                loc.item.type in ("Event", "Drop", "Shop"):
            continue
        item = ItemFactory(name, world)
        if loc.can_fill_fast(item):
            loc.item = item
            item.location = loc
            count += 1
    return count


def generate(out, settings, name):
    """Runs the generator with the item forced in after the fill (where generate asks no_savewarp)."""
    import generate as g
    import no_savewarp
    g.ootr()
    from Spoiler import Spoiler
    Spoiler.create_playthrough = lambda self: None  # nothing to play
    made = {}

    def check(world):
        made["spots"] = force(world, name)
        for m in g.plugins():  # it registers the trap scenes of its chests there
            if m.__name__.endswith("dungeons") and hasattr(m, "after_fill"):
                m.after_fill(world, world.settings)
        ap = sys.modules.get("parity.archipelago")
        if ap is not None and name in ap.PLACEHOLDER_NAMES:  # another player's item: each spot gets its foreign entry
            cfg = world.settings.remake[ap.SETTING]
            cls = next(c for c, n in ap.PLACEHOLDERS.items() if n == name)
            cfg["foreign"] = {loc.name: {"item": f"Item {k}", "player_name": "Matrix", "classification": cls,
                                         "location_id": 900000 + k}
                              for k, loc in enumerate(sorted((x for x in world.get_locations()
                                                              if x.item is not None and x.item.name == name),
                                                             key=lambda x: x.name))}
        return []
    no_savewarp.check = check
    sys.argv = ["generate.py", out, "--seed", "1", "--settings", settings]
    g.main()
    print(f"forced {name} at {made.get('spots')} spots")


def flow_problems(patch, romfs):
    """[problem] over the patch's event flows: calls into entries no flow has, and entry points whose preload list
    names an event that isn't a call or misses one the vanilla list wouldn't."""
    import romtools
    from evfl import Evfl
    fs = romtools.Romfs(romfs, os.path.join(HERE, "original"), [patch])
    own = romtools.Romfs(romfs, os.path.join(HERE, "original"))
    folder = "Event/EventFlow/"
    game = {os.path.basename(p) for p in glob.glob(os.path.join(romfs, folder, "*.bfevfl.zs"))}
    mod = {os.path.basename(p) for p in glob.glob(os.path.join(patch, folder, "*.bfevfl.zs"))}
    entries, bad = {}, []
    for n in game | mod:
        for fc in Evfl(fs.read(folder + n)).flowcharts:
            entries.setdefault(fc["name"], set()).update(fc["entry_points"])

    def calls(fc, start):
        seen, todo = set(), [start]
        while todo:
            i = todo.pop()
            if i is None or i >= len(fc["events"]) or i in seen:
                continue
            seen.add(i)
            e = fc["events"][i]
            todo += [e.get("next"), e.get("join")] + [c["next"] for c in e.get("cases") or []] + list(e.get("forks") or [])
        return {i for i in seen if fc["events"][i]["type"] in ("subflow", "subflow_switch")}
    from parity import archipelago as ap  # new files copied from a vanilla one keep its entries' preload lists
    copies = {f"{ap.CHEST_HOSTS[s]}.bfevfl.zs": f"{ap.CHEST_FILES[s]}.bfevfl.zs" for s in ap.CHEST_HOSTS}
    copies[f"{ap.FOUND_FILE}.bfevfl.zs"] = f"{ap.FOUND_SOURCE}.bfevfl.zs"
    for n in sorted(mod):
        src = n if n in game else copies.get(n)
        old = {fc["name"]: fc for fc in Evfl(own.read(folder + src)).flowcharts} if src in game else {}
        if src != n:  # the copy's flowchart has the new file's name
            old = {n.split(".")[0]: f for f in old.values()}
        for fc in Evfl(fs.read(folder + n)).flowcharts:
            for e in fc["events"]:
                if e["type"] == "subflow" and e["entry_point"] not in entries.get(e["flowchart"] or fc["name"], ()):
                    bad.append(f"{n} {e['name']} calls {e['flowchart'] or fc['name']}:{e['entry_point']}, which isn't there")
                    if GONE.search(bad[-1]):
                        bad.pop()
            for name, ep in fc["entry_points"].items():
                kinds = [fc["events"][j]["type"] if j < len(fc["events"]) else "nothing" for j in ep["sub_flow_events"]]
                bad += [f"{n}:{name} preloads a {k}" for k in kinds if k not in ("subflow", "subflow_switch")]
                missing = calls(fc, ep["main"]) - set(ep["sub_flow_events"])
                was = old.get(fc["name"])
                if missing and (was is None or name not in was["entry_points"]
                                or not calls(was, was["entry_points"][name]["main"])
                                - set(was["entry_points"][name]["sub_flow_events"])):
                    bad.append(f"{n}:{name} doesn't preload {[fc['events'][j]['name'] for j in sorted(missing)][:3]}")
    return bad


def run(out, settings, name, romfs):
    """Builds one item's mod. Returns its verdict line."""
    slug = re.sub(r"\W+", "_", name).strip("_").lower()
    d = os.path.join(out, slug)
    os.makedirs(d, exist_ok=True)
    env = dict(os.environ, PYTHONHASHSEED="0", PYTHONIOENCODING="utf-8")

    def step(args, log):
        with open(os.path.join(d, log), "w", encoding="utf-8") as f:
            return subprocess.run([sys.executable, *args], cwd=HERE, env=env, stdout=f, stderr=subprocess.STDOUT).returncode

    def last(log, match=None):
        lines = [x for x in open(os.path.join(d, log), encoding="utf-8").read().splitlines() if x.strip()]
        hits = [x for x in lines if match and re.search(match, x)]
        return (hits or lines or ["(no output)"])[-1][:300]
    if step([os.path.abspath(__file__), "--generate", d, settings, name], "generate.log"):
        return f"{name}: GENERATE FAILED: {last('generate.log')}"
    spots = last("generate.log", "^forced ")
    if step(["tools/make_patch.py", romfs, os.path.join(d, "patch"), os.path.join(d, "plan.json")], "patch.log"):
        return f"{name}: PATCH FAILED: {last('patch.log')} ({spots})"
    step(["tools/rando/in_game_check.py", d, romfs], "check.log")
    check = last("check.log")
    with contextlib.redirect_stdout(io.StringIO()):
        bad = flow_problems(os.path.join(d, "patch"), romfs)
    with open(os.path.join(d, "flow.log"), "w", encoding="utf-8") as f:
        f.write("\n".join(bad))
    problems = re.match(r"(\d+) problems", check)
    if not problems:
        return f"{name}: CHECK FAILED: {check} ({spots})"
    lines = open(os.path.join(d, "check.log"), encoding="utf-8").read().splitlines()
    left = int(problems.group(1)) - sum(bool(FORCED.search(x)) for x in lines)
    return (f"{name}: {'PROBLEMS' if left or bad else 'OK'}: {left} problems, {len(bad)} flow problems "
            f"({spots.replace('forced ', '')})")


def main(argv):
    if argv[:1] == ["--generate"]:
        return generate(*argv[1:])
    if len(argv) < 2:
        sys.exit(__doc__)
    import romtools
    romfs = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
    out, settings, items = argv[0], argv[1], argv[2:] or ITEMS
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "results.txt"), "a", encoding="utf-8") as f:
        for name in items:
            line = run(out, settings, name, romfs)
            print(line, flush=True)
            f.write(line + "\n")
            f.flush()


if __name__ == "__main__":
    main(sys.argv[1:])

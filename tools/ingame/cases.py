"""What the in-game tests check for a seed (tools/ingame/run.py), and how a run went.

chests(): the seed's chests, each with the map that places it, where it stands and which way it faces (from the
game's own map files), and the item the plan put in it. report(): the game's results.json plus what the test mod
wrote to the log, as lines for people.
"""
import json
import math
import os
import re
import sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(TOOLS)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

TEST_MOD = "rot-tests"  # the test mod's folder (run.py), so its id is local/rot-tests


def _level_of(rel):
    """Banc/KokiriForest/KokiriForest_Child_Dynamic.bcett.byml.zs -> KokiriForest_Child, the map's name in the game
    (what its teleport and game.state().map use)."""
    name = rel.rsplit("/", 1)[-1].split(".")[0]
    return re.sub(r"_(Dynamic|Static)$", "", name)


def _age_of(level):
    return "child" if level.endswith("_Child") else "adult" if level.endswith("_Adult") else None


def facing(rotate):
    """Which way an actor faces on the ground, in degrees (0 toward +z, 90 toward +x), from its map entry's Rotate
    (radians about x, y and z). Many chests are stored flipped, [pi, y, pi], which faces 180 - y, not y."""
    a, b, c = (float(v) for v in (rotate or [0, 0, 0]))
    fx = math.cos(a) * math.sin(b) * math.cos(c) + math.sin(a) * math.sin(c)
    fz = math.cos(a) * math.cos(b)
    return round(math.degrees(math.atan2(fx, fz)), 2)


def placements(romfs, areas):
    """{placement hash: [(map, [x, y, z], yaw in degrees, actor file)]} for every actor of the areas' map files."""
    from romtools import Romfs, byml_load, game_listdir
    fs = Romfs(romfs)
    out = {}
    for area in sorted(areas):
        for fn in sorted(game_listdir(romfs, f"Banc/{area}")):
            if not fn.endswith(".bcett.byml.zs"):
                continue
            rel = f"Banc/{area}/{fn}"
            level = _level_of(rel)
            if level.startswith("Demo_"):  # the ending's stage sets, not places Link goes
                continue
            for a in byml_load(fs.read(rel))[0].get("Actors") or []:
                h = a.get("Hash")
                if h is None:
                    continue
                pos = [round(float(v), 3) for v in (a.get("Translate") or [0, 0, 0])]
                out.setdefault(str(int(h)), []).append((level, pos, facing(a.get("Rotate")), a.get("Gyaml") or ""))
    return out


def accepted(item):
    """The item names the game may hand Link for a plan's item: a progressive item gives one of its tiers, and the
    plan's generic dungeon key is the dungeon's own (a trailing * matches any end)."""
    import progressive
    tiers = (progressive.PROGRESSIVE.get(item) or {}).get("tiers")
    if tiers:
        return list(tiers)
    if item in ("Item_Dungeon_SmallKey", "Item_Dungeon_BossKey", "Item_Dungeon_Map", "Item_Dungeon_Compass"):
        return [item + "_*"]
    return [item]


def ammo_switch(reward):
    """{"ammo": ...} for a chest whose ammo turns into its Blue Rupee when Link has no container for it (the plan's
    Drop__RandoAmmo keys, tools/rando/drops.py): the items that count as owning the container, and what it gives
    without one. {} for any other chest."""
    extra = reward.get("extra") or {}
    if "Drop__RandoAmmoNo" not in extra:
        return {}
    sys.path.insert(0, os.path.join(TOOLS, "rando"))
    from parity import _ammo
    owners = _ammo.owners_of(extra.get("Drop__RandoAmmo") or reward.get("item") or "") or []
    return {"ammo": {"owners": owners, "without": accepted(extra["Drop__RandoAmmoNo"])}}


def chests(romfs, seed, limit=None):
    """The seed's chests as test cases, grouped by map (child maps first, then adult, then the dungeons) so the
    game loads each map once. With a limit, one chest from each of that many maps, picking ones that are always there
    (a _NoBake chest only shows up once its room's enemies, switch or puzzle are done, so the test save won't have
    most of them)."""
    plan = json.load(open(os.path.join(seed, "plan.json"), encoding="utf-8"))
    rewards = {loc: r for loc, r in (plan.get("rewards") or {}).items() if "/chest/" in loc}
    areas = {loc.split("/", 1)[0] for loc in rewards}
    where = placements(romfs, areas)
    by_map = {}
    for loc, r in sorted(rewards.items()):
        h = loc.rsplit("/", 1)[-1]
        spots = [s for s in where.get(h, []) if s[3].startswith("Obj_TBox")]
        if not spots:
            continue
        # a chest in both ages' maps is tried as a child first (where the save most likely is), then as an adult:
        # some only show up in one age's map
        spots = sorted(spots, key=lambda s: (_age_of(s[0]) != "child", s[0]))
        note = r.get("note") or loc
        by_map.setdefault(spots[0][0], []).append({
            "name": note.split(":", 1)[0], "id": f"{int(h):016x}",
            "spots": [{"map": m, "age": _age_of(m), "pos": p, "yaw": y, "later": g.endswith("_NoBake")}
                      for m, p, y, g in spots],
            "expect": r.get("item") or "", "accept": accepted(r.get("item") or ""), "note": note,
            **ammo_switch(r)})
    order = sorted(by_map, key=lambda m: ({"child": 0, "adult": 1}.get(_age_of(m), 2), m))
    if limit is None:
        return [c for m in order for c in by_map[m]]
    always = lambda c: not all(s["later"] for s in c["spots"])
    order = sorted(order, key=lambda m: not any(always(c) for c in by_map[m]))  # (stable: keeps the age order)
    return [next((c for c in by_map[m] if always(c)), by_map[m][0]) for m in order[:limit]]


def _log_lines(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return [ln.rstrip("\n") for ln in f if "rot " in ln]
    except OSError:
        return []


def report(results, log_path, cases):
    """{"lines", "passed", "failed", "skipped"} from the game's results.json (None when the run didn't finish)."""
    lines, n = [], {"passed": 0, "failed": 0, "skipped": 0}
    if not results:
        lines.append("the game wrote no results: it didn't finish (see longshot_log.txt in the run folder)")
        tail = _log_lines(log_path)[-15:]
        lines += ["  " + t for t in tail]
        return {"lines": lines, **n, "failed": 1}
    for mod in results.get("mods") or []:
        if mod.get("error") and not mod.get("tests") and mod.get("mod") != "local/" + TEST_MOD:
            continue  # the seed: files and cheats, no script, so test mode lists it as a mod that didn't start
        if mod.get("error"):
            lines.append(f"FAIL  {mod.get('mod')}: didn't start: {mod['error']}")
            n["failed"] += 1
        for t in mod.get("tests") or []:
            st = t.get("status")
            key = "passed" if st == "passed" else "skipped" if st == "skipped" else "failed"
            n[key] += 1
            mark = {"passed": "ok   ", "skipped": "skip "}.get(key, "FAIL ")
            msg = f": {t['message']}" if t.get("message") else ""
            lines.append(f"{mark} {t.get('name')}{msg}")
    return {"lines": lines, **n}

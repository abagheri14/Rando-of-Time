"""Checks a seed's dungeon icons (the tracker in the game's own map, rando/native_tracker.py) against the game's own
floors, rooms and drawings (dungeon_maps.py). For every floor of every dungeon it lists:
- icons on a floor their room isn't drawn on. The room is the placement's DefaultDungeonRoomIndex; for a room the map
  doesn't draw (the boss room, hidden rooms) it's the drawn room you go in from. The floor the game's own lists give
  a chest, a skull or a heart counts too (dungeon_maps.Dungeon.game_floor).
- icons off the floor's drawing (the drawing every state of the floor has: a web burnt or not, water up or down).
- icons on the drawing but outside their room's part of it (when the room has a part on that floor).
Then the dungeon checks with no icon, each with why (the plan's left_out_checks), and the checks of the places with no
map of their own (Gerudo Training Ground, Ganon's Castle) that show on a field map at their door. The three lists
have to be empty, and so does the list of checks with no icon and no reason; anything there ends it with exit code 1.

  python tools/tracker/dungeon_map_audit.py OUT_DIR [-v]     -v: every floor's icon count too
"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _p in (os.path.join(HERE, "tools"), os.path.join(HERE, "tools", "rando"), os.path.join(HERE, "tools", "tracker")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import dungeon_maps  # noqa: E402
import native_tracker  # noqa: E402


def _entries(plan):
    """{list path: icons} the plan adds to MapParam."""
    out = {}
    for op in plan.get("byml") or []:
        if op.get("note") == "native tracker":
            for path, v in op["add_entries"].items():
                out[path] = v["values"]
    return out


def expected_room(d, hash_):
    """The drawn room an icon of placement hash_ belongs to, or None if the placement says no room."""
    r = d.room_of(hash_)
    if r is not None and d.undrawn(r):
        found = d.doorway(r)
        r = found[0] if found else None
    return r


def audit(out_dir):
    """(problems, notes, counts): problems are the lines that have to be empty."""
    plan = json.load(open(os.path.join(out_dir, "plan.json"), encoding="utf-8"))
    tracker = json.load(open(os.path.join(out_dir, "tracker.json"), encoding="utf-8"))
    mapparam = dungeon_maps.map_param()
    entries = _entries(plan)
    checks = tracker["checks"]
    recs = native_tracker.check_records(tracker, plan, mapparam)
    by_hash = collections.defaultdict(set)
    for name, rows in recs.items():
        for r in rows:
            if r.get("hash") is not None:
                by_hash[str(r["hash"])].add(name)

    def label(v):
        n = v["GameDataHashName"]
        if n.startswith("RandoMap_"):
            return checks[int(n.split("_")[1])]["name"]
        if n.startswith("RandoMapHint_"):
            return "hinted Gossip Stone " + n.split("_")[1]
        return " / ".join(sorted(by_hash.get(str(v["InstanceID"]), {n})))

    wrong, off, other, counts = [], [], [], collections.Counter()
    for path, values in sorted(entries.items()):
        if ".Floor." not in path:
            continue
        level, _, fi, _ = path.split(".")
        fi = int(fi)
        d = dungeon_maps.dungeon(level)
        where = f"{level} {d.names[fi]}"
        if not d.has_art(fi):
            off.extend(f"{where}: {label(v)} (the game draws no map for this floor)" for v in values)
            continue
        counts[where] += len(values)
        for v in values:
            px, py = d.project(v["Trans"])
            room = expected_room(d, v["InstanceID"])
            floors = d.room_floors(room)
            if floors and fi not in floors and d.game_floor(v["InstanceID"]) != fi:
                wrong.append(f"{where}: {label(v)} (room {room} is on {', '.join(d.names[i] for i in floors)})")
            area = d.room_area(fi, room)
            cx, cy = int(px // dungeon_maps.CELL), int(py // dungeon_maps.CELL)
            if not d.drawn(fi, px, py):
                off.append(f"{where}: {label(v)} at map ({px:.0f}, {py:.0f})")
            elif area is not None and not (0 <= cy < area.shape[0] and 0 <= cx < area.shape[1] and area[cy, cx]):
                other.append(f"{where}: {label(v)} (room {room}, drawn as {sorted(d.rooms_at(fi, px, py))})")
    # the dungeon checks with no icon, and why
    dungeons = {lv for lv, p in mapparam.items() if p.get("Floor")}
    why = {name: reason for reason, names in ((plan.get("_native_tracker") or {}).get("left_out_checks") or {}).items()
           for name in names}
    shown_names = {v["GameDataHashName"] for vs in entries.values() for v in vs}
    shown_objects = {int(v["InstanceID"]) for vs in entries.values() for v in vs
                     if v.get("HeartPieceHash0") == native_tracker.OBJECT_MARK}
    on_field = collections.Counter()  # a place with no map of its own: its checks on the field map, at its door
    for path, vs in entries.items():
        if ".Floor." not in path:
            for v in vs:
                for name in by_hash.get(str(v["InstanceID"]), ()):
                    lv = next((r["level"] for r in recs.get(name, []) if str(r.get("hash")) == str(v["InstanceID"])),
                              None)
                    d = dungeon_maps.dungeon(lv) if lv else None
                    if d is not None and not d.has_art():
                        on_field[f"{lv} on {path.split('.')[0]}"] += 1
    no_icon, unexplained = collections.defaultdict(list), []
    for n, c in enumerate(checks):
        rows = [r for r in recs.get(c["name"], []) if r.get("level") in dungeons and r.get("pos")]
        if not rows:
            continue
        if native_tracker.EXP_NAME.format(n) in shown_names or any(
                str(r.get("hash", "")).isdigit() and int(r["hash"]) in shown_objects for r in rows):
            continue
        if c["name"] in why:
            no_icon[why[c["name"]]].append(c["name"])
        else:
            unexplained.append(f"{rows[0]['level']}: {c['name']}")
    no_spot = [n for reason, names in no_icon.items() if reason.startswith("no spot") for n in names]
    problems = ([f"wrong floor: {x}" for x in wrong] + [f"off the drawing: {x}" for x in off]
                + [f"in another room's part of the drawing: {x}" for x in other]
                + [f"no icon, no reason: {x}" for x in unexplained])
    notes = [f"{k}, at its door: {n} icons" for k, n in sorted(on_field.items())]
    notes += [f"no icon, {reason}: {len(names)}" + (f" ({', '.join(names[:4])}{', ...' if len(names) > 4 else ''})")
              for reason, names in sorted(no_icon.items())]
    notes += [f"checks with no spot on any map: {', '.join(no_spot)}"] if no_spot else []
    return problems, notes, counts


def main():
    out = sys.argv[1]
    problems, notes, counts = audit(out)
    if "-v" in sys.argv:
        for where, n in sorted(counts.items()):
            print(f"{where}: {n} icons")
    for line in notes:
        print(line)
    for line in problems:
        print("PROBLEM", line)
    print(f"{sum(counts.values())} icons on {len(counts)} dungeon floors, {len(problems)} problems")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()

"""No Logic (logic_rules "none"), with what OOTRR's No Logic adds to it, done our way.

No Logic is OoTR's own: the fill runs with every location, exit and event rule as True, so any item can land anywhere
the placement rules allow (dungeon items in their dungeons, shop items on shop slots, songs on song spots while songs
stay on songs). Nothing checks that the seed can be beaten.

Our plugins read rules again when they add or change spots (pots, souls, story gates, chest groups). OoTR doesn't
read a single rule under No Logic, and those reads would put bits of real logic back. So under No Logic
parse_spot_rule leaves the rule open. The one rule it still reads is a plain "False": a spot or exit we made that
the game doesn't have (a glitch route that's off, say) stays shut, since no item should go somewhere that isn't there.

Ensure No Locked-Out Items (remake_no_logic_lockout_guard, OOTRR's no_logic_lockout_guard, off by default). After
the fill we look at it with the real glitchless rules (real_logic). An item is locked out when its spot can be reached
with every other item in hand, but not without it: the Song of Storms in a Song of Storms grotto, the last Strength
upgrade behind the boulder it lifts, Epona's Song at a cow that wants it. We do two things better than OOTRR:
  - copies count together. The player gets every other item, then picks the item's copies up one by one from the
    spots they reach. Two Hookshot copies that each sit behind the other are caught, where taking away one copy at
    a time misses them.
  - a locked item first swaps with junk at a spot the player reaches without it, keeping every placement rule
    (no_vanilla's checks: dungeon items stay in their dungeon, songs on song spots, shop and priced slots untouched,
    Key Item Locations' junk-only spots stay junk). Only what can't be fixed that way sends the fill back for
    another go (the generator's 20 tries, like OOTRR's 20).
A spot out of reach even with everything isn't a lockout of its own item. That's what No Logic is for.

The game side (plan). With No Logic the player may need a way the game only gives the other age:
  - with entrances shuffled, the child-only invisible walls on the Forest Temple porch and in its gate corridor never
    show up, and neither do the crater's walls and boulders on the child's way to the Fire Temple (the entrance
    plugin's fix for shuffled dungeons)
  - the adult walks into the Deku Tree. That's the entrance plugin's doorway fix too: its trigger moves out in front
    of the wall and the arrival back out of its reach. OOTRR takes the wall and the debris away instead. Ours leaves
    the tree looking like it does.
  - the Water Temple can be left without a Scale or Iron Boots. The exit trigger in the flooded tunnel reaches up to
    the surface and out to just under the arch, and coming in from the lake puts Link on the dry platform at the
    stairs, not on the tunnel floor (where he'd float into the ceiling without boots)
  - the adult walks into the Bottom of the Well. The well's trigger moves from behind the child's crawlspace to the
    tunnel mouth, the arrival out to the well floor, and Navi's "too small" stop at the mouth is gone. Both adult
    Kakariko maps get it.
The arrival rows go in both arrival tables (the base game's and the Master Quest DLC's copy, AoC1/, which the game
reads when the DLC is there). What we leave out of OOTRR's:
  - the adult well full of the child's water until the child drains it. That makes the game match OoTR's picture of
    the well, it doesn't open anything, and it needs new water baked into the area's collision tiles. Without it the
    adult walks in whenever, which under No Logic only gives the player another way.
"""
import random
import re
from contextlib import contextmanager

KEY = "remake_no_logic_lockout_guard"
OOTRR_KEY = "no_logic_lockout_guard"
DEFAULT = False
NO_LOGIC = "none"
EVENTS = ("Event", "Drop")
SHUT = re.compile(r"^\(*\s*False\s*\)*$")

STARTS = ("Banc/BancBasedResource/StartPos.byml.zs", "AoC1/Banc/BancBasedResource/StartPos.byml.zs")
CHILD_NEVER = {"FlagName": "Sequence_IsChildhood", "IsCheckLazy": False, "IsNegation": True}  # child maps only
ADULT_NEVER = {"FlagName": "Sequence_IsChildhood", "IsCheckLazy": False, "IsNegation": False}  # adult maps only
# The Forest Temple's child-only walls: the top of the broken stairs, and the gate corridor up to the door
FOREST_WALLS = (("Banc/SacredForestMeadow/SacredForestMeadow_Child_Dynamic.bcett.byml.zs", "16852750932779465735"),
                ("Banc/SacredForestMeadow/SacredForestMeadow_Child_Static.bcett.byml.zs", "12203467064146293105"))
WALL = "FldObj_AirWall_Player_Unridable"
# The Water Temple's way out to the lake: the exit Area (Static, under the entrance's own AI group), the anchor the
# level change walks Link to, and the two lake arrivals (Dynamic StartPos actors and the arrival table's rows)
WATER = {"static": "Banc/WaterTemple/WaterTemple_Static.bcett.byml.zs",
         "dynamic": "Banc/WaterTemple/WaterTemple_Dynamic.bcett.byml.zs",
         "area": "13231211705367337517", "area_was": ([-4.5, 114.10709, 52.461983], [5.0, 7.5662365, 5.0]),
         "area_at": [-4.5, 114.10709, 42.0], "area_scale": [7.0, 12.9, 7.5],
         "go": "2845211658311050160", "go_at": [-4.5, 122.0, 41.5],
         "starts": (("4257320464749626379", "WaterTemple_FromLakeHylia"),
                    ("413157923610699624", "WaterTemple_FromLakeHylia_Air")),
         # the dry platform at the stairs: the map's own default arrival (the arrival table's unnamed row)
         "platform": [-4.500004768371582, 124.24575805664062, 31.360000610351562]}
# The well: per adult Kakariko map, the entrance Area and anchor (Static), the "too small" stop at the tunnel mouth
# (Tunnel_AdultAttention_Prefab's two actors, Static) and the arrivals from the dungeon (Dynamic and the table)
WELL_AREA = [-15.3, 84.19414, 44.86075]  # the tunnel mouth (the child's first crawl hole is at x -14.2)
WELL_GO = [-14.9, 85.19414, 44.86075]  # just short of the mouth, where an adult stands
WELL_ARRIVE = [-20.5, 85.19414, 44.5]  # the corridor floor between the shaft and the mouth, clear of the Area
WELL = ({"map": "KakarikoVillage_Adult",
         "static": "Banc/KakarikoVillage/KakarikoVillage_Adult_Static.bcett.byml.zs",
         "dynamic": "Banc/KakarikoVillage/KakarikoVillage_Adult_Dynamic.bcett.byml.zs",
         "area": "14875603551874617211", "go": "9109176593027020394",
         "attention": ("15147911000126096535", "15594010740033187951"),
         "starts": (("7312712293357386530", "Kakariko_WellSide"), ("11626817094151681215", "EntrancePos"))},
        {"map": "KakarikoVillage_Adult_Alternative",
         "static": "Banc/KakarikoVillage/KakarikoVillage_Adult_Alternative_Static.bcett.byml.zs",
         "dynamic": "Banc/KakarikoVillage/KakarikoVillage_Adult_Alternative_Dynamic.bcett.byml.zs",
         "area": "13611970591691502616", "go": "3184781314088524781",
         "attention": ("11975701282154747922", "16771934447400447146"),
         "starts": (("3932003438291556135", "Kakariko_WellSide"), ("17578215438810604121", "EntrancePos"))})

_notes = {}


def OPEN(state, **kwargs):  # No Logic's rule for every spot
    return True


def _value(settings):
    return (getattr(settings, "remake", None) or {}).get(KEY, DEFAULT)


def on(settings):
    return getattr(settings, "logic_rules", None) == NO_LOGIC


def guarded(settings):
    return on(settings) and _value(settings) is True


def check(settings):
    v = _value(settings)
    if not isinstance(v, bool):
        return [f"{KEY} is true or false, not {v!r}"]
    if v and not on(settings):
        return [f"{KEY} only applies with logic_rules 'none' (No Logic), where nothing else checks the fill"]
    return []


def install():
    """Under No Logic our plugins' rule reads leave the rule open, except a plain "False" (see the docstring)."""
    import RuleParser
    cls = RuleParser.Rule_AST_Transformer
    if getattr(cls.parse_spot_rule, "remake_no_logic", False):
        return
    original = cls.parse_spot_rule

    def parse_spot_rule(self, spot, _original=original):
        if not on(self.world.settings):
            return _original(self, spot)
        if SHUT.match((spot.rule_string or "").split("#", 1)[0].strip()):
            return _original(self, spot)
        shut = {self.rule_cache.get("NameConstant(False)"), self.rule_cache.get("Constant(False)")} - {None}
        if spot.access_rule in shut:  # a route opened what was shut: back to No Logic's open rule
            spot.set_rule(OPEN)
            spot.never = False
    parse_spot_rule.remake_no_logic = True
    cls.parse_spot_rule = parse_spot_rule


# The real rules, for the guard

def _both(real, extra):
    def rule(state, **kwargs):
        return real(state, **kwargs) and all(r(state, **kwargs) for r in extra)
    return rule


@contextmanager
def real_logic(world):
    """Every spot of `world` under its real (glitchless) rule for the length of the block, the rules other code added
    on top (shop wallets, entrance age tags) still on. Sub-rules (here(), at()) get their events while it lasts."""
    parser = world.parser
    shut = {parser.rule_cache.get("NameConstant(False)"), parser.rule_cache.get("Constant(False)")} - {None}
    saved, before = [], {id(r): list(r.locations) for r in world.regions}
    try:
        for region in world.regions:
            for spot in list(region.locations) + list(region.exits):
                text = getattr(spot, "rule_string", None)
                if text is None or spot.never:
                    continue
                real = parser.parse_rule(text.split("#", 1)[0].strip(), spot)
                extra = [r for r in spot.access_rules if r not in shut and r is not OPEN]
                saved.append((spot, spot.access_rule))
                spot.access_rule = _both(real, extra) if extra else real
        parser.create_delayed_rules()
        world._cached_locations = []
        yield
    finally:
        for spot, rule in saved:
            spot.access_rule = rule
        for region in world.regions:
            keep = before.get(id(region))
            if keep is not None and len(region.locations) != len(keep):
                region.locations[:] = keep
        world._cached_locations = []


def _search(world, hand, sweep):
    from Search import Search
    s = Search([world.state])
    for item in hand:
        s.collect(item)
    s.collect_locations(sweep)
    return s


def lockouts(world):
    """Under real_logic: ([(location, item)] locked out, {item name: its search}). See the docstring."""
    from Search import Search
    filled = [loc for loc in world.get_locations() if loc.item is not None]
    events = [loc for loc in filled if loc.type in EVENTS]
    held = [loc for loc in filled if loc.type not in EVENTS and loc.item.advancement]
    plain = Search([world.state])  # nothing a plain run reaches can be behind itself
    plain.collect_locations(events + held)
    whole = _search(world, [loc.item for loc in held], events)  # what can be reached at all
    whole.visit_locations(held)
    names = sorted({loc.item.name for loc in held if not loc.locked and not plain.visited(loc) and whole.visited(loc)})
    bad, reach = [], {}
    for name in names:
        copies = [loc for loc in held if loc.item.name == name]
        s = _search(world, [loc.item for loc in held if loc.item.name != name], events + copies)
        reach[name] = s
        bad += [(loc, loc.item) for loc in copies if not loc.locked and not s.visited(loc) and whole.visited(loc)]
    return bad, reach


def _pending(loc):
    from Location import DisableType
    return getattr(loc, "disabled", None) == DisableType.PENDING


def _repair(world, settings, bad, reach):
    """Swaps each locked item with junk at a spot reached without it. -> [(item, from, to)]"""
    import no_vanilla
    shop, songs = no_vanilla._shop.get(id(world), {}), no_vanilla._song_spots(world, settings)
    spots = [m for m in world.get_locations() if no_vanilla._movable(m) and m.name not in shop and m.price is None]
    moved = []
    for loc, x in bad:
        if loc.item is not x or loc.name in shop or not no_vanilla._movable(loc):
            continue
        s = reach[x.name]
        cands = [m for m in spots if m is not loc and not m.item.advancement and (m in songs) == (loc in songs)
                 and not _pending(m) and no_vanilla._takes(m, x) and no_vanilla._takes(loc, m.item)
                 and s.spot_access(m)]
        if not cands:
            continue
        m = random.choice(cands)
        no_vanilla._place(loc, m, x, m.item, False)  # the junk to loc, x to m
        moved.append((x.name, loc.name, m.name))
    return moved


def _named(pairs):
    out = ", ".join(f"{item.name} at {loc.name}" for loc, item in pairs[:3])
    return out + (f" and {len(pairs) - 3} more" if len(pairs) > 3 else "")


def check_fill(world, settings):
    """The lockout guard, on the final placements (generate calls it after every plugin's after_fill)."""
    _notes.pop(id(world), None)
    if not guarded(settings):
        return
    from Fill import ShuffleError
    with real_logic(world):
        bad, reach = lockouts(world)
        moved = _repair(world, settings, bad, reach) if bad else []
        if moved:
            bad, _ = lockouts(world)
    if bad:
        raise ShuffleError(f"No Logic lockout guard: {_named(bad)} sit behind themselves")
    notes = [f"Ensure No Locked-Out Items: {item} moved from {a} to {b}, which you reach without it"
             for item, a, b in moved]
    _notes[id(world)] = notes or ["Ensure No Locked-Out Items: nothing sat behind itself"]


# The game side

def _starts(rows):
    """Arrival table ops: (map, start name, position) in both tables."""
    return [{"file": f, "set": {f"{m}.{n}.Trans": list(at) for m, n, at in rows}} for f in STARTS]


def ways(settings):
    """No Logic gets the ways, and so does a test build that asks for them (probe "no_logic_ways": tested in game
    on a seed with logic, so the rest of its tests keep theirs)."""
    from parity import _test_start
    return on(settings) or _test_start.probe("no_logic_ways")


def plan(settings):
    """Patch ops for the No Logic ways (see the docstring). {} without No Logic."""
    if not ways(settings):
        return {}
    from parity import entrances
    placements, rows, notes = [], [], []
    if entrances._active(settings):
        placements += [{"file": f, "hash": h, "set": {"Presence": dict(CHILD_NEVER)}} for f, h in FOREST_WALLS]
        notes.append("No Logic: the child-only walls in front of the Forest Temple never show up")
        if settings.shuffle_dungeon_entrances == "off":  # (with shuffled dungeons the entrance plugin does it)
            path, hashes, presence = entrances.CRATER_CHILD
            placements += [{"file": path, "hash": h, "set": {"Presence": dict(presence)}} for h in hashes]
            notes.append("No Logic: the child's walls and boulders before the Fire Temple never show up")
    if settings.shuffle_dungeon_entrances == "off":
        d = entrances.DEKU_MOUTH
        placements.append({"file": d["file"], "hash": d["hash"], "set": {"Translate": list(d["Translate"])}})
        rows += [tuple(k.split(".")[:2]) + (v,) for k, v in entrances.DEKU_ARRIVAL["set"].items()]
    notes.append("No Logic: the adult can walk into the Deku Tree")
    w = WATER
    placements += [{"file": w["static"], "hash": w["area"], "set": {"Translate": list(w["area_at"]),
                                                                    "Scale": list(w["area_scale"])}},
                   {"file": w["static"], "hash": w["go"], "set": {"Translate": list(w["go_at"])}}]
    placements += [{"file": w["dynamic"], "hash": h, "set": {"Translate": list(w["platform"])}} for h, _ in w["starts"]]
    rows += [("WaterTemple", n, w["platform"]) for _, n in w["starts"]]
    notes.append("No Logic: the Water Temple can be left without a Scale or Iron Boots (swim from the platform "
                 "toward the tunnel), and coming in from the lake puts you on the platform at the stairs")
    for m in WELL:
        placements += [{"file": m["static"], "hash": m["area"], "set": {"Translate": list(WELL_AREA)}},
                       {"file": m["static"], "hash": m["go"], "set": {"Translate": list(WELL_GO)}}]
        placements += [{"file": m["static"], "hash": h, "set": {"Presence": dict(ADULT_NEVER)}} for h in m["attention"]]
        placements += [{"file": m["dynamic"], "hash": h, "set": {"Translate": list(WELL_ARRIVE)}} for h, _ in m["starts"]]
        rows += [(m["map"], n, WELL_ARRIVE) for _, n in m["starts"]]
    notes.append("No Logic: the adult can walk into the Bottom of the Well through the tunnel at the bottom")
    return {"placements": placements, "byml": _starts(rows), "_verify_plugins": ["glitches"],
            "_notes_no_logic": notes}


def verify(patch, plan_, romfs):
    """Reads the No Logic ways back from the patch. -> [problem]"""
    if not plan_.get("_notes_no_logic"):
        return []
    import os
    from romtools import Romfs, byml_load
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    fs = Romfs(romfs, os.path.join(here, "original"), [patch])
    out, cache = [], {}

    def actor(path, h):
        if path not in cache:
            cache[path] = {str(a["Hash"]): a for a in byml_load(fs.read(path))[0]["Actors"]}
        return cache[path].get(h)

    def near(a, b):
        return a is not None and len(a) == len(b) and all(abs(x - y) < 0.01 for x, y in zip(a, b))

    mine = set(FOREST_WALLS) | {(WATER["static"], WATER[k]) for k in ("area", "go")} | \
        {(WATER["dynamic"], h) for h, _ in WATER["starts"]} | \
        {(m["static"], h) for m in WELL for h in (m["area"], m["go"]) + m["attention"]} | \
        {(m["dynamic"], h) for m in WELL for h, _ in m["starts"]}
    for op in plan_.get("placements", []):  # (other plugins edit these maps too: only ours here)
        if (op["file"], op.get("hash")) not in mine:
            continue
        a = actor(op["file"], op["hash"])
        if a is None:
            out.append(f"no_logic: {op['file']} #{op['hash']} is gone")
            continue
        for k, v in op["set"].items():
            if (a.get(k) != v) if k == "Presence" else not near(a.get(k), v):
                out.append(f"no_logic: {op['file'].rsplit('/', 1)[-1]} #{op['hash']} {k} is {a.get(k)}, not {v}")
    for f, h in FOREST_WALLS:
        a = actor(f, h)
        if a is None or a.get("Gyaml") != WALL:
            out.append(f"no_logic: {f.rsplit('/', 1)[-1]} #{h} isn't the Forest Temple wall")
    for op in plan_.get("byml", []):
        if op.get("file") not in STARTS or not os.path.exists(os.path.join(romfs, op["file"])):
            continue
        table = byml_load(fs.read(op["file"]))[0]
        for key, want in op["set"].items():
            node = table
            for k in key.split(".")[:2]:
                node = (node or {}).get(k)
            if not near((node or {}).get("Trans"), want):
                out.append(f"no_logic: {op['file']} {key} didn't move")
    return out


def notes(world):
    return _notes.get(id(world), [])

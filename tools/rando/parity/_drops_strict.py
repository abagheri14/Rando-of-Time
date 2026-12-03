"""remake_strict_object_logic, OOTRR's "Temporary Logic Fix" (their sanity_logic_fix), off by default.

With it on, every shuffled pot, flying pot, crate, beehive, small rock, boulder, grass tuft and bush waits for more
than its own spot:
- In a dungeon (its region's dungeon; the boss rooms and Ganon's tower count with theirs), every chest and every
  boss-room check of that dungeon has to be reachable first. Each of those gets an event in its own region with its
  own rule, and the dungeon's objects ask for all of them. A dungeon with none of those adds nothing.
- In the overworld, the area's rule from OOTRR's table (AREAS: roughly what its grottos and holes need), looked up by
  the OoTR scene's name, else by the remake area of the object. An area that isn't in the table, or is "True", adds
  nothing.
OOTRR calls it a stopgap for object data they hadn't checked yet. Ours places each object by its own reach, so this
only changes where the fill puts things for anyone who wants their logic. The game files don't change.
"""
import re

SETTING = "remake_strict_object_logic"
TYPES = {"Pot", "FlyingPot", "Crate", "SmallCrate", "Beehive", "RemakeRock", "RemakeBoulder", "RemakeGrass",
         "RemakeBush"}
BOSS_ROOMS = {"Queen Gohma Boss Room": "Deku Tree", "King Dodongo Boss Room": "Dodongos Cavern",
              "Barinade Boss Room": "Jabu Jabus Belly", "Phantom Ganon Boss Room": "Forest Temple",
              "Volvagia Boss Room": "Fire Temple", "Morpha Boss Room": "Water Temple",
              "Bongo Bongo Boss Room": "Shadow Temple", "Twinrova Boss Room": "Spirit Temple"}
TOWER = {"Ganons Castle Tower": "Ganons Castle", "Ganons Castle Tower Below Boss": "Ganons Castle"}
# area (lowercase letters and digits only) -> what its objects need on top of their own rule (OOTRR's table)
_AREAS = [
    (("kokiriforest",), "Bombs and can_play(Song_of_Storms)"),
    (("lostwoods", "sacredforestmeadow", "hyrulecastle", "deathmountaintrail"), "Bombs"),
    (("hyrulefield", "lakehylia", "lonlonranch"), "Bombs and can_dive and (is_child or can_use(Hookshot))"),
    (("market", "zorasdomain", "zoradomain", "hauntedwasteland"), "True"),
    (("kakarikovillage",), "Bombs and (is_child or can_use(Hookshot))"),
    (("graveyard",), "Bombs and can_play(Suns_Song) and can_play(Zeldas_Lullaby)"),
    (("deathmountaincrater",), "Bombs and (is_child or (can_use(Goron_Tunic) and can_use(Hookshot)))"),
    (("goroncity",), "Bombs and (is_child or can_use(Silver_Gauntlets))"),
    (("zorasriver", "zorariver"), "Bombs and (is_child or can_use(Hover_Boots))"),
    (("zorasfountain", "zorafountain"), "(is_child and can_dive) or can_use(Iron_Boots)"),
    (("gerudovalley",), "Bombs and ((is_child and can_dive) or (can_use(Megaton_Hammer) and can_use(Hookshot)))"),
    (("gerudosfortress", "gerudofortress", "thieveshideout"),
     "is_adult and can_use(Hookshot) and Gerudo_Membership_Card"),
    (("desertcolossus",), "Bombs and (is_child or can_use(Longshot))"),
    (("templeoftime", "castlegrounds", "outsideganonscastle"), "True"),
]
AREAS = {k: rule for keys, rule in _AREAS for k in keys}
# our remake area names that spell an OOTRR area differently
AREA_ALIASES = {"lostwood": "lostwoods", "hountedwasteland": "hauntedwasteland"}


def flat(name):
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def dungeon_of(region):
    """The dungeon a region counts for, or None for the overworld."""
    if region.dungeon is not None:
        return region.dungeon.name
    if getattr(region, "dungeon_name", None):
        return region.dungeon_name
    return BOSS_ROOMS.get(region.name) or TOWER.get(region.name)


def area_rule(region, area):
    """OOTRR's area rule for an overworld object, None when its area has none (or "True")."""
    for name in (region.scene, area):
        k = flat(name)
        k = AREA_ALIASES.get(k, k)
        if k in AREAS:
            return None if AREAS[k] == "True" else AREAS[k]
    return None


def _targets(world):
    """dungeon -> [location]: its chests and boss-room checks, the ones that aren't never reachable."""
    out = {}
    for loc in world.get_locations():
        region = loc.parent_region
        if region is None or loc.type in ("Event", "Drop", "Hint", "HintStone") or getattr(loc, "never", False):
            continue
        d = dungeon_of(region)
        if d is None:
            continue
        if loc.type == "Chest" or region.name in BOSS_ROOMS:
            out.setdefault(d, []).append(loc)
    return out


def apply(world, kept, lookup):
    """Adds the rules to the kept (shuffled) objects of TYPES. Returns notes for the plan."""
    from Item import make_event_item
    from Location import Location
    targets = _targets(world)
    events = {}  # dungeon -> "'event 1' and 'event 2' ..."
    for d, locs in sorted(targets.items()):
        names = []
        for i, loc in enumerate(sorted(locs, key=lambda x: x.name), 1):
            ev = f"Strict Object Logic {d} {i}"
            ev_loc = Location(f"{ev} ({loc.name})", location_type="Event", parent=loc.parent_region)
            ev_loc.world = world
            ev_loc.rule_string = loc.rule_string or "True"
            world.parser.parse_spot_rule(ev_loc)
            loc.parent_region.locations.append(ev_loc)
            make_event_item(ev, ev_loc)
            names.append(f"'{ev}'")
        events[d] = " and ".join(names)
    counts = {"dungeon": 0, "area": 0, "none": 0}
    for name in sorted(kept):
        e = lookup(name) or {}
        if e.get("type") not in TYPES:
            continue
        loc = world.get_location(name)
        d = dungeon_of(loc.parent_region)
        if d is not None:
            more = events.get(d)
        else:
            more = area_rule(loc.parent_region, e.get("area"))
        if not more:
            counts["none"] += 1
            continue
        loc.rule_string = f"({loc.rule_string or 'True'}) and ({more})"
        loc.always = loc.never = False
        world.parser.parse_spot_rule(loc)
        counts["dungeon" if d is not None else "area"] += 1
    world.parser.create_delayed_rules()
    return [f"{SETTING}: {counts['dungeon']} dungeon objects wait for every chest and boss-room check of their "
            f"dungeon ({sum(len(v) for v in targets.values())} events in {len(targets)} dungeons), "
            f"{counts['area']} overworld objects take their area's rule, {counts['none']} unchanged"]

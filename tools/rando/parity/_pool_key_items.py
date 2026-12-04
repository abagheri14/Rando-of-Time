"""Key Item Locations (remake_key_item_locations, extras_pool): which kinds of places may hold the items you need to
beat the game. OOTRR calls it progression_places and has 18 boxes. We have those plus one for each kind of place only
the remake shuffles (boulders, trees, icicles and so on). Every box is ticked by default, and then nothing changes.

What an unticked box means: the game is always beatable with only what the ticked places hold. Unticked places get
the rest (junk, or an item you could use but never need).

How:
- When OoTR's fill starts, every empty spot in an unticked box becomes "excluded" the way OoTR's own Exclude Locations
  does it (DisableType.PENDING): the fill only puts an item there when the game can be beaten without it.
- OoTR's own check counts what the excluded spots already hold, so two copies of something you need once could both
  end up excluded (each one looks spare while the other is around). So while the fill runs, its searches leave out
  whatever sits in an excluded spot (Search.progression_locations). Each item that goes there was spare without
  anything else in those places, so at the end the ticked places alone beat the game. The fill's last check
  (can_beat_game) runs the same way, so a seed that breaks this never comes out.
- Stronger settings win: songs on song spots (shuffle_song_items "song" / "dungeon"), the shop shelves OoTR fills
  with its own refills, anything already placed or locked (vanilla items, plando), OoTR's own exclusions.
- OoTR places dungeon-bound items before songs, judging a key spare with every song in hand. Here a spare key in an
  unticked place doesn't count, and the remake's Sheik scenes follow boss defeats, so the songs go first and the
  dungeon items after them see where the songs are (Fill.fill_dungeons_restrictive).
- Ticked places with less room than the items every seed needs (only cows, say) stop the seed with a message saying
  so, instead of 20 failed tries.
- An item no ticked place can take at all (Ruto's Letter with only pots ticked: no pot holds a bottle) goes to a
  random unticked chest the game reaches without it, else any unticked place that works, and the seed's notes say so.
  So does one the fill keeps getting stuck on (twice per copy over the fill's attempts), like the first small key of
  a dungeon whose ticked spots are all behind its locked doors. OOTRR does the same with chests.
- After the fill, the "No item in its own spot" swaps (no_vanilla.fix) run under the same search and never move a
  progression item into an unticked place.
- The spoiler's playthrough, Way of the Hero and goal hints follow the ticked places too, so they show the route the
  seed was built around. Location hints skip the unticked places, the same as OoTR's excluded locations
  (HintList.hint_exclusions).
Archipelago gets the unticked spots as excluded locations (tools/archipelago/world.py), which only take filler."""
import contextlib
import random
import re

KEY = "remake_key_item_locations"
OOTRR_KEY = "progression_places"
BOXES = (  # id, label, what's in it (OOTRR's 18 first, in their order, then the remake's own kinds)
    ("chests", "Chests", "Treasure chests, in dungeons and out."),
    ("shops", "Shops", "The shuffled shop shelves (the special deals)."),
    ("hearts", "Pieces of Heart on the ground", "Heart pieces lying out in the open."),
    ("boss_hearts", "Boss Heart Containers", "The Heart Containers the bosses leave behind."),
    ("givers", "Quest givers and minigames", "People who hand you something, and minigame prizes."),
    ("fairies", "Great Fairies", "The Great Fairies' gifts."),
    ("songs", "Songs", "The places you learn songs."),
    ("rewards", "Dungeon Rewards", "Where the Spiritual Stones and Medallions are given."),
    ("skulltulas", "Gold Skulltulas", "Gold Skulltulas, and the Skulltula House rewards."),
    ("cows", "Cows", "Milk from the cows."),
    ("scrubs", "Business Scrubs", "Whatever the Business Scrubs sell."),
    ("merchants", "Merchants", "The Bean Salesman, Medigoron, the carpet merchant and the old potion lady."),
    ("loose", "Freestanding Items", "Rupees, hearts, small keys, Ruto's Letter and silver rupees lying out in the "
                                    "world. Pieces of Heart on the ground have their own box."),
    ("pots", "Pots", "Pots, the flying ones too."),
    ("crates", "Crates", "Wooden crates, big and small."),
    ("rocks", "Small Rocks", "Rocks you can lift."),
    ("grass", "Grass", "Grass tufts."),
    ("hives", "Beehives", "Beehives."),
    ("boulders", "Boulders and Silver Rocks", "Bomb boulders, hammer boulders and silver rocks."),
    ("bushes", "Bushes", "The bushes in Hyrule Field."),
    ("trees", "Trees", "Trees you roll into."),
    ("icicles", "Icicles", "Falling icicles."),
    ("red_ice", "Red Ice", "Red ice you melt with blue fire."),
    ("fairy_spots", "Fairy Spots", "Gossip Stones, fairy fountains, bean plants and Fairy Notes you play a song "
                                   "at, and the butterflies that turn into fairies."),
    ("big_poes", "Big Poes", "Hyrule Field's Big Poes."),
    ("signs", "Signs", "Signs, tablets and graves you read."),
    ("objects", "Palm Fruit and Decorations", "Gerudo Valley palm fruit, cow skulls and sign decorations."),
    ("wonderitems", "Wonderitems", "The hidden wonderitems."),
)
IDS = tuple(b[0] for b in BOXES)
OOTRR_IDS = IDS[:18]
# when a settings file gives OOTRR's list, our extra boxes follow the OOTRR box they're closest to. The others are
# ticked only if all 18 are (OOTRR has nothing like them)
PARENT = {"boulders": "rocks", "bushes": "grass"}
# what settings shuffle a box's places, for greying it in the app: {box: (setting, values that leave it unshuffled)}
UNSHUFFLED = {
    "songs": ("shuffle_song_items", ("song",)),
    "rewards": ("shuffle_dungeon_rewards", ("vanilla", "reward")),
    "cows": ("shuffle_cows", (False,)),
    "pots": ("shuffle_pots", ("off",)),
    "crates": ("shuffle_crates", ("off",)),
    "hives": ("shuffle_beehives", (False,)),
    "rocks": ("remake_shuffle_rocks", ("off",)),
    "grass": ("remake_shuffle_grass", ("off",)),
    "boulders": ("remake_shuffle_boulders", ("off",)),
    "bushes": ("remake_shuffle_bushes", (False,)),
    "trees": ("remake_shuffle_trees", ("off",)),
    "icicles": ("remake_shuffle_icicles", ("off",)),
    "red_ice": ("remake_shuffle_red_ice", ("off",)),
    "big_poes": ("remake_shuffle_big_poes", (False,)),
    "signs": ("remake_shuffle_signs", ("off",)),
    "objects": ("remake_shuffle_misc", ("off",)),
    "wonderitems": ("shuffle_wonderitems", (False,)),
}
MERCHANTS = ("GC Medigoron", "ZR Magic Bean Salesman", "Wasteland Bombchu Salesman", "Kak Granny Buy Blue Potion")
HEARTS = ("Piece of Heart", "Piece of Heart (Treasure Chest Game)", "Heart Container")
NOT_SPOTS = ("Event", "Drop", "Hint", "HintStone")
BY_TYPE = {
    "Chest": "chests", "Shop": "shops", "MaskShop": "shops", "BossHeart": "boss_hearts", "Song": "songs",
    "Boss": "rewards", "GS Token": "skulltulas", "Scrub": "scrubs", "GrottoScrub": "scrubs", "Pot": "pots",
    "FlyingPot": "pots", "Crate": "crates", "SmallCrate": "crates", "Beehive": "hives", "RemakeRock": "rocks",
    "RemakeGrass": "grass", "RemakeBoulder": "boulders", "RemakeBush": "bushes", "RemakeTree": "trees",
    "RemakeIcicle": "icicles", "RemakeRedIce": "red_ice", "RemakeFairy": "fairy_spots",
    "RemakeButterfly": "fairy_spots", "RemakeMisc": "objects", "Wonderitem": "wonderitems",
}
LOOSE_TYPES = ("Freestanding", "RupeeTower", "ActorOverride", "SilverRupee")
BIG_POE = re.compile(r"\bBig Poe\b(?!s)")
STUCK = re.compile(r"No more spots to place (.+?) \[World")

_marked = {}  # id(world) -> {id(location): (world.id, location name)} excluded here this attempt
_hint_free = {}  # world.id -> [location names hints skip]
_skip = set()  # (world.id, location name) the searches leave out right now (by name: the spoiler copies the worlds)
_fails = {"settings": None, "count": {}}  # how often the fill got stuck on an item, this generation


def default():
    return list(IDS)


def ticked(settings):
    v = (getattr(settings, "remake", None) or {}).get(KEY)
    return frozenset(IDS) if v is None else frozenset(v)


def on(settings):
    return bool(set(IDS) - ticked(settings))


def check(v):
    """[problem] with a remake_key_item_locations value."""
    if not isinstance(v, (list, tuple)) or not all(isinstance(x, str) for x in v):
        return [f"{KEY} = {v!r}: a list of box names ({', '.join(IDS)})"]
    bad = sorted(set(v) - set(IDS))
    if bad:
        return [f"{KEY}: no box called {', '.join(map(repr, bad))} (there's {', '.join(IDS)})"]
    if not v:
        return [f"{KEY}: tick at least one kind of place (chests holds the most)"]
    return []


def from_ootrr(v):
    """OOTRR's progression_places list -> ours (config/setting_aliases.json)."""
    if not isinstance(v, (list, tuple)):
        raise ValueError(f"{OOTRR_KEY} takes a list of places, not {v!r}")
    got = [x for x in v if x in IDS]
    full = set(OOTRR_IDS) <= set(got)
    extra = [b for b in IDS[18:] if b not in got and (PARENT[b] in got if b in PARENT else full)]
    return [b for b in IDS if b in set(got) | set(extra)] + [x for x in v if x not in IDS]  # unknown ones get refused


def box_of(loc):
    """The box a location belongs in, None for what isn't a place (events, drops, hints)."""
    t, tags, name = loc.type, set(loc.filter_tags or ()), loc.name
    if t in NOT_SPOTS:
        return None
    if t in LOOSE_TYPES:
        return "hearts" if loc.vanilla_item in HEARTS else "loose"
    if "Skulltula House" in tags:
        return "skulltulas"
    if t in BY_TYPE:
        return BY_TYPE[t]
    if t in ("NPC", "Cutscene", "Collectable"):
        if "Great Fairies" in tags:
            return "fairies"
        if "Cows" in tags:
            return "cows"
        if "Signs" in tags:
            return "signs"
        if name in MERCHANTS:
            return "merchants"
        if BIG_POE.search(name):
            return "big_poes"
        if "Freestandings" in tags or (t == "Collectable" and "Minigames" not in tags):
            return "hearts" if loc.vanilla_item in HEARTS else "loose"
        return "givers"
    raise KeyError(f"Key Item Locations has no box for {name} ({t})")


# Marking the spots (extras_pool runs this when OoTR's fill starts, see _install_late there)
def _pinned(world):
    """Spots a stronger setting fills: song spots and the shop shelves OoTR stocks with its own refills."""
    import no_vanilla
    out = {id(loc) for loc in no_vanilla._song_spots(world, world.settings)}
    out |= {id(loc) for loc in world.get_locations() if loc.type == "Shop" and loc.price is None}
    return out


def mark(world):
    """Excludes the empty spots of unticked boxes, places what has nowhere else to go. -> notes"""
    from Location import DisableType
    _install()
    off = set(IDS) - ticked(world.settings)
    pinned = _pinned(world)
    marked, boxes = {}, {}
    for loc in world.get_locations():
        if loc.item is not None or loc.locked or loc.disabled != DisableType.ENABLED or id(loc) in pinned:
            continue
        box = box_of(loc)
        if box in off:
            loc.disabled = DisableType.PENDING
            marked[id(loc)] = loc
            boxes[box] = boxes.get(box, 0) + 1
    _marked[id(world)] = {i: (world.id, loc.name) for i, loc in marked.items()}
    notes = []
    if marked:
        label = {b[0]: b[1] for b in BOXES}
        names = ", ".join(f"{label[b]} ({n})" for b, n in sorted(boxes.items()))
        notes.append(f"Key Item Locations: {len(marked)} spots only hold items you don't need to beat the game: "
                     f"{names}")
    notes += _place_stuck(world, marked, pinned)
    _hint_free[world.id] = sorted(loc.name for i, loc in marked.items() if i in _marked[id(world)])
    return notes


def _pool(world):
    return list(world.itempool) + list(world.get_restricted_dungeon_items())


def _take_out(world, item):
    for i, it in enumerate(world.itempool):
        if it is item:
            del world.itempool[i]
            return
    for d in world.dungeons:
        for kind in ("small_keys", "boss_key", "silver_rupees", "reward", "maps", "compasses"):
            lst = getattr(d, kind)
            for i, it in enumerate(lst):
                if it is item:
                    del lst[i]
                    return
    raise RuntimeError(f"Key Item Locations: {item.name} isn't in the item pool")


def _fits(loc, item):
    return loc.can_fill_fast(item) and not (loc.minor_only and item.majoritem)


def _place_stuck(world, marked, pinned):
    """Items with no ticked place: progression no ticked empty spot can take, and the ones the fill got stuck on
    (one copy for every two times). Each goes to a random unticked chest the game reaches without any copy of it,
    else another unticked spot that works."""
    from Location import DisableType
    from Search import Search
    if _fails["settings"] is not world.settings:
        _fails.update(settings=world.settings, count={})
    songs_apart = getattr(world.settings, "shuffle_song_items", "song") != "any"  # they go to the song spots
    pool = [it for it in _pool(world)
            if it.advancement and it.type != "Shop" and not (songs_apart and it.type == "Song")]
    if not marked or not pool:
        return []
    ticked_spots = [loc for loc in world.get_locations()
                    if loc.item is None and not loc.locked and loc.disabled == DisableType.ENABLED
                    and id(loc) not in pinned and id(loc) not in marked and box_of(loc) is not None]
    want = {}
    for it in pool:
        if it.name not in want and not any(_fits(loc, it) for loc in ticked_spots):
            want[it.name] = sum(1 for x in pool if x.name == it.name)  # no ticked spot takes it: every copy
    _room(world, pool, ticked_spots, set(want))
    for name, n in _fails["count"].items():
        want[name] = max(want.get(name, 0), n // 2)
    notes = []
    for name, n in sorted(want.items()):
        for _ in range(n):
            copies = [it for it in pool if it.name == name and it.location is None]
            if not copies:
                break
            item = copies[0]
            search = Search([world.state])
            search.collect_all([it for it in _pool(world) if it.name != name])
            search.collect_locations()
            spots = [loc for loc in marked.values() if loc.item is None and _fits(loc, item)
                     and search.spot_access(loc)]
            if not spots:
                notes.append(f"Key Item Locations: {name} has no place that works, so it's left to the fill")
                break
            chests = [loc for loc in spots if box_of(loc) == "chests"]
            spot = random.choice(chests or spots)
            _take_out(world, item)
            spot.disabled = DisableType.ENABLED
            _marked[id(world)].pop(id(spot), None)
            world.push_item(spot, item)
            notes.append(f"Key Item Locations: {name} had no ticked place that works, so it's in {spot.name}")
    return notes


def _keys(worlds):
    return set().union(*(_marked.get(id(w), {}).values() for w in worlds))


@contextlib.contextmanager
def skipping(keys):
    """OoTR's searches leave out what the excluded spots hold, inside this."""
    before = set(_skip)
    _skip.update(keys)
    try:
        yield
    finally:
        _skip.clear()
        _skip.update(before)


def _room(world, pool, ticked_spots, homeless):
    """Stops the seed when the ticked places can't hold the items every seed needs. Only looked at when there are
    fewer ticked spots than progression items (otherwise there's room)."""
    from Search import Search
    import generate
    want = [it for it in pool if it.name not in homeless]
    if len(ticked_spots) >= len(want):
        return
    every = [it for it in _pool(world) if it.advancement]
    need = []
    for name in sorted({it.name for it in want}):
        k = next(i for i, it in enumerate(every) if it.name == name)
        s = Search([world.state])
        s.collect_all(every[:k] + every[k + 1:])
        if not s.can_beat_game():
            need.append(name)
    if len(need) > len(ticked_spots):
        raise generate.SeedError(
            f"Key Item Locations: the ticked places have room for {len(ticked_spots)} items, but every seed with "
            f"these settings needs at least {len(need)} ({', '.join(need[:6])}{', ...' if len(need) > 6 else ''}). "
            f"Tick more places (chests hold the most).")


@contextlib.contextmanager
def guard(worlds):
    """Around OoTR's fill: its searches leave out the excluded spots, and a fill stuck on an item is counted."""
    keys = _keys(worlds)
    if not keys:
        yield
        return
    try:
        with skipping(keys):
            yield
    except Exception as e:
        m = STUCK.search(str(e))
        if m:
            c = _fails["count"]
            c[m.group(1)] = c.get(m.group(1), 0) + 1
        raise


def reset(world):
    """A new attempt (extras_pool.before_fill)."""
    _marked.pop(id(world), None)
    _hint_free.pop(world.id, None)


# OoTR's search, its spoiler, the no-vanilla swaps and the hints (installed once, they change nothing while no box is
# unticked)
def _install():
    import Fill
    import HintList
    import Hints
    import Goals
    import Main
    import Search
    import Spoiler
    import no_vanilla
    cls = Search.Search
    if not getattr(cls.progression_locations, "remake_key_items", False):
        orig = cls.progression_locations

        def progression_locations(self, _orig=orig):
            locs = _orig(self)
            return [loc for loc in locs if (loc.world.id, loc.name) not in _skip] if _skip else locs
        progression_locations.remake_key_items = True
        cls.progression_locations = progression_locations
    # The spoiler's playthrough, Way of the Hero and goal hints follow the ticked places, the route the seed is
    # built around (OoTR's own would sometimes take a spare copy from an unticked place)
    if not getattr(Spoiler.Spoiler.create_playthrough, "remake_key_items", False):
        orig_pt = Spoiler.Spoiler.create_playthrough

        def create_playthrough(self, *a, _orig=orig_pt, **kw):
            with skipping(_keys(self.worlds)):
                return _orig(self, *a, **kw)
        create_playthrough.remake_key_items = True
        Spoiler.Spoiler.create_playthrough = create_playthrough
    if not getattr(Main.make_spoiler, "remake_key_items", False):
        orig_ms = Main.make_spoiler

        def make_spoiler(settings, worlds, *a, _orig=orig_ms, **kw):
            with skipping(_keys(worlds)):
                return _orig(settings, worlds, *a, **kw)
        make_spoiler.remake_key_items = True
        Main.make_spoiler = make_spoiler
    if not getattr(HintList.hint_exclusions, "remake_key_items", False):
        orig_ex = HintList.hint_exclusions

        def hint_exclusions(world, clear_cache=False, _orig=orig_ex):
            fresh = clear_cache or world.id not in _orig.exclusions
            out = _orig(world, clear_cache)
            if fresh and _hint_free.get(world.id):
                out.extend(_hint_free[world.id])
            return out
        hint_exclusions.exclusions = orig_ex.exclusions
        hint_exclusions.remake_key_items = True
        HintList.hint_exclusions = Hints.hint_exclusions = Goals.hint_exclusions = hint_exclusions
    if not getattr(Fill.fill_dungeons_restrictive, "remake_key_items", False):
        orig_dungeons = Fill.fill_dungeons_restrictive

        def fill_dungeons_restrictive(worlds, search, locations, dungeon_items, itempool, _orig=orig_dungeons):
            if not _keys(worlds) or worlds[0].settings.shuffle_song_items == "any":
                return _orig(worlds, search, locations, dungeon_items, itempool)
            songs = [it for it in itempool if it.type == "Song"]
            rest = [it for it in itempool if it.type != "Song"]
            spots = sorted((loc for w in worlds for loc in no_vanilla._song_spots(w, w.settings)),
                           key=lambda loc: (loc.world.id, loc.name))
            # OoTR's own song step comes next and finds them placed (Fill.fill_ownworld_restrictive skips those)
            Fill.fill_ownworld_restrictive(worlds, search, spots, songs, rest + list(dungeon_items), "song")
            search.collect_locations()
            return _orig(worlds, search, locations, dungeon_items, rest)
        fill_dungeons_restrictive.remake_key_items = True
        Fill.fill_dungeons_restrictive = fill_dungeons_restrictive
    if not getattr(no_vanilla.fix, "remake_key_items", False):
        orig_fix = no_vanilla.fix

        def fix(world, settings, *a, _orig=orig_fix, **kw):
            ids = _marked.get(id(world))
            if not ids:
                return _orig(world, settings, *a, **kw)
            takes = no_vanilla._takes
            no_vanilla._takes = lambda loc, item: takes(loc, item) and not (item.advancement and id(loc) in ids)
            try:
                with skipping(ids.values()):
                    return _orig(world, settings, *a, **kw)
            finally:
                no_vanilla._takes = takes
        fix.remake_key_items = True
        no_vanilla.fix = fix


def beatable_without(world):
    """True when the ticked places alone beat the game (after the fill, for checks)."""
    from Search import Search
    with skipping((_marked.get(id(world)) or {}).values()):
        return Search([world.state]).can_beat_game()

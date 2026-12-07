"""Parity plugin for item-placement settings from Ship of Harkinian (SoH) and the 3DS randomizer (OoT3DR) that OoTR
doesn't have. They only steer the generator's fill, meaning which item may go where. The patch is the usual one,
so nothing here touches the game files. Every one is a remake setting and off by default, and with all of them
off the plugin changes nothing: no rule, no random number, no plan section.

Settings (value: default first):
- remake_links_pocket "ootr" | "reward" | "advancement" | "anything" | "nothing" (SoH Link's Pocket, OoT3DR Link's
  Pocket): what "ToT Reward from Rauru" holds. That's the item OoTR's skip_reward_from_rauru 'free' gives at the
  start, SoH's and OoT3DR's pocket. "ootr" keeps OoTR's rules (a reward in OoTR's vanilla/reward reward modes,
  anything otherwise). "reward" is a Spiritual Stone or Medallion (rewards shuffled overworld or anywhere),
  "advancement" an item logic may need, "anything" any item and "nothing" a junk item. The last three need the
  rewards shuffled beyond OoTR's vanilla/reward modes, because in those OoTR keeps a reward at Rauru.
- remake_links_pocket_reward "any" | "stone" | "medallion" | "light_medallion" (SoH Link's Pocket Reward): which
  reward the pocket holds when it holds one (OoTR's 'reward' mode, or remake_links_pocket "reward").
- remake_vanilla_songs False | True (SoH Shuffle Songs "Off"): every song goes to its vanilla song location.
  Needs OoTR's shuffle_song_items 'song'. A starting song leaves its spot to the fill.
- remake_vanilla_freestanding_rupees False | True, remake_vanilla_freestanding_hearts False | True (OoT3DR Shuffle
  Standing Rupees / Shuffle Recovery Hearts "Off"): that kind of freestanding item stays vanilla even where OoTR's
  shuffle_freestanding_items shuffles freestanding items, the same way OoTR handles the areas it leaves out. No
  effect with shuffle_freestanding_items off.
- remake_wonderitems_area "all" | "dungeons" | "overworld" (SoH Shuffle Wonder Items Dungeons / Overworld): where
  OoTR's shuffle_wonderitems shuffles wonder items. The rest stay vanilla. No effect with it off.
- remake_vanilla_items False | True (OoT3DR Logic "Vanilla"): every shuffled item whose vanilla spot is in play
  goes back there. The fill still handles spots whose remake rules refuse their item (say a chest that can't take
  a progressive item) and items OoTR's settings replaced, like ice traps or the item pool's junk. Keys, maps,
  compasses and silver rupees have to be vanilla (or removed / started with) for it, since OoT3DR's Vanilla logic
  keeps them that way, and remake_avoid_vanilla_spots has to be off.
- remake_key_item_locations [every box] | a list of boxes (progression_places): the
  kinds of places that may hold items you need to beat the game. The others only get what you don't need. How it
  works is in _pool_key_items.py.
"""
import random

from parity import _pool_key_items as K

RAURU = "ToT Reward from Rauru"
STONES = ("Kokiri Emerald", "Goron Ruby", "Zora Sapphire")
MEDALLIONS = ("Light Medallion", "Forest Medallion", "Fire Medallion", "Water Medallion", "Shadow Medallion",
              "Spirit Medallion")
POCKET = ("ootr", "reward", "advancement", "anything", "nothing")
POCKET_REWARD = ("any", "stone", "medallion", "light_medallion")
FREESTANDING_TYPES = ("ActorOverride", "Freestanding", "RupeeTower")
HEART_ITEMS = ("Recovery Heart",)
REMAKE_SETTINGS = {
    "remake_links_pocket": POCKET,
    "remake_links_pocket_reward": POCKET_REWARD,
    "remake_vanilla_songs": (False, True),
    "remake_vanilla_freestanding_rupees": (False, True),
    "remake_vanilla_freestanding_hearts": (False, True),
    "remake_wonderitems_area": ("all", "dungeons", "overworld"),
    "remake_vanilla_items": (False, True),
    K.KEY: None,  # a list of box names (_pool_key_items.BOXES), checked there
}
REMAKE_DEFAULTS = {"remake_links_pocket": "ootr", "remake_links_pocket_reward": "any", "remake_vanilla_songs": False,
                   "remake_vanilla_freestanding_rupees": False, "remake_vanilla_freestanding_hearts": False,
                   "remake_wonderitems_area": "all", "remake_vanilla_items": False, K.KEY: K.default()}
# dungeon item settings OoT3DR's Vanilla logic keeps vanilla (OoTR places "vanilla" ones itself)
VANILLA_ITEM_SETTINGS = {
    "shuffle_smallkeys": ("vanilla", "remove"), "shuffle_bosskeys": ("vanilla", "remove"),
    "shuffle_map": ("vanilla", "remove", "startwith"), "shuffle_compass": ("vanilla", "remove", "startwith"),
    "shuffle_hideoutkeys": ("vanilla", "remove"), "shuffle_tcgkeys": ("vanilla", "remove"),
    "shuffle_ganon_bosskey": ("vanilla", "remove"), "shuffle_silver_rupees": ("vanilla", "remove"),
    "shuffle_dungeon_rewards": ("vanilla",), "shuffle_song_items": ("song",),
}
_notes = {}
# Key doors whose count drops with vanilla items and vanilla keys, since the item behind them can't be had first. With
# keys anywhere a door takes enough keys for every other door you could open before it. These two can't come later:
# - Water Temple D3, the 3F west door to the falling platforms, Dark Link and the Longshot (remake_water_d3_keys). 4
#   keys, since D4 opens first with a Longshot from somewhere else. With the Longshot's last tier in D3's own chest, D4
#   can't come first and 3 do (D1 and D2).
# - Spirit Temple's hall door to the Iron Knuckle and the Silver Gauntlets chest (remake_spirit_sg_keys). OoTR's 5, or 3
#   with a Longshot and explosives, since the adult side opens first with Silver Gauntlets from somewhere else. With
#   them only in that chest the adult side stays shut, and 2 do (the child's 1F door first).
# rules_ready reads off the world's own pool (and for the Gauntlets, whether the Golden Gauntlets chest is in reach
# first) whether that holds, so a Hookshot you start with or a plentiful pool keeps OoTR's counts.
HOOKSHOT, STRENGTH = "Progressive Hookshot", "Progressive Strength Upgrade"
WATER_LONGSHOT = "Water Temple Longshot Chest"
SPIRIT_GAUNTLETS = "Spirit Temple Silver Gauntlets Chest"
GOLDEN_GAUNTLETS = "Ganons Castle Shadow Trial Golden Gauntlets Chest"
VANILLA_KEY_RULES = {
    "remake_water_d3_keys": "(Small_Key_Water_Temple, 4) or (not logic_water_north_basement and "
                            "remake_water_longshot_inside and (Small_Key_Water_Temple, 3))",
    "remake_spirit_sg_keys": "(Small_Key_Spirit_Temple, 5) or (has_explosives and Longshot and "
                             "(Small_Key_Spirit_Temple, 3)) or (not spirit_temple_shortcuts and "
                             "remake_spirit_gauntlets_inside and (Small_Key_Spirit_Temple, 2))",
}
_aliases = {}


def _remake(settings):
    return getattr(settings, "remake", None) or {}


def value(settings, key):
    return _remake(settings).get(key, REMAKE_DEFAULTS[key])


def _is_default(settings, k):
    if k == K.KEY:
        return not K.on(settings)
    return value(settings, k) == REMAKE_DEFAULTS[k]


def active(settings):
    return {k: value(settings, k) for k in REMAKE_SETTINGS if not _is_default(settings, k)}


def _reward_kind_ok(kind, name):
    return (kind == "any" or (kind == "stone" and name in STONES) or (kind == "medallion" and name in MEDALLIONS)
            or (kind == "light_medallion" and name == "Light Medallion"))


# Settings
def check_settings(settings):
    out = []
    for k, v in _remake(settings).items():
        if k == K.KEY:
            out += K.check(v)
            continue
        if k in REMAKE_SETTINGS:
            ok = REMAKE_SETTINGS[k]
            if v not in ok or isinstance(v, bool) != isinstance(ok[0], bool):
                out.append(f"{k} = {v!r}: extras_pool can make {', '.join(map(repr, ok))}")
            continue
    rewards = getattr(settings, "shuffle_dungeon_rewards", "reward")
    pocket, kind = value(settings, "remake_links_pocket"), value(settings, "remake_links_pocket_reward")
    if pocket in ("advancement", "anything", "nothing") and rewards in ("vanilla", "reward"):
        out.append(f"remake_links_pocket = {pocket!r}: with shuffle_dungeon_rewards {rewards!r} OoTR keeps a reward at "
                   f"{RAURU}; shuffle the rewards (dungeon, regional, overworld, any_dungeon or anywhere)")
    if pocket == "reward" and rewards not in ("vanilla", "reward", "overworld", "anywhere"):
        out.append(f"remake_links_pocket = 'reward': shuffle_dungeon_rewards {rewards!r} keeps the rewards in "
                   f"dungeons or their regions, and {RAURU} is neither; use overworld or anywhere")
    if kind != "any":
        if pocket in ("advancement", "anything", "nothing") or (pocket == "ootr" and rewards not in ("vanilla",
                                                                                                    "reward")):
            out.append(f"remake_links_pocket_reward = {kind!r}: {RAURU} holds no reward with these settings "
                       f"(use shuffle_dungeon_rewards 'reward', or remake_links_pocket 'reward')")
        elif rewards == "vanilla" and kind == "stone":
            out.append("remake_links_pocket_reward = 'stone': with vanilla rewards Rauru gives the Light Medallion")
    if value(settings, "remake_vanilla_songs") and getattr(settings, "shuffle_song_items", "song") != "song":
        out.append("remake_vanilla_songs: songs stay on song locations only with shuffle_song_items 'song'")
    if value(settings, "remake_vanilla_items"):
        import no_vanilla  # tools/rando/no_vanilla.py (remake_avoid_vanilla_spots, off by default)
        if no_vanilla.enabled(settings):
            out.append("remake_vanilla_items puts items back on their own spots: turn remake_avoid_vanilla_spots "
                       "(\"No item in its own spot\") off")
        for name, ok in VANILLA_ITEM_SETTINGS.items():
            v = getattr(settings, name, ok[0])
            if v not in ok:
                out.append(f"remake_vanilla_items: {name} = {v!r}; every item in its own spot needs it "
                           f"{' or '.join(map(repr, ok))}")
    return out


def untested(settings):
    return [f"extras_pool: {k} = {v!r} (fill rules only)" for k, v in active(settings).items() if k != K.KEY] + (
        [f"extras_pool: {K.KEY} without {', '.join(sorted(set(K.IDS) - K.ticked(settings)))} (fill rules only)"]
        if K.on(settings) else [])


# Fill rules
def _restrict(loc, test):
    prev = loc.item_rule
    loc.item_rule = (lambda location, item, prev=prev: test(item) and prev(location, item))


def _take(world, name):
    """One item named `name` out of the pool (None if the pool has none)."""
    pool = world.itempool
    k = next((i for i in range(len(pool) - 1, -1, -1) if pool[i].name == name), None)
    return pool.pop(k) if k is not None else None


def _junk_out(world):
    """Takes one junk item out of the pool. A vanilla placement made from a fresh item needs that to keep the item
    and location counts equal."""
    pool = world.itempool
    k = next((i for i in range(len(pool) - 1, -1, -1) if not pool[i].advancement and not pool[i].priority
              and pool[i].type not in ("Shop", "Song") and not pool[i].dungeonitem), None)
    if k is None:  # (a ludicrous pool has none: one of its spare copies goes instead)
        import world_settings
        k = world_settings.spare_copy(world)
    if k is None:
        import generate
        raise generate.SeedError("the item pool has no junk left to balance the items kept in their vanilla spots")
    pool.pop(k)


def _lock(world, loc, item, lock=True, disable=False):
    """Places `item`. OoTR's spoiler leaves out locked locations, so we only lock spots that no other check reads
    back from the spoiler. That's the songs, the same way OoTR locks what it keeps vanilla. Junk on a drops-plugin
    spot gets marked disabled instead, which takes it out of logic and out of the no-vanilla swaps but keeps it in
    the spoiler the read-back compares with."""
    world.push_item(loc, item)
    loc.locked = lock
    if disable:
        from Location import DisableType
        loc.disabled = DisableType.DISABLED


def _pocket(world, settings):
    loc = world.get_location(RAURU)
    pocket, kind = value(settings, "remake_links_pocket"), value(settings, "remake_links_pocket_reward")
    note = []
    if loc.item is not None:  # OoTR's vanilla/reward modes placed a reward here (World.fill_bosses)
        if kind != "any" and not _reward_kind_ok(kind, loc.item.name):
            from LocationList import location_groups
            spots = [world.get_location(n) for n in location_groups["Boss"] if n != RAURU]
            ok = [s for s in spots if s.item is not None and _reward_kind_ok(kind, s.item.name)]
            if not ok:
                raise RuntimeError(f"extras_pool: no {kind} reward to swap onto {RAURU}")
            other = random.choice(sorted(ok, key=lambda s: s.name))
            a, b = loc.item, other.item
            for spot, it in ((loc, b), (other, a)):
                was = spot.locked
                world.push_item(spot, it)
                spot.locked = was
            note.append(f"{RAURU}: {b.name} (swapped with {other.name}, which now holds {a.name})")
        return note
    if pocket == "reward":
        _restrict(loc, lambda item: item.type == "DungeonReward" and _reward_kind_ok(kind, item.name))
    elif pocket == "advancement":
        _restrict(loc, lambda item: item.advancement)
    elif pocket == "nothing":
        from Item import ItemFactory
        from ItemPool import get_junk_item
        _junk_out(world)
        _lock(world, loc, ItemFactory(get_junk_item()[0], world), lock=False)
        note.append(f"{RAURU}: {loc.item.name} (nothing)")
    if pocket in PICKY_POCKETS and _first["settings"] is settings:
        _install_first()
        _first_spot[id(world)] = loc
    return note


# The pocket first (generate's second round of fill attempts, fill_retry)
PICKY_POCKETS = ("reward", "advancement")
_first = {"settings": None}  # the generation whose second round fills the pocket first
_first_spot = {}  # id(world) -> its pocket, until OoTR's fill starts


def fill_retry(settings, errors):
    """generate's second round of fill attempts, once the first 20 all failed. A pocket that only takes some items
    gets one from OoTR's main fill only when the fill happens to put one there, and when it doesn't, nothing that's
    left fits. That stops about half the attempts with "advancement" and nearly all with "reward". If it stopped
    any of them, the second round gives the pocket its item before anything else is placed. The first round stays
    OoTR's fill, so every seed that built before is still the same seed."""
    if value(settings, "remake_links_pocket") not in PICKY_POCKETS:
        return False
    if not any(f"{RAURU}: no remaining item fits" in e for e in errors):  # (generate.install_rule_fill's message)
        return False
    _first["settings"] = settings
    return True


def _install_first():
    """Runs right after OoTR's Distribution.fill (the plando step), on the pools and spots its fill goes on with,
    like generate.install_overworld_first."""
    import Plandomizer
    fill = Plandomizer.Distribution.fill
    if getattr(fill, "remake_pocket_first", False):
        return

    def dist_fill(self, worlds, location_pools, item_pools, _original=fill):
        out = _original(self, worlds, location_pools, item_pools)
        for w in worlds:
            spot = _first_spot.pop(id(w), None)
            if spot is not None and spot.item is None:
                _fill_first(worlds, spot, location_pools[2], item_pools)
        return out
    dist_fill.__dict__.update(fill.__dict__)  # (another wrapper's mark that its hook is in stays visible)
    dist_fill.remake_pocket_first = True
    Plandomizer.Distribution.fill = dist_fill


def _fill_first(worlds, spot, fill_locations, item_pools):
    """item_pools: OoTR's [shop items, dungeon-bound items, songs, progression, priority, the rest]. One item for the
    spot the way OoTR's fill places each item: the spot has to be reachable with every other item in hand. Shop items
    and songs on song spots have spots of their own."""
    import Fill
    from Search import Search
    fits = [it for k in (1, 3, 4, 5) for it in item_pools[k] if spot.can_fill_fast(it)]
    if not fits:
        return
    random.shuffle(fits)
    picked = {id(it) for it in fits}
    search = Search([w.state for w in worlds])
    search.collect_all([it for pool in item_pools for it in pool if id(it) not in picked])
    search.collect_locations()
    Fill.fill_restrictive(worlds, search, [spot], fits, count=1)  # (FillError when none of them can go there)
    for pool in item_pools:
        pool[:] = [it for it in pool if it is not spot.item]
    fill_locations[:] = [loc for loc in fill_locations if loc is not spot]


def _vanilla_songs(world):
    note = []
    for loc in sorted(world.get_locations(), key=lambda x: x.name):
        if loc.type != "Song" or loc.item is not None or loc.locked or not loc.vanilla_item:
            continue
        item = _take(world, loc.vanilla_item)
        if item is None:  # a starting song, so the fill gives this spot something else
            continue
        _lock(world, loc, item)
        note.append(f"{loc.name}: {item.name}")
    return note


def _freestanding(world, settings):
    rupees, hearts = (value(settings, "remake_vanilla_freestanding_rupees"),
                      value(settings, "remake_vanilla_freestanding_hearts"))
    from Item import ItemFactory
    note = []
    for loc in sorted(world.get_locations(), key=lambda x: x.name):
        if loc.type not in FREESTANDING_TYPES or loc.item is not None or loc.locked or not loc.vanilla_item:
            continue
        heart = loc.vanilla_item in HEART_ITEMS
        if not (hearts if heart else rupees):
            continue
        item = _take(world, loc.vanilla_item)
        if item is None:  # OoTR's pool changed it (e.g. into an ice trap), so a fresh one and a junk item out
            _junk_out(world)
            item = ItemFactory(loc.vanilla_item, world)
        _lock(world, loc, item, lock=False, disable=True)
        note.append(loc.name)
    kinds = " and ".join(k for k, on in (("rupees", rupees), ("hearts", hearts)) if on)
    return [f"{len(note)} freestanding spots ({kinds}) stay vanilla"] if note else []


def _wonderitems(world, settings):
    area = value(settings, "remake_wonderitems_area")
    from Item import ItemFactory
    n = 0
    for loc in sorted(world.get_locations(), key=lambda x: x.name):
        if loc.type != "Wonderitem" or loc.item is not None or loc.locked or not loc.vanilla_item:
            continue
        if (loc.dungeon is not None) == (area == "dungeons"):
            continue  # in the shuffled area
        item = _take(world, loc.vanilla_item)
        if item is None:
            _junk_out(world)
            item = ItemFactory(loc.vanilla_item, world)
        _lock(world, loc, item, lock=False, disable=True)
        n += 1
    return [f"{n} wonder items outside the {area} stay vanilla"] if n else []


def _vanilla_items(world):
    """Every spot gets its vanilla item from the pool. OoTR's pool holds a different junk mix than the spots' vanilla
    junk (item_pool_value, ice traps, cows' milk). So when the pool has run out of a spot's vanilla junk item, the
    spot gets a fresh copy and one junk item leaves the pool. Junk never matters to logic, and we only use names
    OoTR's pool uses, which the remake can give."""
    from Item import ItemFactory
    pool_names = {it.name for it in world.itempool}
    spots = [loc for loc in sorted(world.get_locations(), key=lambda x: x.name)
             if loc.item is None and not loc.locked and loc.vanilla_item
             and loc.type not in ("Event", "Hint", "HintStone")]
    placed, fresh, left, short = 0, 0, [], []
    for loc in spots:
        k = next((i for i in range(len(world.itempool) - 1, -1, -1)
                  if world.itempool[i].name == loc.vanilla_item), None)
        if k is None:
            short.append(loc)
            continue
        item = world.itempool[k]
        if not loc.can_fill_fast(item):
            left.append(f"{loc.name} ({item.name})")
            continue
        world.itempool.pop(k)
        _lock(world, loc, item, lock=False)  # remake_avoid_vanilla_spots is off, so nothing swaps it after the fill
        placed += 1
    for loc in short:  # the pool's copies ran out, so a fresh junk copy and one other junk item out
        if loc.vanilla_item not in pool_names:
            continue
        item = ItemFactory(loc.vanilla_item, world)
        if item.advancement or item.priority or not loc.can_fill_fast(item):
            continue
        _junk_out(world)
        _lock(world, loc, item, lock=False)
        fresh += 1
    flags = _flags(world)  # the key counts (VANILLA_KEY_RULES) need these items in their own chests
    needs = [(WATER_LONGSHOT, HOOKSHOT)] if flags.get("longshot") else []
    needs += [(SPIRIT_GAUNTLETS, STRENGTH), (GOLDEN_GAUNTLETS, STRENGTH)] if flags.get("gauntlets") else []
    for spot, item in needs:
        got = world.get_location(spot).item
        if got is None or got.name != item or got.world is not world:
            import generate
            raise generate.SeedError(f"remake_vanilla_items: {spot} can't take its {item} with these settings, and "
                                     f"the dungeon's vanilla keys need it there")
    return [f"{placed + fresh} items at their vanilla spots ({fresh} junk copies for the pool's other junk)"] + (
        [f"left to the fill (its rules refuse the vanilla item there): {', '.join(left)}"] if left else [])


def _flags(world):
    """rules_ready's answers. They're kept on the world's settings, which OoTR's world copies (the spoiler's
    playthrough) share."""
    return getattr(world.settings, "_remake_vanilla_keys", {})


def _empty_vanilla(world, names, item):
    spots = [x for x in world.get_locations() if x.name in names]
    return len(spots) == len(names) and all(x.item is None and x.vanilla_item == item for x in spots)


def _pool_only(world, item, n):
    """The pool holds exactly n of the item and you don't start with one. With vanilla items the pool's copies go back
    to their vanilla spots when the fill starts (_vanilla_items)."""
    from Item import ItemInfo
    from RulesCommon import escape_name
    return (sum(it.name == item for it in world.itempool) == n
            and not world.state.has(ItemInfo.solver_ids[escape_name(item)]))


def _gauntlets_inside(world):
    """The Silver Gauntlets can't come before their chest: its copy and the Golden Gauntlets chest's are the 2nd and
    3rd of the pool's 3, and the Golden Gauntlets chest is out of reach with everything else and one strength
    upgrade."""
    from Search import Search
    if world.id != 0 or not (_empty_vanilla(world, (SPIRIT_GAUNTLETS, GOLDEN_GAUNTLETS), STRENGTH)
                             and _pool_only(world, STRENGTH, 3)):
        return False
    items, skip = [], 2
    for it in world.itempool:
        if it.name == STRENGTH and skip:
            skip -= 1
        else:
            items.append(it)
    search = Search.max_explore([world.state], items)
    return not search.spot_access(world.get_location(GOLDEN_GAUNTLETS))


def rules_ready(world, settings):
    flags = world.settings._remake_vanilla_keys = {}
    if _aliases:  # vanilla items with vanilla keys
        flags["longshot"] = _empty_vanilla(world, (WATER_LONGSHOT,), HOOKSHOT) and _pool_only(world, HOOKSHOT, 2)
        flags["gauntlets"] = _gauntlets_inside(world)


def _state_longshot_inside(state):
    return _flags(state.world).get("longshot", False)


def _state_gauntlets_inside(state):
    return _flags(state.world).get("gauntlets", False)


def _install_alias_hook():
    """OoTR reads its helpers into RuleParser.rule_aliases once, and plugins empty that table so it reloads through
    their rewrites. So ours go in on every load."""
    import RuleParser
    if getattr(RuleParser.load_aliases, "remake_extras_pool", False):
        return
    original = RuleParser.load_aliases

    def load_aliases(_original=original):
        _original()
        for name, rule in _aliases.items():
            RuleParser.rule_aliases[name] = ([], rule)
            RuleParser.nonaliases.discard(name)
    load_aliases.__dict__.update(original.__dict__)  # (another plugin's mark that its hook is in stays visible)
    load_aliases.remake_extras_pool = True
    RuleParser.load_aliases = load_aliases


def before_build(settings):
    K.start(settings)  # Key Item Locations' stuck counts, kept across this generation's fill attempts
    import RuleParser
    _aliases.clear()  # this seed's rule changes only
    if value(settings, "remake_vanilla_items") and getattr(settings, "shuffle_smallkeys", None) == "vanilla":
        import State
        State.State.remake_water_longshot_inside = _state_longshot_inside
        State.State.remake_spirit_gauntlets_inside = _state_gauntlets_inside
        _aliases.update(VANILLA_KEY_RULES)
    if _aliases or getattr(RuleParser.load_aliases, "remake_extras_pool", False):
        _install_alias_hook()
        RuleParser.rule_aliases.clear()  # helpers reload through the hook on the next parse
        RuleParser.nonaliases.clear()


def fill_failed(settings, error):
    return K.failed_note(error) if K.on(settings) else None


def before_fill(world, settings):
    on = active(settings)
    _notes.pop(id(world), None)
    _late.pop(id(world), None)
    K.reset(world)
    if not on:
        return
    note = []
    if value(settings, "remake_links_pocket") != "ootr" or value(settings, "remake_links_pocket_reward") != "any":
        note += _pocket(world, settings)
    if value(settings, "remake_vanilla_songs"):
        note += _vanilla_songs(world)
    if value(settings, "remake_vanilla_freestanding_rupees") or value(settings, "remake_vanilla_freestanding_hearts"):
        note += _freestanding(world, settings)
    if value(settings, "remake_wonderitems_area") != "all":
        note += _wonderitems(world, settings)
    if value(settings, "remake_vanilla_items"):
        _install_late()
        _late.setdefault(id(world), []).append(_vanilla_items)  # once every plugin's item rules are in (OoTR's fill)
    if K.on(settings):
        _install_late()
        _late.setdefault(id(world), []).append(K.mark)  # after the vanilla placements, on what's still empty
    _notes[id(world)] = note


_late = {}


def _install_late():
    """Runs the vanilla placements and Key Item Locations' marking when OoTR's fill starts (Main.place_items ->
    distribute_items_restrictive). Plugins run in name order, so the other plugins' before_fill rules (which items a
    give step can take) are only all in place by then. Key Item Locations also needs the fill itself to run under its
    search (_pool_key_items.guard)."""
    import Main
    if getattr(Main.distribute_items_restrictive, "remake_pool", False):
        return
    original = Main.distribute_items_restrictive

    def distribute(worlds, fill_locations=None, _original=original):
        for w in worlds:
            for job in _late.pop(id(w), ()):
                _notes.setdefault(id(w), []).extend(job(w))
        with K.guard(worlds):
            return _original(worlds, fill_locations)
    distribute.remake_pool = True
    Main.distribute_items_restrictive = distribute


def world_plan(settings, world):
    note = _notes.get(id(world))
    if not note:
        return {}
    return {"_notes_extras_pool": note}

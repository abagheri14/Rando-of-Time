"""remake_bombchu_shop_open and remake_bombchu_bowling (OOTRR's bombchu_shop_open and bombchu_bowling).

The remake keeps the Market's Bombchu Shop and Bombchu Bowling shut until the Goron Ruby stage is done
(Get_StoneOfFire_IsCompleted_Exp, set by King Dodongo's blue warp).

Bombchu Shop open (remake_bombchu_shop_open): the shop works from the start, still only at night. Everything that
reads the Ruby for it reads Rando_Always_Exp instead (_story_traps adds it to every seed):
- in the Market's child maps, the keeper (Npc_Hylia_021_Shop_Child) and the shop's music (BGM_Shop_Market_Bombchu)
  show by it, and the closed sign on the door (Land_HrlCity_ShopSign_A_01) hides by it
- the door's logic (Market_Child_Prefab_0c76: it opens on Ruby AND night) and the delivery Goron next to the Bazaar
  keeper (Market_Child_Prefab_d0eb)
- the Bazaar keeper's small talk (Npc_Hylia_018_Shop_Child Event14) takes its after-the-Ruby lines
With shop shuffle the keeper's tier twins leave the Ruby out of their expressions (tools/rando/shops.py keeper_ops,
open_gates). The logic drops the 'Defeat King Dodongo' on the shop's 8 items (data/rando/logic/shops.json).

Bombchu Bowling (remake_bombchu_bowling):
- open, the default (OoTR's is_child): story.py lets the attendant play at once, and the alley's lights read
  Rando_Always_Exp too, so the alley doesn't look shut while it's open
- vanilla: the remake's own gate, after King Dodongo. The logic adds 'Defeat King Dodongo' to the alley's prizes.
- bomb_bag: the attendant plays once you've had a Bomb Bag (any of the three), and the lights follow. The logic adds
  Bomb_Bag to the prizes. With free_bombchu_drops on, the Bombchu Bag counts too (OoTR's own in-game rule, "either
  bag"), and the logic adds (Bomb_Bag or found_bombchus).
- bombchu_bag (OOTRR's): the attendant plays once you have the Bombchu Bag (IsGet.Item_Bombchu), and the logic adds
  found_bombchus. It needs free_bombchu_drops, since without it Bombchus live in the bomb bag.
free_bombchu_drops' own game edits (the Bombchu Bag) are in parity/_chu_bag.py, and this module runs them.
None of these has been tried in the game yet."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))

RUBY = "Get_StoneOfFire_IsCompleted_Exp"
READ = "HoldGameDataGetBoolExpSimple"
INPUT = "GameDataNameBoolExp"
QUERY = "EventQueryIsGameDataBoolExp"

# the shop: {map: {Gyaml: the IsNegation it has}}, each shown or hidden by RUBY in the plain game
SHOP_MAPS = {"Banc/Market/Market_Child_Dynamic.bcett.byml.zs": {"Land_HrlCity_ShopSign_A_01": True},
             "Banc/Market/Market_Child_Static.bcett.byml.zs": {"Npc_Hylia_021_Shop_Child": False,
                                                               "BGM_Shop_Market_Bombchu": False}}
KEEPER = "Npc_Hylia_021_Shop_Child"
SHOP_MODULES = ("Logic/Market_Child_Prefab_0c76.logic.module.ainb", "Logic/Market_Child_Prefab_d0eb.logic.module.ainb")
BAZAAR = ("Npc_Hylia_018_Shop_Child", "Event14", "Event59")  # its case 0 (the Ruby's done) goes to Event59
OPEN_GATES = (RUBY,)  # the keeper's Presence that shops.keeper_ops treats as open

# the alley
BOWL_FLOW = ("MiniGame_BombchuBowling", "Event137", "Event297", "Event178")  # case 0 plays, case 1 is "closed"
BOWL_LIGHTS = "Logic/MiniGame_BombchuBowling_e64e.logic.module.ainb"  # the open and the shut light rigs
BAG_EXP = "Rando_BombBag_Owned_Exp"
CHU_EXP = "Rando_ChuBag_Owned_Exp"  # bombchu_bag: the Bombchu Bag (free_bombchu_drops)
BAGS = ("Item_BombBag_Small", "Item_BombBag_Medium", "Item_BombBag_Large")
CHU_BAG = "Item_Bombchu"  # IsGet of it is the Bombchu Bag (parity/_chu_bag.py)
BOWLING = ("open", "vanilla", "bomb_bag", "bombchu_bag")
BOWL_PRIZES = ("Market Bombchu Bowling First Prize", "Market Bombchu Bowling Second Prize",
               "Market Bombchu Bowling Bombchus")
BOWL_RULE = {"vanilla": "'Defeat King Dodongo'", "bomb_bag": "Bomb_Bag", "bombchu_bag": "found_bombchus"}
BOWL_RULE_CHUS = {"bomb_bag": "(Bomb_Bag or found_bombchus)"}  # with free_bombchu_drops
SHOP_REGION = "Market Bombchu Shop"
SHOP_ITEMS = tuple(f"Market Bombchu Shop Item {k}" for k in range(1, 9))


def always():
    from parity import _story_traps
    return _story_traps.LAKE_OWL_CASTLE[4]


def bag_exp(chus=False):
    """BAG_EXP's steps: any Bomb Bag ever got (IsGet stays set when the bag grows), or with `chus` the Bombchu Bag
    too."""
    steps = []
    for k, bag in enumerate(BAGS + ((CHU_BAG,) if chus else ())):
        steps.append([0, f"IsGet.{bag}"])
        if k:
            steps.append([4])  # OR
    return steps


def _fs(romfs, patch=None):
    import romtools
    return romtools.Romfs(romfs, os.path.join(HERE, "original"), [patch] if patch else [])


def _reads(fs, module, flag):
    """Indexes of the module's nodes reading BoolExp `flag`."""
    import ainb
    a = ainb.Ainb(fs.raw(module))
    return [i for i, n in enumerate(a.nodes) if n["name"] == READ
            and any(x["name"] == INPUT and x["value"] == flag for x in n["inputs"]["string"])]


def _one_read(fs, module, flag):
    hits = _reads(fs, module, flag)
    if len(hits) != 1:
        raise RuntimeError(f"bombchu: {module} reads {flag} {len(hits)} times, not once")
    return hits[0]


def _flow(fs, file):
    from evfl import Evfl
    return Evfl(fs.read(f"Event/EventFlow/{file}.bfevfl.zs")).flowcharts[0]


def _switch(fc, event):
    """(the step, {case value: next step name}, its GameDataName) of a switch step."""
    ev = fc["events"]
    e = next((x for x in ev if x["name"] == event), None)
    if e is None or e["type"] != "switch":
        raise RuntimeError(f"bombchu: {fc['name']} {event} isn't a switch")
    params = (e.get("params") or {}).get("items") or {}
    name = (params.get("GameDataName") or {}).get("value")
    cases = {c["value"]: (ev[c["next"]]["name"] if c["next"] is not None and c["next"] < len(ev) else None)
             for c in e["cases"]}
    return e, cases, name


def _check_switch(fc, event, flag, yes, no):
    e, cases, name = _switch(fc, event)
    a = fc["actors"][e["actor"]]
    if a["queries"][e["query"]] != QUERY or name != flag or cases != {0: yes, 1: no}:
        raise RuntimeError(f"bombchu: {fc['name']} {event} isn't '{flag}? {yes} : {no}' "
                           f"({a['queries'][e['query']]} {name} {cases})")


def _shop_actors(fs):
    """[(map, hash, Gyaml)] of the shop's placements RUBY shows or hides, checked against SHOP_MAPS."""
    import romtools
    out = []
    for f, want in SHOP_MAPS.items():
        found = {}
        for a in romtools.byml_load(fs.read(f))[0]["Actors"]:
            pres = a.get("Presence") or {}
            if pres.get("FlagName") != RUBY:
                continue
            g = str(a.get("Gyaml"))
            if g not in want:
                continue  # the Market's other Ruby readers aren't the shop's
            if bool(pres.get("IsNegation")) != want[g]:
                raise RuntimeError(f"bombchu: {f} {g} {a['Hash']} has IsNegation {pres.get('IsNegation')}")
            found.setdefault(g, []).append(str(a["Hash"]))
        for g in want:
            if len(found.get(g, [])) != 1:
                raise RuntimeError(f"bombchu: {f} has {len(found.get(g, []))} {g} shown by {RUBY}, not one")
            out.append((f, found[g][0], g))
    return out


def shop_plan(romfs):
    """(placement ops, ainb ops, event ops, read-back) opening the Bombchu Shop from the start."""
    fs = _fs(romfs)
    actors = _shop_actors(fs)
    # Every placement takes the full Presence. With shop shuffle the shops plugin (after this one, plugins run in
    # name order) sets the keeper's again, to its tier expression without the Ruby.
    placements = [{"file": f, "hash": h, "note": f"remake_bombchu_shop_open: {g}",
                   "set": {"Presence.FlagName": always()}} for f, h, g in actors]
    ainb_ops = []
    for m in SHOP_MODULES:
        node = _one_read(fs, m, RUBY)
        ainb_ops.append({"file": m, "note": "remake_bombchu_shop_open",
                         "edits": [{"set_input": {"node": node, "name": INPUT, "value": always()}}]})
    file, event, after = BAZAAR
    fc = _flow(fs, file)
    _, cases, _ = _switch(fc, event)
    if cases.get(0) != after:
        raise RuntimeError(f"bombchu: {file} {event}'s Ruby case goes to {cases.get(0)}, not {after}")
    events = [{"file": file, "flowchart": fc["name"], "event": event, "case": 1, "next": after}]
    rb = {"actors": [list(x) for x in actors], "modules": list(SHOP_MODULES), "bazaar": list(BAZAAR)}
    return placements, ainb_ops, events, rb


def lights_ops(romfs, flag):
    """The alley's light rigs follow `flag` instead of the Ruby."""
    node = _one_read(_fs(romfs), BOWL_LIGHTS, RUBY)
    return [{"file": BOWL_LIGHTS, "note": "the bowling alley's lights",
             "edits": [{"set_input": {"node": node, "name": INPUT, "value": flag}}]}]


def check_bowling(romfs):
    """The alley's attendant asks the Ruby at Event137 (story.py's open route relies on it too)."""
    file, event, play, shut = BOWL_FLOW
    _check_switch(_flow(_fs(romfs), file), event, RUBY, play, shut)


def bowling_plan(romfs, mode, chus=False):
    """(event ops, ainb ops, gamedata, read-back) for remake_bombchu_bowling's vanilla, bomb_bag and bombchu_bag. The
    default (open) is story.py's, with lights_ops. `chus`: free_bombchu_drops is on."""
    if mode not in BOWLING:
        raise ValueError(f"remake_bombchu_bowling: {mode!r}")
    if mode == "bombchu_bag" and not chus:
        raise ValueError("remake_bombchu_bowling bombchu_bag needs free_bombchu_drops")
    check_bowling(romfs)
    rb = {"mode": mode}
    if mode not in ("bomb_bag", "bombchu_bag"):
        return [], [], [], rb  # vanilla: the remake's own gate stays
    file, event, _play, _shut = BOWL_FLOW
    fc = _flow(_fs(romfs), file)
    exp, steps = (BAG_EXP, bag_exp(chus)) if mode == "bomb_bag" else (CHU_EXP, [[0, f"IsGet.{CHU_BAG}"]])
    events = [{"file": file, "flowchart": fc["name"], "event": event, "param": "GameDataName", "value": exp}]
    gamedata = [{"add_boolexp": {exp: steps}}]
    return events, lights_ops(romfs, exp), gamedata, rb


def rule(mode, where, name, rule_, chus=False):
    """An alley prize's rule for `mode` (the logic reader's rewrite), or None when it doesn't change it. `chus`:
    free_bombchu_drops is on."""
    if where == "Market Bombchu Bowling" and name in BOWL_PRIZES and mode in BOWL_RULE:
        return f"({rule_}) and {(BOWL_RULE_CHUS if chus else {}).get(mode, BOWL_RULE[mode])}"
    return None


def shop_rule(where, name, rule_):
    """A Bombchu Shop item's rule with the shop open, or None when it doesn't change it."""
    if where == SHOP_REGION and name in SHOP_ITEMS and rule_.strip() == "'Defeat King Dodongo'":
        return "True"
    return None


def _module_flag(fs, module, node):
    import ainb
    n = ainb.Ainb(fs.raw(module)).nodes[node]
    return next((x["value"] for x in n["inputs"]["string"] if x["name"] == INPUT), None)


def verify_shop(patch, rb, romfs):
    """[problem] reading the open Bombchu Shop back from a built patch."""
    import romtools
    from evfl import Evfl
    fs = _fs(romfs, patch)
    bad = []
    for f, h, g in rb["actors"]:
        act = next((a for a in romtools.byml_load(fs.read(f))[0]["Actors"] if str(a.get("Hash")) == h), None)
        flag = ((act or {}).get("Presence") or {}).get("FlagName")
        if act is None:
            bad.append(f"remake_bombchu_shop_open: {f} lost {g} {h}")
        elif flag == RUBY:
            bad.append(f"remake_bombchu_shop_open: {f} {g} still waits for the Ruby")
        elif g != KEEPER and flag != always():
            bad.append(f"remake_bombchu_shop_open: {f} {g} shows by {flag}")
        elif g == KEEPER and flag != always() and not str(flag).startswith("Rando_ShopKeepT_"):
            bad.append(f"remake_bombchu_shop_open: the keeper shows by {flag}")
    for m in rb["modules"]:
        if _reads(fs, m, RUBY):
            bad.append(f"remake_bombchu_shop_open: {m} still reads the Ruby")
        if not _reads(fs, m, always()):
            bad.append(f"remake_bombchu_shop_open: {m} doesn't read {always()}")
    file, event, after = rb["bazaar"]
    fc = Evfl(fs.read(f"Event/EventFlow/{file}.bfevfl.zs")).flowcharts[0]
    _, cases, _ = _switch(fc, event)
    if cases.get(0) != after or cases.get(1) != after:
        bad.append(f"remake_bombchu_shop_open: {file} {event} goes {cases}, not always {after}")
    return bad


def verify_bowling(patch, mode, romfs):
    """[problem] reading the alley back from a built patch: Event137 and the lights, for any mode."""
    fs = _fs(romfs, patch)
    file, event, play, shut = BOWL_FLOW
    _e, cases, name = _switch(_flow(fs, file), event)
    want = {"open": (RUBY, {0: play, 1: play}), "vanilla": (RUBY, {0: play, 1: shut}),
            "bomb_bag": (BAG_EXP, {0: play, 1: shut}), "bombchu_bag": (CHU_EXP, {0: play, 1: shut})}[mode]
    bad = []
    if (name, cases) != want:
        bad.append(f"remake_bombchu_bowling {mode}: {file} {event} reads {name} {cases}, not {want}")
    lights = {"open": always(), "vanilla": RUBY, "bomb_bag": BAG_EXP, "bombchu_bag": CHU_EXP}[mode]
    if not _reads(fs, BOWL_LIGHTS, lights) or len(_reads(fs, BOWL_LIGHTS, RUBY)) != (mode == "vanilla"):
        bad.append(f"remake_bombchu_bowling {mode}: the alley's lights don't follow {lights}")
    return bad


# story.py gaps module: the alley, every seed, and free_bombchu_drops' Bombchu Bag
READERS = {"bombchu_bowling": "verify_note", "chu_bag": "verify_chu_bag"}


def _romfs():
    import romtools
    return os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()


def world_plan(settings, world):
    """The alley's edits for remake_bombchu_bowling. Open (the default) only adds the lights; story.py's gate_fixes
    lets the attendant play."""
    from parity import story, _chu_bag
    mode = story.bowling_mode(settings)
    chus = _chu_bag.on(settings)
    romfs = _romfs()
    if mode == "open":
        check_bowling(romfs)
        out = {"ainb": lights_ops(romfs, always())}
    else:
        events, ops, gamedata, _rb = bowling_plan(romfs, mode, chus)
        out = {"events": events, "ainb": ops, "gamedata": gamedata}
    out["_gaps"] = {"bombchu_bowling": mode}
    if chus:
        sec, rb = _chu_bag.plan(settings, romfs)
        for k, v in sec.items():
            out[k] = (out.get(k) or []) + v
        out["_gaps"]["chu_bag"] = rb
    return {k: v for k, v in out.items() if v}


def verify_note(patch, note, romfs):
    return verify_bowling(patch, note, romfs)


def verify_chu_bag(patch, note, romfs):
    from parity import _chu_bag
    return _chu_bag.verify(patch, note, romfs)


def UNTESTED(settings):
    from parity import story
    mode = story.bowling_mode(settings)
    out = ["the bowling alley's lights when it's open before King Dodongo"] if mode == "open" else []
    if mode == "bomb_bag":
        out.append("remake_bombchu_bowling bomb_bag (the attendant plays once you've had a Bomb Bag)")
    if mode == "bombchu_bag":
        out.append("remake_bombchu_bowling bombchu_bag (the attendant plays once you have the Bombchu Bag)")
    from parity import _chu_bag
    if _chu_bag.on(settings):
        out.append(_chu_bag.UNTESTED_TEXT)
    if (getattr(settings, "remake", None) or {}).get("remake_bombchu_shop_open"):
        out.append("remake_bombchu_shop_open (the Bombchu Shop, its door and sign, the Bazaar keeper's talk, the "
                   "delivery Goron)")
    return out

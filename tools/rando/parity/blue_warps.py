"""Blue warps that stay out of the way: the boss's reward is handed over where the warp stands, and the warp drops Link
at the door he came in by, as the age he is.

The remake gives each boss's reward in a scene somewhere else: the Deku Tree's meadow, Death Mountain, Zora's Fountain,
or the Chamber of Sages. Those scenes load the boss's own area at a fixed age, so with moved dungeons a warp threw Link
across the map (and made an adult a child at the Deku Tree). With the story skipped they're a load or two of nothing.

On with remake_skip_story or with shuffled dungeon entrances. For each boss:
- give: before the light takes Link up, the reward goes out like an item the mailbox hands over (_archipelago_give has
  every kind of item). An Ice Trap calls the trap, another player's item its found text. Then the reward scene's
  played flag, which is what marks the check.
- writes: after the light, everything the skipped scenes leave behind (their played flags, the quest steps, the sages'
  counter, the lake's water, the clock). It's the list in WARPS, read off the scenes.
- landing: every level change the warp can end on goes to the door's own landing for the age Link is. At the boss's
  own door that's the spot the game's repeat visit uses, with its short arrival. Behind a moved door it's that
  dungeon's warp spot (PADS), or the doorstep of a dungeon that has none. Without moved dungeons Phantom Ganon's warp
  still ends by the Deku Tree, as in the game.
OoTR puts its blue warps behind the same doors, so logic needs nothing else.
"""
import json
import os

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

FILE = "Dm_SY_BancChange_EscapeDungeon"
JABU = "Dm_InsideJabu_Jabu_0050"  # Barinade's first clear: the choice and the light are a scene of its own
AGES = ("child", "adult")


def _played(*scenes):
    return [("flag", f"HavePlayedEvent.{s}", True) for s in scenes]


def _next_sages(other):
    """After Fire and Water the sages' story moves on, further once both are awake."""
    return [("if", "AllSage_IsAfter_Step01_00_02_Exp", False, [
        ("if", "AllSage_IsAfter_Step01_Exp", True, [
            ("if", f"{other}_IsCompleted_Exp", True, [("step", "AllSage", "Step01_00_02", True)]),
            ("if", f"{other}_IsCompleted_Exp", False, [("step", "AllSage", "Step01_00_01", True)])])])]


def _last_sage(other):
    return [("if", f"HavePlayedEvent.{other}", True, _played("Dm_SageRoom_0010") + [
        ("if", "AllSage_IsAfter_Step02_Exp", False, [("step", "AllSage", "Step02", False)])])]


COUNT = ("int", "AllSage_AwakeSageCount", -1)

# boss -> exit: the way out of its dungeon, scene: the reward scene (its played flag marks the check), quest,
# give: [(file, what leads to the light on the first clear, the light's first step)], "case": a switch's case
# rise: [(file, the light's last step, what it leads to, where a finished boss's warp goes on)]
# land: [(file, level change, the age it's for, the step after it)], writes (see _steps)
WARPS = {
    "Queen Gohma": {
        "exit": "Deku Tree Lobby -> KF Outside Deku Tree", "scene": "Dm_Kokiri_0130", "quest": "Get_StoneOfForest",
        "give": [(FILE, {"event": "Event242", "case": 0}, "Event6")],
        "rise": [(FILE, "Event6", "Event9", "Event11")], "land": [(FILE, "Event10", "child", None)],
        "writes": _played("Dm_Kokiri_0080", "Dm_Kokiri_0095", "Dm_Kokiri_0090", "Dm_Kokiri_0140")
        + [("step", "Get_StoneOfForest", "Complete", True), ("stones",),
           ("if", "Goto_HyruleCastle_IsAfter_Ready_Exp", False, [("step", "Goto_HyruleCastle", "Step01", True)]),
           ("flag", "NaviHint_Disp_FieldHint_01", False)]},
    "King Dodongo": {
        "exit": "Dodongos Cavern Beginning -> Death Mountain", "scene": "Dm_DeathMtTrail_0025",
        "quest": "Get_StoneOfFire", "give": [(FILE, {"event": "Event153"}, "Event56")],
        "rise": [(FILE, "Event56", "Event58", "Event58")],
        "land": [(FILE, "Event53", "child", None), (FILE, "Event57", "adult", None)],
        "writes": [("flag", "Get_StoneOfFire_TektiteDelete", True)] + _played("Dm_DeathMtTrail_0020")
        + [("step", "Get_StoneOfFire", "Complete", False), ("call", "DoorOfTime:DoorOfTime_CheckStoneNum"),
           ("call", "SubEvent_GetEponaSong:GetEponaSong_StepCheck"),
           ("if", "Meet_GreatFairy_IsAfter_GoToTopOfMountain_Exp", False,
            [("step", "Meet_GreatFairy", "GoToTopOfMountain", False)])]},
    "Barinade": {
        "exit": "Jabu Jabus Belly Beginning -> Zoras Fountain", "scene": "Dm_ZoraFountain_0030",
        "quest": "Get_StoneOfWater",
        "give": [(JABU, {"event": "Event85"}, "Event25"), (JABU, {"event": "Event148"}, "Event49")],
        "rise": [(JABU, "Event93", "Event90", "Event90"), (JABU, "Event174", "Event170", "Event170")],
        "land": [(JABU, "Event90", None, "Event92"), (JABU, "Event170", None, "Event172"),
                 (FILE, "Event79", "child", None)],
        "writes": _played("Dm_ZoraFountain_0020")
        + [("step", "Get_StoneOfWater", "Complete", False), ("call", "DoorOfTime:DoorOfTime_CheckStoneNum"),
           ("call", "SubEvent_GetEponaSong:GetEponaSong_StepCheck")]},
    "Phantom Ganon": {
        "exit": "Forest Temple Lobby -> SFM Forest Temple Entrance Ledge", "scene": "Dm_Awake_Forest_Get",
        "quest": "SageOfForest", "give": [(FILE, {"event": "Event156"}, "Event197")],
        "rise": [(FILE, "Event197", "Event204", "Event200")], "land": [(FILE, "Event209", "adult", None)],
        "writes": _played("Dm_Awake_Forest", "Dm_Kokiri_0158", "Dm_Kokiri_0160", "Dm_Kokiri_0162")
        + [("flag", "AllSage_AwakeSage_Fire_Or_Forest", True), COUNT, ("step", "SageOfForest", "Complete", False),
           ("if", "AllSage_IsAfter_Step01_Exp", False, [("step", "AllSage", "Step01_00", True)])]},
    "Volvagia": {
        "exit": "Fire Temple Lower -> DMC Fire Temple Entrance", "scene": "Dm_Awake_Fire_Get", "quest": "SageOfFire",
        "give": [(FILE, {"event": "Event155"}, "Event19")],
        "rise": [(FILE, "Event19", "Event30", "Event25")], "land": [(FILE, "Event25", "adult", None)],
        "writes": _played("Dm_Kakariko_0025", "Dm_Awake_Fire", "Dm_DeathMtCrater_0010")
        + [("flag", "AllSage_AwakeSage_Fire_Or_Forest", True), ("step", "SageOfFire", "Complete", True), COUNT]
        + _next_sages("SageOfWater")},
    "Morpha": {
        "exit": "Water Temple Lobby -> Lake Hylia", "scene": "Dm_Awake_Water_Get", "quest": "SageOfWater",
        "give": [(FILE, {"event": "Event188", "case": 0}, "Event62")],
        "rise": [(FILE, "Event62", "Event67", "Event71")], "land": [(FILE, "Event71", "adult", None)],
        "writes": [("flag", "SageOfWater_EscapeFromWaterTemple", True), ("flag", "MiniGame_Fishing_Rainy", False)]
        + _played("Dm_Awake_Water", "Dm_LakeHrl_0020")
        + [("copy", "Event69"), ("flag", "SageOfWater_Icedelete", True),
           ("flag", "Npc_Zora_011_IsRedIcejustafter", False), COUNT, ("step", "SageOfWater", "Complete", True),
           ("call", "AllSage:GoneSheik_And_Meet")] + _next_sages("SageOfFire")},
    "Bongo Bongo": {
        "exit": "Shadow Temple Entryway -> Graveyard Warp Pad Region", "scene": "Dm_Awake_Shadow_Get",
        "quest": "SageOfShadow", "give": [(FILE, {"event": "Event166"}, "Event109")],
        "rise": [(FILE, "Event109", "Event112", "Event121")], "land": [(FILE, "Event113", "adult", None)],
        "writes": _played("Dm_Awake_Shadow") + _last_sage("Dm_Awake_Spirit")
        + [COUNT, ("step", "SageOfShadow", "Complete", False),
           ("if", "AllSage_IsAfter_Step01_00_02_Exp", False, [("step", "AllSage", "Step01_00_03", True)])]},
    "Twinrova": {
        "exit": "Spirit Temple Lobby -> Desert Colossus From Spirit Lobby", "scene": "Dm_Awake_Spirit_Get",
        "quest": "SageOfSpirit", "give": [(FILE, {"event": "Event170"}, "Event140")],
        "rise": [(FILE, "Event140", "Event161", "Event164")], "land": [(FILE, "Event163", "adult", None)],
        "writes": _played("Dm_Awake_Spirit") + [("step", "SageOfSpirit", "Complete", True)]
        + _last_sage("Dm_Awake_Shadow") + [COUNT]},
}

# where a warp lands behind each of these doors (a start position both ages' levels have, the repeat visit's)
PADS = {
    "Deku Tree Lobby -> KF Outside Deku Tree": {"child": ("KokiriForest_Child", "WarpFromDekuTree"),
                                                "adult": ("KokiriForest_Adult", "WarpFromForestTemple")},
    "Dodongos Cavern Beginning -> Death Mountain": ("DeathMountainTrail", "DodongoCavernFront"),
    "Jabu Jabus Belly Beginning -> Zoras Fountain": ("ZoraFountain", "EntrancePos"),
    "Forest Temple Lobby -> SFM Forest Temple Entrance Ledge": ("SacredForestMeadow", "ForestMinuet"),
    "Fire Temple Lower -> DMC Fire Temple Entrance": ("DeathMountainCrater", "FireBolero"),
    "Water Temple Lobby -> Lake Hylia": ("HyruleField", "WaterSerenade"),
    "Shadow Temple Entryway -> Graveyard Warp Pad Region": ("Graveyard", "ShadowNocturne"),
    "Spirit Temple Lobby -> Desert Colossus From Spirit Lobby": ("DesertColossus", "SpiritRequiem"),
}


def moved(settings):
    return settings.shuffle_dungeon_entrances != "off"


def active(settings):
    from parity import extras_story
    return moved(settings) or bool(extras_story.value(settings, "remake_skip_story"))


def pad(door, age):
    p = PADS[door]
    return p[age] if isinstance(p, dict) else (f"{p[0]}_{age.capitalize()}", p[1])


def landings(world, boss):
    """{age: (level, start position, at the boss's own door, the flag that picks the level's other version or None)},
    for each age. An age the door has no spot for gets the other one's."""
    from parity import entrances
    own = WARPS[boss]["exit"]
    e = world.get_entrance(own)
    door = e.replaces.name if moved(world.settings) and e.replaces is not None else own
    out = {}
    for age in AGES:
        if door in PADS:
            out[age] = (*pad(door, age), door == own, None)
            continue
        t = entrances.table()["entrances"][door]["target"].get(age)
        if t:
            alt = t["fields"].get("IsAlternativeGameDataBool") if age == "adult" else None
            out[age] = (t["level"], t["start"], False, alt)
    if not out:
        raise RuntimeError(f"blue_warps: nothing to land on behind {boss}'s door ({door})")
    for age, other in (AGES, AGES[::-1]):
        out.setdefault(age, out.get(other))
    return out


# Steps
def _flag(name, value, nxt):
    return {"actor": "GameDataActor", "action": "EventTriggerSetGameDataBool",
            "params": {"GameDataName": name, "Index": -1, "Value": value}, "next": nxt}


def _ask(name, yes, no):
    from parity import _story_conditions as C
    return C._bool_query(name, yes, no)


def _steps(nodes, steps, nxt, settings, prefix):
    """Adds `steps` (the write lists above) to `nodes`, ending at `nxt`. Returns the first label."""
    for i, st in reversed(list(enumerate(steps))):
        lab, kind = f"{prefix}{i}", st[0]
        if kind == "flag":
            nodes[lab] = _flag(st[1], st[2], nxt)
        elif kind == "int":
            nodes[lab] = {"actor": "GameDataActor", "action": "EventTriggerAddOrSubGameDataInt",
                          "params": {"GameDataName": st[1], "Index": -1, "Value": st[2]}, "next": nxt}
        elif kind == "step":
            nodes[lab] = {"actor": "ChallengeSystemActor", "action": "EventExecuteProgressChallengeStep",
                          "params": {"ChallengeName": st[1], "StepName": st[2], "IsIgnoreCompletedChallenge": st[3],
                                     "IsIgnoreChallengeProgressUI": True, "IsWaitEnd": True},
                          "new_actor": True, "next": nxt}
        elif kind == "call":
            nodes[lab] = {"call": st[1], "next": nxt}
        elif kind == "copy":
            nodes[lab] = {"copy": st[1], "next": nxt}
        elif kind == "if":
            inner = _steps(nodes, st[3], nxt, settings, f"{lab}_")
            nodes[lab] = _ask(st[1], *((inner, nxt) if st[2] else (nxt, inner)))
        elif kind == "stones":  # the Door of Time's own check after the Forest stone (story.door_of_time)
            if settings.open_door_of_time != "stones":
                continue
            from parity import _story_conditions as C
            nodes[f"{lab}o"] = _flag("Market_Child_TimeTempleDoor_Opened", True, nxt)
            more, lab = C.scene_nodes(("flags", list(C.STONE_STAGES), 3), f"{lab}s", f"{lab}o", nxt)
            nodes.update(more)
        else:
            raise ValueError(kind)
        nxt = lab
    return nxt


def give_nodes(world, loc, mods, nxt):
    """({label: node}, start, plan part) that hands over what's at `loc` and goes on at `nxt`."""
    from parity import _archipelago_give as ag
    from parity import archipelago, chests
    item = world.get_location(loc).item.name
    if item == "Ice Trap":
        call = chests.trap_call(world, loc)
        return {"trap": {"call": call, "next": nxt}}, "trap", {"_ice_sensor": True} if call == chests.scenes.CALL else {}
    if item in archipelago.PLACEHOLDER_NAMES:
        return {"found": {"call": archipelago.found_call(loc, world), "next": nxt}}, "found", {}
    lf = ag.leaf(item, world, world.settings, mods)
    nodes = json.loads(json.dumps(lf["nodes"]))
    for n in nodes.values():
        if n.get("next") == ag.DONE:
            n["next"] = nxt
        if "actor" in n:
            n["new_actor"] = True  # Barinade's scene declares few of them
    return nodes, lf["start"], lf["plan"]


def boss_plan(world, boss, mods):
    """(events, plan part, read-back record) for one boss."""
    w, s = WARPS[boss], world.settings
    key = "Rando_BW_" + boss.replace(" ", "")
    events, rb = [], {"scene": w["scene"], "give": [], "rise": [], "land": []}
    nodes, start, part = give_nodes(world, boss, mods, "got")
    nodes["got"] = _flag(f"HavePlayedEvent.{w['scene']}", True, "AFTER")
    nodes["bw_in"] = {"actor": "Player_Event", "action": "EventTriggerParticipateEvent", "params": {}, "next": "bw_off"}
    nodes["bw_off"] = {"actor": "Player_Event", "action": "EventPlayerUnequip", "params": {"IsWaitEnd": True},
                       "next": start}
    for i, (file, lead, light) in enumerate(w["give"]):
        g = f"{key}_Give{i}"
        n = {k: dict(v, next=f"@{light}") if v.get("next") == "AFTER" else dict(v) for k, v in nodes.items()}
        events += [{"file": file, "flowchart": file, "add_graph": g, "nodes": n, "start": "bw_in"},
                   dict(lead, file=file, flowchart=file, next=f"{g}_bw_in")]
        rb["give"].append([file, lead, light])
    for i, (file, last, was, again) in enumerate(w["rise"]):
        g, n = f"{key}_Left{i}", {}
        first = _steps(n, w["writes"], f"@{again}", s, "w")
        n["done"] = _ask(f"{w['quest']}_IsCompleted_Exp", f"@{was}", first)
        events += [{"file": file, "flowchart": file, "add_graph": g, "nodes": n, "start": "done"},
                   {"file": file, "flowchart": file, "event": last, "next": f"{g}_done"}]
        rb["rise"].append([file, last, f"{g}_done"])
    if not moved(s) and boss == "Phantom Ganon":  # its warp to the Deku Tree stays where the game has it
        return events, part, rb
    lands = landings(world, boss)
    for i, (file, change, age_of, after) in enumerate(w["land"]):
        g = f"{key}_Land{i}"
        nxt = f"@{after}" if after else None
        n = {"age": {"actor": "Player_Event", "query": "EventQueryPlayerIsChild", "params": {},
                     "cases": {0: "child", 1: "adult"}}}
        for age, (level, spot, own, alt) in lands.items():
            over = {"NextBanc": level, "NextStartPos": spot, "BootEventName": ""}
            if own and boss == "Barinade" and file == JABU and age == "child":  # the repeat visit's arrival
                over["BootEventName"] = "Dm_ZoraFountain_0040"
            elif own and age == age_of:  # the game's own short arrival, as it is
                over = {}
            n[age] = {"copy": change, "params_over": over, "next": nxt} if over else {"copy": change, "next": nxt}
            if over:
                rb["land"].append([level, spot])
            if alt:
                n[age + "_alt"] = {"copy": change, "params_over": dict(over, NextBanc=level + "_Alternative"),
                                   "next": nxt}
                rb["land"].append([level + "_Alternative", spot])
                n[age + "_ask"] = _ask(alt, age + "_alt", age)
                n["age"]["cases"][AGES.index(age)] = age + "_ask"
        events += [{"file": file, "flowchart": file, "add_graph": g, "nodes": n, "start": "age"},
                   {"file": file, "flowchart": file, "event": change, "bypass": f"{g}_age"}]
    return events, part, rb


def world_plan(settings, world):
    if not active(settings):
        return {}
    from parity import archipelago
    mods = archipelago._mods()
    plan = {"events": [], "_got_flags": {}, "_blue_warps": {}, "_verify_plugins": ["blue_warps"]}
    for boss, w in WARPS.items():
        events, part, rb = boss_plan(world, boss, mods)
        archipelago._merge(plan, part)
        plan["events"] += events
        plan["_got_flags"][boss] = {"t": "bool", "n": f"HavePlayedEvent.{w['scene']}"}
        plan["_blue_warps"][boss] = rb
    return plan


def untested(settings):
    return ["blue warps (reward at the warp, landing at the door)"] if active(settings) else []


def verify(patch, plan, romfs):
    """Reads the warps back from a built patch: each boss's light is only reached on a first clear through a step that
    writes the reward scene's flag, the step after the light goes on into the writes, and no level change the warp can
    end on leads to the Chamber of Sages or to a place that isn't one of its landings. Returns [problem]."""
    import sys
    sys.path.insert(0, os.path.join(HERE, "tools"))
    from romtools import Romfs
    from evfl import Evfl
    from parity._story_build import newest, flat
    fs = Romfs(romfs, os.path.join(HERE, "original"), [patch])
    out, flows = [], {}
    for file in (FILE, JABU):
        rel, _ = newest(romfs, file)
        flows[file] = next(f for f in Evfl(fs.read(rel)).flowcharts if f["name"] == file)

    def act(fc, e):
        if e["type"] != "action":
            return e["type"], {}
        return fc["actors"][e["actor"]]["actions"][e["action"]], flat(e.get("params"), {})

    def walk(fc, i, stop=""):
        seen, todo = set(), [i]
        while todo:
            i = todo.pop()
            if i is None or i >= len(fc["events"]) or i in seen:
                continue
            seen.add(i)
            e = fc["events"][i]
            if e["name"] != stop:
                todo += [e.get("next"), e.get("join")] + [c["next"] for c in e.get("cases") or []]
                todo += list(e.get("forks") or [])
        return [fc["events"][i] for i in sorted(seen)]
    for boss, rb in (plan.get("_blue_warps") or {}).items():
        for file, lead, light in rb["give"]:
            fc = flows[file]
            ev = {e["name"]: e for e in fc["events"]}
            e = ev[lead["event"]]
            path = walk(fc, e["cases"][lead["case"]]["next"] if "case" in lead else e.get("next"), light)
            wrote = [p for a, p in (act(fc, x) for x in path) if a == "EventTriggerSetGameDataBool"
                     and p.get("GameDataName") == f"HavePlayedEvent.{rb['scene']}" and p.get("Value") is True]
            if not wrote or ev[light] not in path:
                out.append(f"blue warps: {boss}: the light isn't reached through the reward ({file} {lead['event']})")
        for file, last, done in rb["rise"]:
            fc = flows[file]
            ev = {e["name"]: e for e in fc["events"]}
            nxt = ev[last].get("next")
            if nxt is None or fc["events"][nxt]["name"] != done:
                out.append(f"blue warps: {boss}: {file} {last} doesn't go on into the writes")
                continue
            first = next(c["next"] for c in ev[done]["cases"] if c["value"] == 1)
            ends = [p for a, p in (act(fc, x) for x in walk(fc, first)) if a == "EventReserveBancChange"]
            bad = [p.get("NextBanc") for p in ends if p.get("NextBanc") == "SageRoom" or p.get("BootEventName") == ""
                   and [p.get("NextBanc"), p.get("NextStartPos")] not in rb["land"]]
            if not ends or bad:
                out.append(f"blue warps: {boss}: after the light the warp ends on {bad or 'nothing'}")
    return out

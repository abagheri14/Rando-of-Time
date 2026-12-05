"""shuffle_gerudo_card: the Gerudo Card makes Link a member, wherever he finds it.

In the remake nothing about membership looks at the card. The guards, the Gerudo who talk to members (the gatekeeper,
the Training Ground's fee keeper, the archery host and the rest) and the archery course all follow the Spirit quest:
they treat you as a member once it's past Step01, which the fourth carpenter's card scene sets. With the card shuffled
that's the wrong way round, so here the card counts too:
- the guards: in each fortress map module whose guards watch for Link, every guard's EnableSecurityGuard now also
  needs "no card" (a new AND of its old source and a reader of NO_CARD_EXP). The jail Gerudo (CarpenterSet modules,
  Common_58a8) and Room_06_1561's Gerudo never watch, so they stay as they are.
- the 14 Gerudo schedules that hide a member's talk behind SageOfSpirit_IsAfter_Step01_Exp read MEMBER_EXP (past
  Step01 or the card) instead, and so does the archery host's ready schedule in Pack/AIScheduleParam.
- the archery course's start area (Area_a5fa) is made for MEMBER_EXP too.
Who stands where (the Logic_Create / Logic_Delete swaps) and the carpenters' rescue still follow the quest step, and
the gatekeeper's first talk only moves the quest to Step02 once the rescue got it there (story.gate_fixes).
"""
from collections import defaultdict

QUEST_EXP = "SageOfSpirit_IsAfter_Step01_Exp"
CARD = "IsGet.Item_Token_Gerudo"
MEMBER_EXP = "Rando_GerudoMember_Exp"
NO_CARD_EXP = "Rando_GerudoNoCard_Exp"
EXPRESSIONS = {MEMBER_EXP: [[10, QUEST_EXP], [0, CARD], [4]],  # past Step01 OR the card
               NO_CARD_EXP: [[0, CARD], [5]]}                   # NOT the card
GUARD = "ActorLogicNpcSecurityGuard"
SECURITY = "EnableSecurityGuard"
# map module -> how many of its guards have their security fed by a node (the game files as we know them)
GUARD_MODULES = {
    "Logic/GerudoFortress_Common_178b.logic.module.ainb": 1,
    "Logic/GerudoFortress_Common_1d80.logic.module.ainb": 1,
    "Logic/GerudoFortress_Level_Exterior_01_a401.logic.module.ainb": 8,
    "Logic/GerudoFortress_Level_Room_02_5d06.logic.module.ainb": 3,
    "Logic/GerudoFortress_Level_Room_05_ee1c.logic.module.ainb": 1,
    "Logic/GerudoFortress_Level_Room_06_ade9.logic.module.ainb": 2,
    "Logic/MiniGame_HorsebackArchery_8380.logic.module.ainb": 1,
}
# nodes copied into each module: an expression reader (it reads QUEST_EXP there) and an AND
READER = ("Logic/GerudoFortress_Level_Room_06_ade9.logic.module.ainb", 18, "HoldGameDataGetBoolExpSimple")
AND = ("Logic/GerudoFortress_Common_178b.logic.module.ainb", 7, "OperateAND")  # one with a list of sources
ARCHERY = ("Logic/MiniGame_HorsebackArchery_8380.logic.module.ainb", "Area_a5fa")
SCHEDULE = "Component/AIScheduleParam/{}.game__component__AIScheduleParam.bgyml"
MEMBERS = ("Npc_Gerudo_003_Adult", "Npc_Gerudo_004", "Npc_Gerudo_006", "Npc_Gerudo_007", "Npc_Gerudo_009",
           "Npc_Gerudo_010", "Npc_Gerudo_011", "Npc_Gerudo_012", "Npc_Gerudo_013", "Npc_Gerudo_014",
           "Npc_Gerudo_015", "Npc_Gerudo_016", "Npc_Gerudo_017", "Npc_Gerudo_018")
SCHEDULE_PACK = "Pack/AIScheduleParam.pack.zs"
PACKED = ("Minigame_HorsebackArchery_Ready_Npc_Gerudo_008",)


def _name(a, i):
    from ainb import NODE_TYPES
    n = a.nodes[i]
    return n["name"] or NODE_TYPES.get(n["type"], "?")


def _input(a, i, name):
    return next((e for es in a.nodes[i]["inputs"].values() for e in es if e["name"] == name), None)


def _instance(a, i):
    return next((e["value"] for e in a.nodes[i]["properties"].get("string", []) if e["name"] == "InstanceName"), "")


def watching_guards(a):
    """{(source node, its output's name): [guard nodes]} for the guards whose security a node feeds."""
    out = defaultdict(list)
    for i in range(len(a.nodes)):
        if _name(a, i) != GUARD:
            continue
        e = _input(a, i, SECURITY)
        if e is None:
            raise RuntimeError(f"guard node {i} has no {SECURITY} input")
        if e["node"] <= -100:
            raise RuntimeError(f"guard node {i} reads its security from a list of sources")
        if e["node"] >= 0:
            out[(e["node"], a.nodes[e["node"]]["outputs"]["bool"][e["plug"]]["name"])].append(i)
    return dict(out)


def _schedule_flags(data):
    from romtools import byml_load
    return [c.get("ConditionFlag") for c in byml_load(data, allow_big=True)[0].get("ConditionalSchedule") or []]


def romfs(patch=None):
    """The game files (vanilla, or with a built patch over them)."""
    import os
    import romtools
    from . import _songs_trade_ops as ops
    root = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
    return romtools.Romfs(root, os.path.join(ops.HERE, "original"), [patch] if patch else [])


def plan(fs):
    """(ainb ops, byml ops, packs ops, new expressions, note), checked against the game files first."""
    from ainb import Ainb
    from romtools import sarc_files
    src = Ainb(fs.raw(READER[0]))
    e = _input(src, READER[1], "GameDataNameBoolExp")
    if _name(src, READER[1]) != READER[2] or e is None or e["value"] != QUEST_EXP:
        raise RuntimeError(f"{READER[0]}: node {READER[1]} no longer reads {QUEST_EXP} (game update?)")
    g = Ainb(fs.raw(AND[0]))
    if _name(g, AND[1]) != AND[2] or _input(g, AND[1], "BoolMulti")["node"] > -100:
        raise RuntimeError(f"{AND[0]}: node {AND[1]} is no longer an {AND[2]} of several sources (game update?)")
    ainb_ops, note = [], {"guards": {}}
    for f, count in GUARD_MODULES.items():
        a = Ainb(fs.raw(f))
        groups = watching_guards(a)
        if sum(len(g) for g in groups.values()) != count:
            raise RuntimeError(f"{f}: {sum(len(g) for g in groups.values())} guards watch for Link, not {count} "
                               f"(game update?)")
        # copies go at the end, so the reader is node len(a.nodes). A copy's new source list names plain indices.
        reader = len(a.nodes)
        edits = [{"copy": {"from": {"file": READER[0]}, "nodes": [READER[1]], "label": "nocard", "follow": False}},
                 {"set_input": {"node": f"nocard:{READER[1]}", "name": "GameDataNameBoolExp", "value": NO_CARD_EXP}}]
        for k, ((s, out), guards) in enumerate(sorted(groups.items())):
            lab = f"gate{k}:{AND[1]}"
            edits.append({"copy": {"from": {"file": AND[0]}, "nodes": [AND[1]], "label": f"gate{k}", "follow": False,
                                   "values": {str(AND[1]): {"BoolMulti": [[s, out], [reader, "Bool"]]}}}})
            edits += [{"feed": {"from": lab, "output": "True", "to": g, "input": SECURITY}} for g in guards]
            for g in guards:
                note["guards"].setdefault(f, []).append([_instance(a, g), s, out])
        if f == ARCHERY[0]:
            area = next((i for i in range(len(a.nodes)) if _instance(a, i) == ARCHERY[1]), None)
            c = _input(a, area, "Logic_Create") if area is not None else None
            if c is None or c["node"] < 0 or _name(a, c["node"]) != "HoldChallengeCurrentStepCheckOrder" or \
                    a.nodes[c["node"]]["outputs"]["bool"][c["plug"]]["name"] != "IsAfter":
                raise RuntimeError(f"{f}: {ARCHERY[1]} is no longer made once the quest is past a step (game update?)")
            edits += [{"copy": {"from": {"file": READER[0]}, "nodes": [READER[1]], "label": "member", "follow": False}},
                      {"set_input": {"node": f"member:{READER[1]}", "name": "GameDataNameBoolExp", "value": MEMBER_EXP}},
                      {"feed": {"from": f"member:{READER[1]}", "output": "Bool", "to": area, "input": "Logic_Create"}}]
            note["archery_area"] = [f, ARCHERY[1], area]
        ainb_ops.append({"file": f, "edits": edits})
    sel = f"ConditionalSchedule.[ConditionFlag={QUEST_EXP}].ConditionFlag"
    byml_ops = []
    for npc in MEMBERS:
        path = SCHEDULE.format(npc)
        if _schedule_flags(fs.raw(path)).count(QUEST_EXP) != 1:
            raise RuntimeError(f"{path}: doesn't check {QUEST_EXP} once (game update?)")
        byml_ops.append({"file": path, "set": {sel: MEMBER_EXP}})
    packed = sarc_files(fs.read(SCHEDULE_PACK))
    packs_ops = []
    for name in PACKED:
        path = SCHEDULE.format(name)
        if path not in packed or _schedule_flags(packed[path]).count(QUEST_EXP) != 1:
            raise RuntimeError(f"{SCHEDULE_PACK}: {path} doesn't check {QUEST_EXP} once (game update?)")
        packs_ops.append({"pack": SCHEDULE_PACK, "file": path, "set": {sel: MEMBER_EXP}})
    note["schedules"] = list(MEMBERS) + [f"{SCHEDULE_PACK}:{n}" for n in PACKED]
    note["member_exp"], note["no_card_exp"] = MEMBER_EXP, NO_CARD_EXP
    return ainb_ops, byml_ops, packs_ops, dict(EXPRESSIONS), note


def verify(fs, vanilla, note):
    """Reads the card edits back from the built game files: every watching guard's security is an AND of its vanilla
    source and a NO_CARD_EXP reader, the archery area is made for MEMBER_EXP, and each schedule reads MEMBER_EXP where
    it read the quest step (and nothing else in it moved)."""
    from ainb import Ainb
    from romtools import byml_load, sarc_files
    bad = []
    for f in GUARD_MODULES:
        old, new = Ainb(vanilla.raw(f)), Ainb(fs.raw(f))
        for (s, out), guards in watching_guards(old).items():
            for g in guards:
                e = _input(new, g, SECURITY)
                gate = e["node"] if e and e["node"] >= 0 else None
                if gate is None or _name(new, gate) != "OperateAND" or \
                        new.nodes[gate]["outputs"]["bool"][e["plug"]]["name"] != "True":
                    bad.append(f"{f}: guard {_instance(new, g)}'s security isn't read from a new AND")
                    continue
                m = _input(new, gate, "BoolMulti")
                base, cnt = -100 - m["node"], m["plug"]
                srcs = [(x[0], new.nodes[x[0]]["outputs"]["bool"][x[1]]["name"]) for x in new.multi[base:base + cnt]]
                rd = [x for x, o in srcs if _name(new, x) == "HoldGameDataGetBoolExpSimple" and o == "Bool"]
                if len(srcs) != 2 or srcs[0] != (s, out) or len(rd) != 1 or \
                        _input(new, rd[0], "GameDataNameBoolExp")["value"] != NO_CARD_EXP:
                    bad.append(f"{f}: guard {_instance(new, g)}'s AND reads {srcs}, not its old source and the card")
        if f == ARCHERY[0]:
            area = next(i for i in range(len(new.nodes)) if _instance(new, i) == ARCHERY[1])
            c = _input(new, area, "Logic_Create")
            if c["node"] < 0 or _name(new, c["node"]) != "HoldGameDataGetBoolExpSimple" or \
                    _input(new, c["node"], "GameDataNameBoolExp")["value"] != MEMBER_EXP:
                bad.append(f"{f}: {ARCHERY[1]} isn't made for {MEMBER_EXP}")

    def same_but_flag(o, n, path):
        yo, yn = byml_load(o, allow_big=True)[0], byml_load(n, allow_big=True)[0]
        flags = [c.get("ConditionFlag") for c in yn.get("ConditionalSchedule") or []]
        if flags.count(MEMBER_EXP) != 1 or QUEST_EXP in flags:
            bad.append(f"{path}: conditions {flags}")
            return
        for c in yn["ConditionalSchedule"]:
            if c.get("ConditionFlag") == MEMBER_EXP:
                c["ConditionFlag"] = QUEST_EXP
        if yo != yn:
            bad.append(f"{path}: changed besides its member check")
    for npc in MEMBERS:
        path = SCHEDULE.format(npc)
        same_but_flag(vanilla.raw(path), fs.raw(path), path)
    po, pn = sarc_files(vanilla.read(SCHEDULE_PACK)), sarc_files(fs.read(SCHEDULE_PACK))
    for name in PACKED:
        path = SCHEDULE.format(name)
        same_but_flag(po[path], pn[path], f"{SCHEDULE_PACK}:{path}")
    return bad

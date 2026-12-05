"""Ganon's door check, in every seed (story plugin). If you walk up to the boss door at the top of Ganon's Tower
without what the fight and the escape need, Navi tells you what's missing and asks if you want to go in anyway. "No"
is picked at first (and B picks it too), so you can't lock yourself into a fight you can't win by mashing A, but you
can still go in on purpose.

What the game does (read from the files, data/rando/story_data.json):
- The boss door runs Common_Dungeon_OpenShutterMove:UnlockGanonBossRoomMoveTo0. Its first step (Event307) walks Link
  up to the door, then the fork Event304 unlocks the chain and opens the door.
- Navi's tip lines (NaviTips) are two calls: NaviEventCommon:InitTalk_NaviPlayerSide_CloseCamera, then
  NaviEventCommon:EventTalk_Navi_WithPlayerTalk, whose Navi EventTalk takes its MessageId from the call.
- Navi's questions use NaviEventCommon:EventTalk_Navi_WithPlayerTalk_Choice2 instead, whose EventTalk also takes the
  answers from the call (ChoiceNumber, ChoiceLabel1-4, ChoiceDefaultNo, ChoiceCancelNo), then
  GameSystemActor:EventQueryTalkChoice2 says which one you picked (0 = the first). The running man's race asks that
  way (Npc_Hylia_RunningMan_Adult Event192). A ChoiceLabel is a message label in the question's own text file.

What this changes: new steps in front of Event304, so after the walk and before the chain. They ask the pouch for
each thing Ganon's logic needs (data/rando/logic/ganon_collapse.json):
- Light Arrows
- the Bow (either of its pouch actors, tools/progressive.py)
- Magic (either meter)
- the Longshot, unless the tower escape is skipped (no_escape_sequence). With the collapse trick on
  (logic_remake_glitch_collapse_hookshot) the Hookshot with the Megaton Hammer passes too.
The pouch and not IsGet, so starting items (a silent pouch add) count for sure. With anything missing, Navi names
what (one line for each set of missing things), then asks "Go in anyway?". "No" ends the flow there: the chain stays
locked and you can come back later. "Yes" goes on to the chain and the door like nothing happened. The answers are the
game's own "Yes." / "No." from the boss rush's question (SubEvent_AllBossBattle 0009 / 0010), copied in every language
to labels 9998 / 9999 of our text file. The boss rush (DreamWorld) skips the check, like the soul check does.
The Master Sword isn't on the list: the final battle hands it over anyway (_story_master_sword.py).
The soul checks (extras_story, extras_souls) hook Event307, in front of the walk, so they still run first: without
Ganondorf's soul the door never asks, it just stays shut."""
import json
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, os.path.join(HERE, "tools", "rando"))

DOOR = ("Common_Dungeon_OpenShutterMove", "UnlockGanonBossRoomMoveTo0", "Event307", "Event304")
NAVI_CAMERA = "NaviEventCommon:InitTalk_NaviPlayerSide_CloseCamera"
NAVI_ASK = "NaviEventCommon:EventTalk_Navi_WithPlayerTalk_Choice2"
ANSWERS = (("9998", "EventFlowMsg/SubEvent_AllBossBattle.msbt", "0009"),  # Yes.
           ("9999", "EventFlowMsg/SubEvent_AllBossBattle.msbt", "0010"))  # No.
ASK = {"ChoiceNumber": 2, "ChoiceLabel1": 9998, "ChoiceLabel2": 9999, "ChoiceLabel3": 0, "ChoiceLabel4": 0,
       "ChoiceDefaultNo": 1, "ChoiceCancelNo": 1}
QUESTION = "Go in anyway?"
PAGE = "{tag:0,4}"  # the game's page break
TEXT_FILE = "EventFlowMsg/Item_Event.msbt"
LABEL = "Rando_GanonDoor_"
COLLAPSE_TRICK = "logic_remake_glitch_collapse_hookshot"
WIDTH = 50  # the game's own Navi lines are up to about 50 characters wide


def _actor(name):
    """The pouch actor config/item_map.json gives for an OoTR item."""
    with open(os.path.join(HERE, "config", "item_map.json"), encoding="utf-8") as f:
        return json.load(f)["items"][name]


def needs(settings, world=None):
    """[(name, [[pouch actor, ...], ...])]: what Ganon's logic asks for, each as alternatives that pass when every
    actor in one of them is in the pouch."""
    import progressive
    ws = getattr(world, "settings", None) or settings

    def any_tier(group, tiers=None):
        t = progressive.PROGRESSIVE[group]["tiers"]
        return [[o] for tier in (tiers or t) for o in progressive.owned_by(tier)]
    hook, long_ = progressive.PROGRESSIVE["Progressive Hookshot"]["tiers"]
    out = [("Light Arrows", [[_actor("Light Arrows")]]),
           ("the Bow", any_tier("Bow", progressive.PROGRESSIVE["Bow"]["tiers"][:1])),
           ("Magic", any_tier("Magic Meter"))]
    if not getattr(ws, "no_escape_sequence", False):
        alts = [[o] for o in progressive.owned_by(long_)]
        if COLLAPSE_TRICK in (getattr(ws, "allowed_tricks", None) or ()):
            alts += [[o, _actor("Megaton Hammer")] for o in progressive.owned_by(hook)]
        out.append(("the Longshot", alts))
    return out


def text(names):
    """Navi's line for the missing things."""
    names = [x.replace(" ", " ") for x in names]  # a name stays on one line (textwrap breaks at ASCII spaces)
    lst = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    wrapped = "\n".join(textwrap.wrap(f"We still need {lst}.", WIDTH)).replace(" ", " ")
    return "Wait, Link! We're not ready for Ganondorf yet.\n" + wrapped + PAGE + QUESTION


def message_id(mask):
    return f"{TEXT_FILE[:-5]}:{LABEL}{mask}"


def nodes(want):
    """(nodes, start) for story.Plan.pre_hook: the boss rush check, then the pouch questions as a tree (each need
    splits on owned / missing, so every leaf knows exactly what's missing), then Navi's line for that set and her
    question: "Yes" goes on to the door, "No" ends it."""
    n = {"dream": {"actor": "GameSystemActor", "query": "EventQueryIsDreamWorld", "cases": {0: "NEXT", 1: None}}}

    def at(i, mask):
        if i == len(want):
            return f"say{mask}" if mask else "NEXT"
        return f"q{i}_{mask}_0_0"
    n["dream"]["cases"][1] = at(0, 0)
    for i, (_, alts) in enumerate(want):
        for mask in range(1 << i):
            have, miss = at(i + 1, mask), at(i + 1, mask | 1 << i)
            for a, alt in enumerate(alts):
                for k, actor in enumerate(alt):
                    yes = f"q{i}_{mask}_{a}_{k + 1}" if k + 1 < len(alt) else have
                    no = f"q{i}_{mask}_{a + 1}_0" if a + 1 < len(alts) else miss
                    n[f"q{i}_{mask}_{a}_{k}"] = {"actor": "PouchSystemActor", "query": "EventQueryIsExistInPouch",
                                                 "params": {"Actor": actor, "Num": 1}, "new_actor": True,
                                                 "cases": {0: yes, 1: no}}
    for mask in range(1, 1 << len(want)):
        n[f"say{mask}"] = {"call": NAVI_CAMERA, "next": f"talk{mask}"}
        n[f"talk{mask}"] = {"call": NAVI_ASK, "params": dict(ASK, MessageId=message_id(mask)), "next": f"pick{mask}"}
        n[f"pick{mask}"] = {"actor": "GameSystemActor", "query": "EventQueryTalkChoice2", "cases": {0: "NEXT", 1: None}}
    return n, "dream"


def _missing(want, mask):
    return [want[i][0] for i in range(len(want)) if mask >> i & 1]


def hooks(p, settings, world):
    from parity import story
    info = story._step(DOOR[0], DOOR[3])
    if info["preds"] != [["next", DOOR[2], None]]:
        raise RuntimeError(f"_ganon_door: {DOOR[0]} {DOOR[3]} has other ways in: {info['preds']}")
    entry = story.DATA["entries"][DOOR[0]].get(DOOR[1])
    if entry != DOOR[2]:
        raise RuntimeError(f"_ganon_door: {DOOR[1]} starts at {entry}, expected {DOOR[2]}")
    n, start = nodes(needs(settings, world))
    p.pre_hook(DOOR[0], DOOR[3], n, start)


def world_plan(settings, world):
    want = needs(settings, world)
    msgs = [{"lang": "*", "file": TEXT_FILE, "label": f"{LABEL}{mask}", "markup": text(_missing(want, mask)),
             "add": True} for mask in range(1, 1 << len(want))]
    msgs += [{"lang": "*", "file": TEXT_FILE, "label": label, "add": True, "copy_from": {"file": src, "label": from_}}
             for label, src, from_ in ANSWERS]
    return {"text": msgs, "_ganon_door": {"needs": want}, "_verify_plugins": ["_ganon_door"]}


def UNTESTED(settings):
    return ["Ganon's door check (Navi names what's missing and asks; No keeps the door shut, Yes opens it)"]


def _walk(fc, start, owned, dream, answer=1):
    """The steps a run from step index `start` takes with `owned` in the pouch, picking choice `answer` when asked:
    [(kind, params)], ending with ("door", None) at Event304 or ("end", None)."""
    from parity._story_build import step_info
    path, i = [], start
    for _ in range(400):
        if i is None or i >= len(fc["events"]):
            return path + [("end", None)]
        e = fc["events"][i]
        if e["name"] == DOOR[3]:
            return path + [("door", None)]
        info = step_info(fc, e)
        if info["kind"].startswith("query "):
            if info["kind"].endswith(".EventQueryIsExistInPouch"):
                v = 0 if info["params"].get("Actor") in owned and info["params"].get("Num") == 1 else 1
            elif info["kind"].endswith(".EventQueryIsDreamWorld"):
                v = 0 if dream else 1
            elif info["kind"].endswith(".EventQueryTalkChoice2"):
                path.append(("choice", None))
                v = answer
            else:
                return path + [("unexpected", info["kind"])]
            i = next((c["next"] for c in e.get("cases") or [] if c["value"] == v), None)
            continue
        if not e["name"].startswith("Rando_CaseEnd"):  # the patcher's do-nothing step for a case that ends
            path.append((info["kind"], info["params"]))
        i = e.get("next")
    return path + [("loop", None)]


def verify(patch, plan, romfs):
    """[problem]: every mix of owned and missing things reads back from the patched door flow (the door opens
    straight away only with all of them; otherwise Navi's close camera, her line naming exactly what's missing with
    the Yes / No question, then the end for "No" and the door for "Yes"), the boss rush goes straight through, and
    the lines and answers are in the patched English text."""
    import itertools
    import romtools
    import msbt
    from evfl import Evfl
    note = plan.get("_ganon_door") or {}
    want = [(name, [list(a) for a in alts]) for name, alts in note.get("needs") or []]
    if not want:
        return ["_ganon_door: no needs in the plan"]
    fs = romtools.Romfs(romfs, os.path.join(HERE, "original"), [patch])
    rel = f"Event/EventFlow/{DOOR[0]}.bfevfl.zs"
    fc = next(f for f in Evfl(fs.read(rel)).flowcharts if f["name"] == DOOR[0])
    by = {e["name"]: e for e in fc["events"]}
    start = by[DOOR[2]].get("next")
    bad = []
    if fc["events"][start]["name"] == DOOR[3]:
        return [f"_ganon_door: {DOOR[2]} still goes straight to {DOOR[3]}"]
    files = msbt.read_archive(fs, "USen")
    lines = msbt.Msbt(files[msbt._member(files, TEXT_FILE)])
    if _walk(fc, start, set(), True)[-1] != ("door", None):
        bad.append("_ganon_door: the boss rush doesn't go straight to the door")
    for mask in range(1 << len(want)):
        # the fewest actors that give exactly this mix: one alternative of each owned need
        for picks in itertools.product(*[alts if not mask >> i & 1 else [[]] for i, (_, alts) in enumerate(want)]):
            owned = {a for alt in picks for a in alt}
            # an owned alternative of one need mustn't complete another need's alternative by accident
            if any(mask >> i & 1 and any(set(alt) <= owned for alt in alts) for i, (_, alts) in enumerate(want)):
                continue
            path = _walk(fc, start, owned, False)
            if not mask:
                if path != [("door", None)]:
                    bad.append(f"_ganon_door: with {sorted(owned)} the door doesn't open: {path[:4]}")
                continue
            want_ask = dict(ASK, MessageId=message_id(mask))
            for answer, end in ((1, ("end", None)), (0, ("door", None))):
                path = _walk(fc, start, owned, False, answer)
                got = [(k, {x: p[x] for x in want_ask if p and x in p} or None) for k, p in path[:-1]]
                if got != [(f"call {NAVI_CAMERA}", None), (f"call {NAVI_ASK}", want_ask), ("choice", None)] or \
                        path[-1] != end:
                    bad.append(f"_ganon_door: with {sorted(owned)} missing {_missing(want, mask)}, answer {answer}: "
                               f"{path[:5]}")
            label = f"{LABEL}{mask}"
            if label not in lines:
                bad.append(f"_ganon_door: no text {label}")
            elif lines.markup(label) != text(_missing(want, mask)):
                bad.append(f"_ganon_door: {label} says {lines.markup(label)!r}")
    game = msbt.read_archive(romtools.Romfs(romfs, os.path.join(HERE, "original")), "USen")  # the answers are the
    boss = msbt.Msbt(game[msbt._member(game, ANSWERS[0][1])])                               # game's own, unshuffled
    for label, _, from_ in ANSWERS:
        if label not in lines or lines.markup(label) != boss.markup(from_):
            bad.append(f"_ganon_door: answer {label} isn't the game's {from_} ({boss.text(from_)!r})")
    return bad

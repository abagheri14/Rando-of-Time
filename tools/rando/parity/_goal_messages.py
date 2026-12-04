"""remake_goal_messages (OOTRR's event quests, as a message): the item get that reaches a goal's count says so, once.

The goals are the seed's count conditions (_story_conditions.requirement): the rainbow bridge, the Light Arrow
cutscene and Ganon's boss key, each when it waits for Spiritual Stones, Medallions, both, Gold Skulltula Tokens or
hearts. Vanilla and open ones need no telling, and a Triforce Hunt tells its own count (and the bridge's and Light
Arrow cutscene's, when they're on pieces: _gaps_triforce).

How: a segment after the pouch add (parity/_after_add.py). It asks whether the item just added is a kind some goal
counts (the stones, the Medallions, the token, heart pieces and containers), waits the frames a save write takes to
land (write_read_check.settle), then for each goal not told yet (a saved Bool of ours) asks its condition (a new
expression, the same one the game's own check uses) and, once it holds, shows its line in the game's system text
style and marks it told. Anything else goes straight on, so other gets cost a few name compares."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))

GRAPH = "Rando_Goal"
MSBT = "EventFlowMsg/Dm_SY_Get.msbt"
MSG = "EventFlowMsg/Dm_SY_Get:{}"
YES, NO = 0, 1
KIND_WORDS = {"stones": ("Spiritual Stone", "Spiritual Stones"), "medallions": ("Medallion", "Medallions"),
              "dungeons": ("Stone or Medallion", "Stones and Medallions"),
              "tokens": ("Gold Skulltula Token", "Gold Skulltula Tokens"), "hearts": ("heart", "hearts")}
GOALS = (  # (key, OoTR setting, _story_conditions prefix, what it opens)
    ("Bridge", "bridge", "bridge", "The rainbow bridge to Ganon's Castle\nis there for you now."),
    ("Lacs", "lacs_condition", "lacs", "Sheik is waiting for you in the Temple\nof Time."),
    ("GanonKey", "shuffle_ganon_bosskey", "ganon_bosskey", "The lock at the top of Ganon's Tower\nwill open for you now."),
)
HEART_ACTORS = ("Obj_Heart_Piece", "Obj_Heart_Container")
TOKEN_ACTOR = "Item_Token_Gold"


def goals(settings):
    """[(key, setting value, requirement, line)] of the seed's goals worth telling."""
    from parity import _story_conditions as C
    out = []
    for key, setting, prefix, opens in GOALS:
        kind = getattr(settings, setting, None)
        if kind not in KIND_WORDS or C.triforce_count(settings, prefix) is not None:  # pieces: the piece says it
            continue
        req = C.requirement(settings, prefix)
        n = req[2] if req[0] == "flags" else (req[2] // 4 if kind == "hearts" else req[2])
        out.append((key, kind, req, f"You have {n} {KIND_WORDS[kind][n != 1]}!\n{opens}"))
    return out


def actors_for(req, kind):
    if req[0] == "flags":
        return [f.split(".", 1)[1] for f in req[1]]  # IsGet.Item_Medal_Forest -> Item_Medal_Forest
    return list(HEART_ACTORS) if kind == "hearts" else [TOKEN_ACTOR]


def told(key):
    return f"Rando_Goal{key}_Told"


def exp(key):
    return f"Rando_Goal{key}_Exp"


def plan(settings):
    """(segment builder or None, gamedata op, text ops, read-back)."""
    from parity import _story_conditions as C
    from parity import _after_add
    from write_read_check import settle
    gs = goals(settings)
    if not gs:
        return None, {}, [], {}
    names = list(dict.fromkeys(a for _, kind, req, _ in gs for a in actors_for(req, kind)))

    def build(after):
        n = _after_add.name_checks(names, "settle", after)
        n["settle"] = settle("g0_told")
        for k, (key, _, _, _) in enumerate(gs):
            nxt = f"g{k + 1}_told" if k + 1 < len(gs) else after
            n[f"g{k}_told"] = {"actor": "GameDataActor", "query": "EventQueryIsGameDataBool",
                               "params": {"GameDataName": told(key), "Index": -1},
                               "cases": {YES: nxt, NO: f"g{k}_due"}}
            n[f"g{k}_due"] = {"actor": "GameDataActor", "query": "EventQueryIsGameDataBoolExp",
                              "params": {"GameDataName": exp(key)}, "cases": {YES: f"g{k}_say", NO: nxt}}
            n[f"g{k}_say"] = {"actor": "SystemTextNPC", "action": "EventTalk",
                              "params": {"IsWaitEnd": True, "IsCloseDialog": True, "IsOverrideStyle": True,
                                         "OverrideStyle": 4, "MessageId": MSG.format(f"Rando_Goal_{key}")},
                              "next": f"g{k}_mark"}
            n[f"g{k}_mark"] = {"actor": "GameDataActor", "action": "EventTriggerSetGameDataBool",
                               "params": {"GameDataName": told(key), "Value": True, "Index": -1}, "next": nxt}
        return GRAPH, n, "is0"
    gamedata = {"add_bools": {told(key): False for key, _, _, _ in gs},
                "add_boolexp": {exp(key): C.expression(req) for key, _, req, _ in gs}}
    text = [{"lang": "*", "file": MSBT, "label": f"Rando_Goal_{key}", "markup": line, "add": True}
            for key, _, _, line in gs]
    rb = {"goals": [[key, kind, line] for key, kind, _, line in gs], "names": names}
    return build, gamedata, text, rb


def verify(patch, rb, romfs, after):
    """Reads the segment back: each goal asks its told flag, then its expression, then says its line and marks it."""
    from romtools import Romfs, byml_load, murmur3_32
    from evfl import Evfl
    fs = Romfs(romfs, os.path.join(HERE, "original"), [patch])
    fc = Evfl(fs.read("Event/EventFlow/GetPouchContent.bfevfl.zs")).flowcharts[0]
    by = {e["name"]: e for e in fc["events"]}
    evs = fc["events"]
    bad = []

    def param(e, k):
        v = ((e.get("params") or {}).get("items") or {}).get(k)
        return v.get("value") if isinstance(v, dict) else v

    def to(e, case=None):
        if e is None:
            return None
        i = e.get("next") if case is None else next((c["next"] for c in e.get("cases") or [] if c["value"] == case),
                                                     None)
        return evs[i]["name"] if i is not None and i < len(evs) else None
    gd = byml_load(fs.read("GameData/GameDataList.Product.110.byml.zs"), allow_big=True)[0]["Data"]
    exps, bools = {e["Hash"] for e in gd["BoolExp"]}, {e["Hash"] for e in gd["Bool"]}
    goals_ = rb.get("goals") or []
    for k, (key, _, _) in enumerate(goals_):
        nxt = f"{GRAPH}_g{k + 1}_told" if k + 1 < len(goals_) else after
        q, due, say, mark = (by.get(f"{GRAPH}_g{k}_{x}") for x in ("told", "due", "say", "mark"))
        if None in (q, due, say, mark):
            bad.append(f"goal messages: {key}'s steps are missing")
            continue
        if param(q, "GameDataName") != told(key) or to(q, YES) != nxt or to(q, NO) != f"{GRAPH}_g{k}_due":
            bad.append(f"goal messages: {key} doesn't ask {told(key)} first")
        if param(due, "GameDataName") != exp(key) or to(due, YES) != f"{GRAPH}_g{k}_say" or to(due, NO) != nxt:
            bad.append(f"goal messages: {key} doesn't ask {exp(key)}")
        if param(say, "MessageId") != MSG.format(f"Rando_Goal_{key}") or to(say) != f"{GRAPH}_g{k}_mark":
            bad.append(f"goal messages: {key}'s line isn't said")
        if param(mark, "GameDataName") != told(key) or param(mark, "Value") is not True or to(mark) != nxt:
            bad.append(f"goal messages: {key} isn't marked told")
        if murmur3_32(exp(key).encode()) not in exps or murmur3_32(told(key).encode()) not in bools:
            bad.append(f"goal messages: {exp(key)} or {told(key)} isn't in the GameDataList")
    return bad

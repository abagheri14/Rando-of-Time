"""remake_gerudo_bridge_open (OOTRR's gerudo_bridge_open): the bridge over Gerudo Valley's gorge is mended from the
start, so an adult walks to the fortress side without Epona, the Longshot or the carpenters.

In the plain game everything about the bridge reads SageOfSpirit_IsAfter_Step01_Exp (the carpenters' rescue):
- MODULE, the valley's prefab logic: an AND of that expression picks the mended bridge (Obj_GerudoValley_Bridge_A_02)
  over the broken one (A_01) and Epona's two jump spots. Its input holds true now.
- PARAM, the valley's GameBancParam: the navmesh with the mended bridge (NavMeshSceneAndConditionUnits) and the
  fortress preload as you walk up to the bridge (OptimizeChangeBancUnits, by the expression's hash).
- The two ChangeBancBeforehandAnchor actors at the bridge (adult Dynamic and Static maps), the same preload.
Those read Rando_Always_Exp now (_story_traps adds it to every seed: childhood or not childhood). The carpenters' tent
props (TentProp_*) keep following the rescue, they're the camp, not the bridge, and so does the module's other
reader (SageOfSpirit_ApproarchedBridge once a rescued adult walks up). The logic lets an adult cross both ways.
Not tried in the game yet."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))

SETTING = "remake_gerudo_bridge_open"
OLD = "SageOfSpirit_IsAfter_Step01_Exp"
MODULE = "Logic/GerudoValley_Adult_Prefab_9e43.logic.module.ainb"
PARAM = "Banc/GameBancParam/GerudoValley_Adult.game__banc__GameBancParam.bgyml"
MAPS = ("Banc/GerudoValley/GerudoValley_Adult_Dynamic.bcett.byml.zs",
        "Banc/GerudoValley/GerudoValley_Adult_Static.bcett.byml.zs")
FIXED = "Obj_GerudoValley_Bridge_A_02_e280"
BROKEN = "Obj_GerudoValley_Bridge_A_01_3ac8"
READ = "HoldGameDataGetBoolExpSimple"
GATE = "OperateAND"
ANCHOR = "ChangeBancBeforehandAnchor"
CAMP = "Land_GerudoValley_TentProp_"


def always():
    from parity import _story_traps
    return _story_traps.LAKE_OWL_CASTLE[4]


def _fs(romfs, patch=None):
    import romtools
    return romtools.Romfs(romfs, os.path.join(HERE, "original"), [patch] if patch else [])


def _module(fs):
    import ainb
    return ainb.Ainb(fs.raw(MODULE))


def _instance(n):
    return next((p["value"] for p in n["properties"]["string"] if p["name"] == "InstanceName"), None)


def gate(a):
    """(the AND node picking the bridge, the node reading OLD that feeds it)."""
    reads = [i for i, n in enumerate(a.nodes) if n["name"] == READ
             and any(x["name"] == "GameDataNameBoolExp" and x["value"] == OLD for x in n["inputs"]["string"])]
    hits = []
    for i, n in enumerate(a.nodes):
        if n["name"] != GATE:
            continue
        x = next((x for x in n["inputs"]["bool"] if x["name"] == "BoolMulti"), None)
        if x is not None and x["node"] in reads:
            hits.append((i, x["node"]))
    if len(hits) != 1:
        raise RuntimeError(f"{SETTING}: {MODULE} has {len(hits)} single-input ANDs of {OLD}, not one")
    g = hits[0][0]
    fed = {_instance(a.nodes[i]): x["plug"] for i, n in enumerate(a.nodes)
           for x in n["inputs"]["bool"] if x["name"] == "Logic_Create" and x["node"] == g}
    if fed.get(FIXED) != 1 or fed.get(BROKEN) != 0:
        raise RuntimeError(f"{SETTING}: {MODULE}'s gate doesn't pick {FIXED} over {BROKEN} ({fed})")
    return hits[0]


def _param_sets(y):
    import romtools
    h = romtools.murmur3_32(OLD)
    sets = {}
    for k, u in enumerate(y.get("NavMeshSceneAndConditionUnits") or []):
        if u.get("ConditionGameDataPath") == OLD:
            sets[f"NavMeshSceneAndConditionUnits.{k}.ConditionGameDataPath"] = always()
    for k, u in enumerate(y.get("OptimizeChangeBancUnits") or []):
        if u.get("EnableGameDataHash") == h:
            sets[f"OptimizeChangeBancUnits.{k}.EnableGameDataHash"] = romtools.murmur3_32(always())
    return sets


def plan(romfs):
    """(placement ops, byml ops, ainb ops, read-back) for remake_gerudo_bridge_open."""
    import romtools
    fs = _fs(romfs)
    g, _ = gate(_module(fs))
    ainb_ops = [{"file": MODULE, "note": SETTING,
                 "edits": [{"cut": {"node": g, "input": "BoolMulti", "value": True}}]}]
    sets = _param_sets(romtools.byml_load(fs.raw(PARAM))[0])
    kinds = sorted({k.split(".")[0] for k in sets})
    if kinds != ["NavMeshSceneAndConditionUnits", "OptimizeChangeBancUnits"]:
        raise RuntimeError(f"{SETTING}: {PARAM} reads {OLD} in {kinds}")
    byml_ops = [{"file": PARAM, "set": sets, "note": SETTING}]
    placements, anchors = [], []
    for f in MAPS:
        for a in romtools.byml_load(fs.read(f))[0]["Actors"]:
            if (a.get("Dynamic") or {}).get("EnableGameData") == OLD:
                if a.get("Gyaml") != ANCHOR:
                    raise RuntimeError(f"{SETTING}: {f} {a.get('Gyaml')} {a.get('Hash')} reads {OLD} too")
                placements.append({"file": f, "hash": str(a["Hash"]), "set": {"Dynamic.EnableGameData": always()}})
                anchors.append([f, str(a["Hash"])])
            elif (a.get("Presence") or {}).get("FlagName") == OLD and not str(a.get("Gyaml")).startswith(CAMP):
                raise RuntimeError(f"{SETTING}: {f} {a.get('Gyaml')} shows by {OLD} and isn't a tent prop")
    if len(anchors) != 2:
        raise RuntimeError(f"{SETTING}: {len(anchors)} preload anchors read {OLD}, not 2")
    rb = {"gate": g, "param": sorted(sets), "anchors": anchors}
    return placements, byml_ops, ainb_ops, rb


def verify(patch, rb, romfs):
    """[problem] reading the mended bridge back from a built patch."""
    import romtools
    fs = _fs(romfs, patch)
    bad = []
    a = _module(fs)
    x = next((x for x in a.nodes[rb["gate"]]["inputs"]["bool"] if x["name"] == "BoolMulti"), None)
    if x is None or x["node"] >= 0 or x["value"] is not True:
        bad.append(f"{SETTING}: {MODULE} node {rb['gate']} doesn't always pick the mended bridge")
    if _param_sets(romtools.byml_load(fs.raw(PARAM))[0]):
        bad.append(f"{SETTING}: {PARAM} still reads {OLD}")
    y = romtools.byml_load(fs.raw(PARAM))[0]
    for path in rb["param"]:
        k, i, field = path.split(".")
        v = y[k][int(i)][field]
        if v not in (always(), romtools.murmur3_32(always())):
            bad.append(f"{SETTING}: {PARAM} {path} is {v!r}")
    for f, h in rb["anchors"]:
        act = next((a for a in romtools.byml_load(fs.read(f))[0]["Actors"] if str(a.get("Hash")) == h), None)
        if act is None or (act.get("Dynamic") or {}).get("EnableGameData") != always():
            bad.append(f"{SETTING}: {f} anchor {h} doesn't read {always()}")
    return bad

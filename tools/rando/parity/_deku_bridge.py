"""remake_deku_bridge_safe (OOTRR's deku_bridge_safe): the wooden bridge in the Deku Tree's slingshot room never
breaks, so a missed jump or a bad drop never sends you down to the basement for it.

The bridge is two falling floor pieces (InsideTheDekuTree_Static: A_01 and A_02). Each one's AI waits on two things
before it falls: a fall message from the other piece, or Link standing on it (QueryPhysicsIsSpreadSupportActive). Both
waits are a BoolSelector reading the query, and those two inputs hold false now, so neither piece ever shakes, sends
or falls. The stair piece (A_03) has no AI and stays as it is.

A_01's graph (AI/Obj_FallFloor_A_01.root.ainb) also sits in the Shadow Temple floor's pack, as the parent of that
floor's own AI info. The Shadow Temple floor runs its own graph (Obj_ShadowTemple_FallingFloor_A_01.root), so it's
untouched; the copy in its pack gets the same bytes so every pack still agrees (tools/packpaths.py).

A bridge that already broke in a save stays broken (its own save flag). The logic doesn't change: OoTR never needs the
bridge to stay up. Not tried in the game yet."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))

SETTING = "remake_deku_bridge_safe"
FLOORS = (("Pack/Actor/Obj_InsideTheDekuTree_FallingFloor_A_01.pack.zs", "AI/Obj_FallFloor_A_01.root.ainb"),
          ("Pack/Actor/Obj_InsideTheDekuTree_FallingFloor_A_02.pack.zs",
           "AI/Obj_InsideTheDekuTree_FallingFloor_A_02.root.ainb"))
SHADOW = ("Pack/Actor/Obj_ShadowTemple_FallingFloor_A_01.pack.zs",
          "AI/AIInfo/Obj_ShadowTemple_FallingFloor_A_01.engine__actor__AIInfo.bgyml",
          "Work/AI/Root/Obj_ShadowTemple_FallingFloor_A_01.root.ain")
RECEIVE = "QueryInsideTheDekuFallingFloorReceiveFallMessage"
SUPPORT = "QueryPhysicsIsSpreadSupportActive"
SELECTOR = 7  # BoolSelector (ainb.NODE_TYPES)
INPUT = "Input"


def _fs(romfs, patch=None):
    import romtools
    return romtools.Romfs(romfs, os.path.join(HERE, "original"), [patch] if patch else [])


def _graph(fs, pack, graph):
    import ainb
    import romtools
    return ainb.Ainb(romtools.sarc_files(fs.read(pack))[graph])


def _input(n):
    return next((x for x in (n.get("inputs") or {}).get("bool") or [] if x["name"] == INPUT), None)


def _readers(a, q):
    """[(node, input name)] of every input fed by node q, a multi-input's entries too."""
    out = []
    for i, n in enumerate(a.nodes):
        for kind in (n.get("inputs") or {}).values():
            for x in kind or []:
                if x["node"] == q:
                    out.append((i, x["name"]))
                elif x["node"] <= -100:
                    b = -100 - x["node"]
                    if any(m[0] == q for m in a.multi[b:b + x["plug"]]):
                        out.append((i, x["name"]))
    return out


def sites(a, graph):
    """{query name: selector index} for the two waits of a floor graph."""
    out = {}
    for query in (RECEIVE, SUPPORT):
        qs = [i for i, n in enumerate(a.nodes) if n["name"] == query]
        if len(qs) != 1:
            raise RuntimeError(f"{SETTING}: {graph} has {len(qs)} {query} nodes, not one")
        readers = _readers(a, qs[0])
        if len(readers) != 1 or a.nodes[readers[0][0]]["type"] != SELECTOR or readers[0][1] != INPUT:
            raise RuntimeError(f"{SETTING}: {graph}'s {query} feeds {readers}, not one BoolSelector {INPUT}")
        out[query] = readers[0][0]
    return out


def plan(romfs):
    """(ainb ops, read-back) for remake_deku_bridge_safe."""
    import packpaths
    fs = _fs(romfs)
    import romtools
    info = romtools.byml_load(romtools.sarc_files(fs.read(SHADOW[0]))[SHADOW[1]])[0]
    if info.get("RootAIRef") != SHADOW[2]:
        raise RuntimeError(f"{SETTING}: the Shadow Temple floor doesn't run its own graph any more")
    ops, rb = [], []
    for pack, graph in FLOORS:
        a = _graph(fs, pack, graph)
        s = sites(a, graph)
        packs = sorted(packpaths.index(romfs).get(graph) or ())
        if pack not in packs:
            raise RuntimeError(f"{SETTING}: {pack} doesn't hold {graph}")
        ops.append({"pack": packs if len(packs) > 1 else pack, "file": graph, "note": SETTING,
                    "edits": [{"cut": {"node": i, "input": INPUT, "value": False}} for i in s.values()]})
        rb.append({"pack": pack, "file": graph, "sites": s})
    return ops, rb


def verify(patch, rb, romfs):
    """[problem] reading the two pinned graphs back from a built patch."""
    fs = _fs(romfs, patch)
    bad = []
    for f in rb:
        a = _graph(fs, f["pack"], f["file"])
        for query, sel in f["sites"].items():
            e = _input(a.nodes[sel]) if sel < len(a.nodes) else None
            if a.nodes[sel]["type"] != SELECTOR or e is None or e["node"] >= 0 or e["value"] is not False:
                bad.append(f"{SETTING}: {f['file']} node {sel} still reads {query}")
            q = next(i for i, n in enumerate(a.nodes) if n["name"] == query)
            if _readers(a, q):
                bad.append(f"{SETTING}: {f['file']}'s {query} still feeds {_readers(a, q)}")
    return bad

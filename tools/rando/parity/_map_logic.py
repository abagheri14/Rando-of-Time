"""Reads the map tracker's logic back from a built patch (tools/rando/logic_map.py): the icons' expressions and the
logic ones they point at."""
import os

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def verify(patch, plan, romfs):
    """Every map expression is in the patch's GameDataList the way the plan has it, and each expression one points at
    comes before it in the list. [problem]"""
    from romtools import Romfs, byml_load, murmur3_32
    want = {}
    ops = plan.get("gamedata")
    for op in [ops] if isinstance(ops, dict) else ops or []:
        exps = op.get("add_boolexp") or {}
        if any(n.startswith("RandoLogic_") for n in exps):
            want.update(exps)
    if not want:
        return ["map logic: the plan has no logic expressions"]
    fs = Romfs(romfs, os.path.join(HERE, "original"), [patch])
    rows = byml_load(fs.read("GameData/GameDataList.Product.110.byml.zs"), allow_big=True)[0]["Data"]["BoolExp"]
    at = {int(r["Hash"]): k for k, r in enumerate(rows)}
    bad = []
    for name, steps in want.items():
        k = at.get(murmur3_32(name))
        if k is None:
            bad.append(f"map logic: no expression {name}")
            continue
        planned = [[int(x[0])] + [murmur3_32(v) if isinstance(v, str) else int(v) for v in x[1:]] for x in steps]
        if [[int(v) for v in s] for s in rows[k]["Values"]] != planned:
            bad.append(f"map logic: {name} isn't the planned expression")
        for x in steps:
            if x[0] in (10, 13) and at.get(murmur3_32(x[1]), len(rows)) >= k:  # (13: logic_map.MEMO_EXP)
                bad.append(f"map logic: {name} points at {x[1]}, which doesn't come before it")
    return bad[:20] + ([f"map logic: ... {len(bad) - 20} more"] if len(bad) > 20 else [])

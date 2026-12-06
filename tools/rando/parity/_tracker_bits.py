"""Taken bits for the map tracker (rando/native_tracker.py, remake_native_tracker): a saved bit for every check that
only the object's own save row records.

Placed hearts, rupees and heart pieces, boss heart containers and Gold Skulltulas remember they're taken in their
placement's own row (Bool64bitKey). A map expression can't read those rows (it reads Bools, bool-array elements and
numbers), so each of those checks gets a bit of the drops plugin's checked array (drops.CHECKED_ARRAY), set the moment
its item is taken. The map hides the icon by it, and the trackers read it like a respawn spot's bit.
- A placed pickup carries its bit as an instance parameter of its blackboard table (GOT_KEY, 0 = none). Taking it runs
  its root AI's take branch (AI.Global's DropItem.root: the drops plugin's take branch; Obj_Heart_Piece.root: its own
  death branch), which now also sets CHECKED_ARRAY[GOT_KEY]. A dropped pickup has no placement, so it has 0 (bit 0,
  which no spot uses).
- A Gold Skulltula carries its bit as the drops plugin's DROP_CHK_KEY. It hands the bit to its drop with the rest of
  its drop's parameters (drops._chk_hand, the respawn model's hand-over), so its token, or whatever tokensanity puts
  there, sets it when taken (the token's death branch, the pickups' take branch, the carrier's death branch). A drop
  that can't record anything (a fairy, an ice trap's keese) sets it when it appears, next to the Save on spawn gate.
Everything here is added after the plugins made the plan, and only when the map tracker is on.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
for _p in (os.path.join(HERE, "tools"), os.path.join(HERE, "tools", "rando")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import drops as D  # noqa: E402  tools/rando/drops.py

GOT_KEY = "RandoGot"  # a placed pickup's taken bit (S32 instance parameter of its blackboard table; 0 = none)
PICKUP_TABLE = {"AI/DropItem.root.ainb": D._BB_DROPITEM, D.HP_AI: D.CARRIER_TABLE}  # root AI -> the table it reads
GS = "Enemy_Skulltula_Gold"
GS_DROP_NODE = "OneShotDropSetOverWriteParam"
GS_HASH_NODE = "QueryBlackboardOverwriteParamAddNoRespawnGmdHash"


class BitsError(RuntimeError):
    pass


def _placements_by_hash():
    """{hash: [drop-map placement]} over every drop-map entry (its "file", "hash", "actor", "category")."""
    m = D._map()
    out = {}
    for sec in ("drops", "new", "extras"):
        for e in (m.get(sec) or {}).values():
            for p in e.get("placements") or []:
                rows = out.setdefault(str(p["hash"]), [])
                if not any(r["file"] == p["file"] for r in rows):
                    rows.append(p)
    return out


def _gd_ops(plan):
    gd = plan.get("gamedata")
    if gd is None:
        plan["gamedata"] = gd = []
    elif isinstance(gd, dict):
        plan["gamedata"] = gd = [gd]
    return gd


def _array_size(plan, key, name):
    return max([int((op.get(key) or {}).get(name) or 0) for op in _gd_ops(plan) if isinstance(op, dict)] or [0])


def _grow_array(plan, key, name, size):
    """Makes bool array `name` (gamedata op section `key`) at least `size` long: the op that adds it grows, or a new op
    adds it (two ops can't both add one array)."""
    ops = [op for op in _gd_ops(plan) if isinstance(op, dict) and name in (op.get(key) or {})]
    if len(ops) > 1:
        raise BitsError(f"{name} is added by {len(ops)} gamedata ops")
    if ops:
        ops[0][key][name] = max(int(ops[0][key][name]), size)
    else:
        _gd_ops(plan).append({key: {name: size}})


def _find_op(plan, file, label, node=None):
    """The plan's "ainb" op editing `file` that copies nodes under `label` (the drops plugin's own op; with `node`,
    a copy of that node), or None."""
    for op in plan.get("ainb") or []:
        if op.get("file") != file:
            continue
        for e in op.get("edits") or []:
            if "copy" in e and e["copy"].get("label") == label and (node is None or node in e["copy"]["nodes"]):
                return op
    return None


def _bb(plan, table, key, type_, instance=False):
    plan.setdefault("ainb", []).append({"pack": "*", "bb_params": [
        {"table": table, "type": type_, "key": key, "init": 0, **({"instance": True} if instance else {})}]})


def _take_branch(plan):
    """AI.Global's DropItem.root take branch (the drops plugin's, or made the same way here), the op holding it."""
    op = _find_op(plan, "AI/DropItem.root.ainb", "t")
    if op is None:
        made = D.pickup_save_ops(set(), set(D.PICKUP_SAVERS))
        plan.setdefault("ainb", []).extend(made.get("ainb") or [])
        op = _find_op(plan, "AI/DropItem.root.ainb", "t")
    if op is None:
        raise BitsError("no take branch in AI/DropItem.root.ainb")
    return op


def _got_setter(plan, file, label, parent):
    """Puts a CHECKED_ARRAY[GOT_KEY] setter under Simultaneous `parent` of `file`, right after the respawn model's
    VISIT/CHECKED pair (drops._chk_pair, which has to stay first) and before the death signal. It goes in the op adding
    that pair, ahead of it, so the pair's own "first" children land in front of it; with no such op, it's a new op."""
    edits, st = D._chk_set(label, GOT_KEY)
    edits.append({"add_child": {"parent": parent, "child": st, "first": True}})
    for op in plan.get("ainb") or []:
        if op.get("file") != file:
            continue
        at = next((k for k, e in enumerate(op.get("edits") or []) if e.get("add_child", {}).get("parent") == parent
                   and e["add_child"].get("first")), None)
        if at is not None:
            op["edits"][at:at] = edits
            return
    plan.setdefault("ainb", []).append({"pack": "*", "file": file, "edits": edits})


def _spawn_setter(op, how):
    """Appends to a Save on spawn op (drops._spawn_save_edits) a second gate: while the handed bit isn't 0, set it,
    once, as the drop appears (a fairy or keese can't record its spot otherwise)."""
    own_src, own = D.SAVE_ON_BREAK_SRC["own"]
    sel, idle = own["BoolSelector"], own["OneshotDoNothing"]
    ne_src, ne = D.SPAWN_NE_SRC
    get_edits, get = D._chk_get("tbsg", D.PICKUP_CHK_KEY)
    set_edits, st = D._chk_set("tbss", D.PICKUP_CHK_KEY)
    gate = f"tbsel:{sel}"
    op["edits"] += get_edits + set_edits + [
        {"copy": {"from": ne_src, "nodes": [ne], "label": "tbne", "follow": False, "values": {ne: {"S32": 0}}}},
        {"feed": {"from": get, "output": "S32", "to": f"tbne:{ne}", "input": "S32Base"}},
        {"copy": {"from": own_src, "nodes": [sel], "label": "tbsel", "follow": False}},
        {"copy": {"from": own_src, "nodes": [idle], "label": "tbidle", "follow": False}},
        {"feed": {"from": f"tbne:{ne}", "output": "Bool", "to": gate, "input": "Input"}},
        {"add_child": {"parent": gate, "child": st, "name": "True"}},
        {"add_child": {"parent": gate, "child": f"tbidle:{idle}", "name": "False"}},
        {"add_child": {"parent": "@Root" if how == "root" else f"sps:{D.HP_DEATH_SIM}", "child": gate}}]


def add(out_dir):
    """Gives every check of out_dir's tracker.json whose flags are all object rows ("b64") a taken bit: the placement
    edits, the AI and table edits, the bigger checked array, and plan "_tracker_bits" {location: bit} (read by
    tools/tracker/build_data.py, so run build_data.seed again after). Returns that dict."""
    p = os.path.join(out_dir, "plan.json")
    plan = json.load(open(p, encoding="utf-8"))
    tracker = json.load(open(os.path.join(out_dir, "tracker.json"), encoding="utf-8"))
    if plan.get("_tracker_bits"):
        return {}
    todo = [c for c in tracker["checks"] if c.get("flags") and all(f.get("t") == "b64" for f in c["flags"])]
    if not todo:
        return {}
    where = _placements_by_hash()
    gyaml = {}  # (file, hash) -> the type the plan gives it
    for op in plan.get("placements") or []:
        if op.get("twin") is None and "Gyaml" in (op.get("set") or {}):
            gyaml[(op["file"], str(op["hash"]))] = op["set"]["Gyaml"]
    drop_of = {}  # (file, hash) -> what a Gold Skulltula drops (Drop__DropActor), when the plan sets it
    for op in plan.get("placements") or []:
        if op.get("twin") is None and "Dynamic.Drop__DropActor" in (op.get("set") or {}):
            drop_of[(op["file"], str(op["hash"]))] = op["set"]["Dynamic.Drop__DropActor"]
    first = max(_array_size(plan, "add_bool_arrays", D.CHECKED_ARRAY), 1)
    root_ai = {}  # actor -> its root AI (drops.root_ai_of reads its pack)
    bits, ops, ais, gs_drops, gs_bits = {}, [], set(), set(), set()
    for k, c in enumerate(sorted(todo, key=lambda c: c["name"])):
        bit = first + k
        rows = [r for f in c["flags"] for r in where.get(str(f["h"]), [])]
        if not rows:
            raise BitsError(f"{c['name']}: no placement for its object rows")
        for r in rows:
            key = (r["file"], str(r["hash"]))
            if r["actor"] == GS:
                if bit >= D.FLAGLESS_VISIT0:  # its take sets the visit bit too (drops VISIT)
                    raise BitsError(f"{c['name']}: bit {bit} reaches the flagless visit bits")
                ops.append({"file": r["file"], "hash": r["hash"], "set": {f"Dynamic.{D.DROP_CHK_KEY}": bit}})
                gs_drops.add(drop_of.get(key, "Obj_Token_Gold"))
                gs_bits.add(bit)
                ais.add(GS)
                continue
            actor = gyaml.get(key, r["actor"])
            if actor not in root_ai:
                root_ai[actor] = D.root_ai_of(actor)
            ai = root_ai[actor]
            if ai not in PICKUP_TABLE:
                raise BitsError(f"{c['name']}: {actor} runs {ai}, which has no take branch here")
            ops.append({"file": r["file"], "hash": r["hash"], "set": {f"Dynamic.{GOT_KEY}": bit}})
            ais.add(ai)
        bits[c["name"]] = bit
    plan["placements"] = (plan.get("placements") or []) + ops
    last = first + len(bits)
    _grow_array(plan, "add_bool_arrays", D.CHECKED_ARRAY, last)
    if "AI/DropItem.root.ainb" in ais:
        _bb(plan, D._BB_DROPITEM, GOT_KEY, "S32", instance=True)
        _take_branch(plan)
        _got_setter(plan, "AI/DropItem.root.ainb", "tbg", "t:6")
    if D.HP_AI in ais:
        _bb(plan, D.CARRIER_TABLE, GOT_KEY, "S32", instance=True)
        _got_setter(plan, D.HP_AI, "tbh", D.HP_DEATH_SIM)
    if GS in ais:
        _grow_array(plan, "add_runtime_bool_arrays", D.VISIT_ARRAY, max(gs_bits) + 1)
        _bb(plan, D.DROP_TABLE, D.DROP_CHK_KEY, "S32", instance=True)
        # the Gold Skulltula hands its bit on with its drop's parameters, first in the chain
        hand, cadd = D._chk_hand("tbgs")
        op = _find_op(plan, D.GS_AI, "r", GS_HASH_NODE)
        if op is not None:  # the drops plugin's chain: the hash, then RespawnGmdHash (r), then the drop. Ours goes in
            # between the hash and r, by feeding r from ours where that op links it (an input is linked once per op)
            at = next((k for k, e in enumerate(op["edits"]) if e.get("link", {}).get("from") == GS_HASH_NODE
                       and e["link"].get("to") == "r:1"), None)
            if at is None:
                raise BitsError(f"{D.GS_AI}: the drops chain doesn't link the hash to r:1")
            op["edits"][at] = {"link": {**op["edits"][at]["link"], "from": cadd}}
            op["edits"][at:at] = hand + [
                {"link": {"from": GS_HASH_NODE, "output": "OverwriteParam", "to": cadd, "input": "OverwriteParam"}}]
        else:
            plan.setdefault("ainb", []).append({"pack": "*", "file": D.GS_AI, "edits": hand + [
                {"link": {"from": GS_HASH_NODE, "output": "OverwriteParam", "to": cadd, "input": "OverwriteParam"}},
                {"link": {"from": cadd, "output": "OverwriteParam", "to": GS_DROP_NODE, "input": "OverwriteParam"}}]})
        # what it drops sets the bit it was handed when taken
        if "Obj_Token_Gold" in gs_drops and _find_op(plan, D.TOKEN_AI, "tkc") is None:
            _bb(plan, D.TOKEN_TABLE, D.PICKUP_CHK_KEY, "S32")
            plan["ainb"].append({"pack": "*", "file": D.TOKEN_AI, "edits": D.token_chk_edits()})
        heart = {a for a in gs_drops if a in (D.DISGUISE_ACTOR, "Obj_Heart_Piece")}
        if heart and _find_op(plan, D.HP_AI, "hpc") is None:
            _bb(plan, D.CARRIER_TABLE, D.PICKUP_CHK_KEY, "S32")
            plan["ainb"].append({"pack": "*", "file": D.HP_AI, "edits": D.hp_chk_edits()})
        spawn = {a for a in gs_drops if a in D.SPAWN_SAVE}
        rest = gs_drops - {"Obj_Token_Gold"} - heart - spawn
        if rest:
            _take_branch(plan)  # (sets the handed bit too: drops._chk_pair under the take)
        for a in sorted(spawn):
            ai_file, how, _ = D.SPAWN_SAVE[a]
            op = _find_op(plan, ai_file, "spsel")
            if op is None:
                plan["ainb"].extend(D.spawn_save_ops({a}))
                op = _find_op(plan, ai_file, "spsel")
            if not any(e.get("copy", {}).get("label") == "tbsel" for e in op["edits"]):
                _spawn_setter(op, how)
    plan["_tracker_bits"] = dict(sorted(bits.items()))
    with open(p, "w", encoding="utf-8") as f:  # (json.dumps: the C encoder, json.dump never uses it)
        f.write(json.dumps(plan, indent=1, ensure_ascii=False))
    return bits


def verify(patch, plan, romfs):
    """Reads the taken bits back from a built patch: every placement carries its bit, the tables declare the keys,
    and the AI files set the bit. [problem]"""
    from romtools import Romfs, sarc_files, byml_load
    import ainb
    bits = plan.get("_tracker_bits") or {}
    if not bits:
        return []
    fs = Romfs(romfs, os.path.join(HERE, "original"), [patch])
    bad = []
    want = {}  # file -> {hash: (key, bit)}
    for op in plan.get("placements") or []:
        for k, v in (op.get("set") or {}).items():
            if k in (f"Dynamic.{GOT_KEY}", f"Dynamic.{D.DROP_CHK_KEY}") and op.get("twin") is None and \
                    isinstance(v, int) and v in set(bits.values()):
                want.setdefault(op["file"], {})[str(op["hash"])] = (k.split(".", 1)[1], v)
    for f, rows in sorted(want.items()):
        actors = {str(a.get("Hash")): a for a in byml_load(fs.read(f), allow_big=True)[0].get("Actors") or []}
        for h, (k, v) in sorted(rows.items()):
            got = ((actors.get(h) or {}).get("Dynamic") or {}).get(k)
            if got != v:
                bad.append(f"taken bits: {f} {h}: Dynamic.{k} is {got!r}, planned {v}")
    tables = {D._BB_DROPITEM: ("Pack/Actor/Obj_Rupee_Green.pack.zs", GOT_KEY, True),
              D.CARRIER_TABLE: ("Pack/Actor/Obj_Heart_Piece.pack.zs", GOT_KEY, True),
              D.DROP_TABLE: (D.GS_PACK, D.DROP_CHK_KEY, True)}
    for table, (pack, key, inst) in tables.items():
        files = sarc_files(fs.read(pack))
        rows = [r for arr in byml_load(files[table])[0].values() if isinstance(arr, list) for r in arr
                if isinstance(r, dict) and r.get("BBKey") == key]
        if any(op.get("bb_params") and any(s["table"] == table and s["key"] == key for s in op["bb_params"])
               for op in plan.get("ainb") or []) and not (rows and rows[0].get("IsInstanceParam") == inst):
            bad.append(f"taken bits: {pack} {table.split('/')[-1]}: no instance key {key}")
    # the setters: a QueryBlackboardGetS32 of the key feeding a CHECKED_ARRAY setter's GameDataIndex
    for pack, ai_file, key in (("Pack/Actor/Obj_Rupee_Green.pack.zs", "AI/DropItem.root.ainb", GOT_KEY),
                               ("Pack/Actor/Obj_Heart_Piece.pack.zs", D.HP_AI, GOT_KEY),
                               (D.GS_PACK, D.GS_AI, D.DROP_CHK_KEY)):
        if not any(op.get("file") == ai_file and op.get("edits") for op in plan.get("ainb") or []):
            continue
        a = ainb.Ainb(sarc_files(fs.read(pack if ai_file != "AI/DropItem.root.ainb" else D.AI_GLOBAL))[ai_file])
        reads = [i for i, n in enumerate(a.nodes) if n["name"] == "QueryBlackboardGetS32" and
                 any(e.get("name") == "BlackboardKey" and e.get("value") == key
                     for t in n["properties"].values() for e in t)]
        if not reads:
            bad.append(f"taken bits: {ai_file}: nothing reads {key}")
    return bad

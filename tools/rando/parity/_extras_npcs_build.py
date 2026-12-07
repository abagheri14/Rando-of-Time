"""Build data/rando/extras_npcs_data.json: the scene steps the extras plugin (extras_npcs.py) hooks, read from the
game files (vanilla view), so the plugin writes patch plans without the romfs.

usage: python tools/rando/parity/_extras_npcs_build.py ROMFS

Every step is found by what it does (its call, action, query and parameters), checked in every version of its file,
and recorded with its routing (next step, every step or entry leading to it). The build stops if the game differs
from what the plugin expects.
- fire_gorons: the 9 Fire Temple gorons (Npc_Goron_<n>_Adult:Talk). After the "you freed me" talk the flow fades
  out, plays the goron's run-away scene and sets Npc_Goron_<n>_Delete (saved). The fade step is the hook.
- beggar: Npc_Hylia_046_BottleShop_Child (Market child, Kakariko adult). The first step after each bottle choice
  (fish, bug, blue fire), before Link shows the bottle.
- hat: MiniGame_Fishing_Sub:Talk_TakeOffHat, the owner's "keep this a secret" talk after the hat is given back.
- pole: MiniGame_Fishing:PaymentCheck, its first step (every rental passes it) and the "not enough rupees" talk.
- big_poes: Dm_SY_InsertBottle, the two calls of :Market_Item_Bottle_TutorialEvent_ClearFlow that end the bottle
  catch (short path, then the poe checks; long path, the first catch ever).
- signs: for every sign spot with a scene row of its own (data/rando/extras_npcs.json "signs"), the row's flow
  entry and its first step.
- shared_signs: the sign spots on the generic rows every plain sign shares (SignboardCheck,
  SignboardCheck_OnlyFront). Each spot's placements, a new anchor for each and SignboardWood's read step of each row.
- sign_places: where each of those signs stands, for the map trackers (tools/tracker/spots.py).
- fish: MiniGame_Fishing's two catch entries (Step01_CatchFish_Child / _Adult, each a call of :CatchFish_Sub and
  then the end, and the only callers), Dm_SY_InsertBottle's step where the caught actor is still the guest
  performer (its EventTriggerAttentionOffClientAll), and the child Zora's Domain layout's five Animal_Fish_Blue (by
  position).
- potion_shop: Npc_Hylia_020_Shop_Child, the keeper's bug tutorial. The offer check (HaveTalked_Special of his first
  line, reached only while the tutorial isn't started; every way to the gift passes it), the bottle gift (a plain
  give routine call with the shop's camera arguments) and the bug reward (GetInEventInEquipedBottle, which pours the
  Red Potion into the bottle).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from romtools import Romfs, byml_load  # noqa: E402
import progressive  # noqa: E402
from _songs_trade_build import BuildError, load_all, params, step_info  # noqa: E402

OUT = os.path.join(HERE, "data", "rando", "extras_npcs_data.json")
SPEC = os.path.join(HERE, "data", "rando", "extras_npcs.json")
GORONS = ("001", "002", "003", "004", "005", "007", "008", "009", "010")
BOTTLES = {"fish": 4, "bugs": 8, "blue_fire": 3}  # BottleItem values the beggar's choices show


def _what(fc, e):
    if e["type"] in ("subflow", "subflow_switch"):
        return f"{e.get('flowchart') or ''}:{e['entry_point']}"
    if e["type"] == "action":
        a = fc["actors"][e["actor"]]
        return f"{a['name']}.{a['actions'][e['action']]}"
    if e["type"] == "switch":
        a = fc["actors"][e["actor"]]
        return f"{a['name']}.{a['queries'][e['query']]}"
    return e["type"]


def _reach(fc, entry):
    """Steps reachable from an entry point, in walk order."""
    ev = fc["events"]
    start = fc["entry_points"][entry]["main"]
    seen, order, stack = set(), [], [start]
    while stack:
        i = stack.pop()
        if i is None or i == 0xFFFF or i in seen or i >= len(ev):
            continue
        seen.add(i)
        order.append(ev[i])
        e = ev[i]
        nxt = [e.get("next")] + [c["next"] for c in e.get("cases", [])] + list(e.get("forks", [])) + [e.get("join")]
        stack.extend(reversed([n for n in nxt if n is not None]))
    return order


def _nx(fc, e, key="next"):
    """The step `key` points to, or None for the end."""
    j = e.get(key)
    return fc["events"][j] if j is not None and j != 0xFFFF and j < len(fc["events"]) else None


def _by_name(fc, name):
    return next(e for e in fc["events"] if e["name"] == name)


def _same(per_version, what):
    first = per_version[0][1]
    for rel, d in per_version[1:]:
        if d != first:
            raise BuildError(f"{rel}: {what} differs from {per_version[0][0]}")
    return first


def goron_data(fs, romfs):
    out = {}
    for n in GORONS:
        name = f"Npc_Goron_{n}_Adult"
        per = []
        for rel, fc in load_all(fs, romfs, name):
            steps = _reach(fc, "Talk")
            shutter = [e for e in steps if _what(fc, e) == "GameDataActor.EventQueryIsGameDataBool"
                       and params(e).get("GameDataName") == f"Npc_Goron_{n}_ShutterisOpen"]
            trans = [e for e in steps if _what(fc, e) == "EventSystemActor.EventTransition"
                     and str(params(e).get("EventName", "")).startswith("Dm_FireTemple_")]
            if len(shutter) != 1 or len(trans) != 1:
                raise BuildError(f"{rel}: {len(shutter)} cell checks, {len(trans)} run-away scenes (expected 1 and 1)")
            t = trans[0]
            delete = _nx(fc, t)
            if delete is None or _what(fc, delete) != "GameDataActor.EventTriggerSetGameDataBool" or \
                    params(delete).get("GameDataName") != f"Npc_Goron_{n}_Delete" or params(delete).get("Value") is not True:
                raise BuildError(f"{rel}: the run-away scene isn't followed by Npc_Goron_{n}_Delete = True")
            # the fade before the unequip step and the scene transition
            fades = [e for e in steps if _what(fc, e) == "UISystemActor.EventEventFadeOut"]
            fade = None
            for f in fades:
                j, hops = _nx(fc, f), 0
                while j is not None and hops < 3:
                    if j["name"] == t["name"]:
                        fade = f
                        break
                    j, hops = _nx(fc, j), hops + 1
            if fade is None:
                raise BuildError(f"{rel}: no fade-out before {t['name']}")
            preds = progressive.predecessors(fc, fade)
            talk = _by_name(fc, preds[0][1]) if len(preds) == 1 and preds[0][0] == "next" else None
            if talk is None or _what(fc, talk) != "Npc_EventStarter.EventTalk":
                raise BuildError(f"{rel}: the fade-out {fade['name']} doesn't follow the freed goron's talk alone")
            # the cell check's yes case (0) leads to the freed talk
            per.append((rel, {"file": name, "flowchart": fc["name"], "fade": step_info(fc, fade),
                              "talk": talk["name"], "message": params(talk).get("MessageId"),
                              "shutter_flag": f"Npc_Goron_{n}_ShutterisOpen", "delete_flag": f"Npc_Goron_{n}_Delete",
                              "scene": params(t).get("EventName")}))
        out[n] = _same(per, f"goron {n} steps")
    return out


def beggar_data(fs, romfs):
    name = "Npc_Hylia_046_BottleShop_Child"
    per = []
    for rel, fc in load_all(fs, romfs, name):
        found = {}
        for e in fc["events"]:
            if _what(fc, e) != "GameDataActor.EventTriggerSetGameDataBool" or \
                    params(e).get("GameDataName") != "Shop_IsUpdatableStockNumDisplay" or params(e).get("Value") is not False:
                continue
            n = _nx(fc, e)
            if n is None or _what(fc, n) != "ShowItem:ShowItemSuccess_NoCamera_BottleItem":
                continue
            b = params(n).get("BottleItem")
            kind = next((k for k, v in BOTTLES.items() if v == b), None)
            if kind is None:
                raise BuildError(f"{rel}: a bottle choice shows BottleItem {b}")
            rec = step_info(fc, e)
            if not rec["preds"] or any(p[0] != "case" for p in rec["preds"]):
                raise BuildError(f"{rel}:{e['name']}: reached other than by a talk choice ({rec['preds']})")
            found[kind] = rec
        if sorted(found) != sorted(BOTTLES):
            raise BuildError(f"{rel}: bottle choices found {sorted(found)}")
        age = any("EventQueryPlayerIsChild" in a["queries"] for a in fc["actors"] if a["name"] == "Player_Event")
        per.append((rel, {"file": name, "flowchart": fc["name"], "choices": found, "player_has_age_query": age}))
    return _same(per, "beggar steps")


def hat_data(fs, romfs):
    name = "MiniGame_Fishing_Sub"
    per = []
    for rel, fc in load_all(fs, romfs, name):
        steps = _reach(fc, "Talk_TakeOffHat")
        talk = [e for e in steps if _what(fc, e) == "Npc_EventStarter.EventTalk"
                and params(e).get("MessageId") == "EventFlowMsg/MiniGame_Fishing:Talk_79"]
        if len(talk) != 1:
            raise BuildError(f"{rel}: {len(talk)} 'keep it a secret' talks after the hat's return")
        rec = step_info(fc, talk[0])
        # it follows the return only: the join after "thank goodness" / "that was easier" and the hat put back on
        if [p[0] for p in rec["preds"]] != ["next"] or _by_name(fc, rec["preds"][0][1])["type"] != "join":
            raise BuildError(f"{rel}: Talk_79 is reached other than by the return's join ({rec['preds']})")
        per.append((rel, {"file": name, "flowchart": fc["name"], "returned": rec}))
    return _same(per, "hat steps")


def pole_data(fs, romfs):
    name = "MiniGame_Fishing"
    per = []
    for rel, fc in load_all(fs, romfs, name):
        first = fc["events"][fc["entry_points"]["PaymentCheck"]["main"]]
        if _what(fc, first) != "Player_Event.EventQueryPlayerIsChild":
            raise BuildError(f"{rel}: PaymentCheck starts with {_what(fc, first)}")
        # every way to the rod hand-over starts at PaymentCheck
        hand = [e for e in fc["events"] if _what(fc, e) == "NpcCommon:NpcCommon_HandOver_NpcToPlayer_FishingOnly"]
        if len(hand) != 1:
            raise BuildError(f"{rel}: {len(hand)} rod hand-overs")
        seen, stack, entries = set(), [hand[0]["name"]], set()
        while stack:
            s = stack.pop()
            if s in seen:
                continue
            seen.add(s)
            for kind, where, _k in progressive.predecessors(fc, _by_name(fc, s)):
                if kind == "entry":
                    entries.add(where)
                else:
                    stack.append(where)
        if entries != {"PaymentCheck"}:
            raise BuildError(f"{rel}: the rod hand-over is reached from {sorted(entries)}")
        broke = [e for e in _reach(fc, "PaymentCheck") if _what(fc, e) == "Npc_EventStarter.EventTalk"
                 and params(e).get("MessageId") == "EventFlowMsg/MiniGame_Fishing:Talk_07"]
        if len(broke) != 1:
            raise BuildError(f"{rel}: {len(broke)} 'not enough rupees' talks in PaymentCheck")
        per.append((rel, {"file": name, "flowchart": fc["name"], "payment": step_info(fc, first),
                          "no_rupees": broke[0]["name"], "message": "EventFlowMsg/MiniGame_Fishing.msbt:Talk_07"}))
    return _same(per, "fishing payment steps")


POTION_SHOP = "Npc_Hylia_020_Shop_Child"
POTION_OFFER_FLAG = "HaveTalked_Special.Npc_Hylia_020_Shop_Child_Item_Bottle_TutorialEvent_Talk_Event28"


def _call_params(e):
    """A call step's parameters the way a new call node takes them (an actor as {"actor": [name, sub name]})."""
    out = {}
    for k, v in ((e.get("params") or {}).get("items") or {}).items():
        out[k] = {"actor": list(v["value"])} if v["type"] == "actor" else v["value"]
    return out


def potion_shop_data(fs, romfs):
    """The Market Potion Shop keeper's bug tutorial: the offer (the 'have we talked' check every not-started talk
    passes before the yes/no), the bottle gift, the bug reward that pours a Red Potion into the bottle, and the
    keeper's first talk step (the gate's line copies it)."""
    per = []
    for rel, fc in load_all(fs, romfs, POTION_SHOP):
        steps = _reach(fc, "Item_Bottle_TutorialEvent_Talk")
        offer = [e for e in steps if _what(fc, e) == "GameDataActor.EventQueryIsGameDataBool"
                 and params(e).get("GameDataName") == POTION_OFFER_FLAG]
        if len(offer) != 1:
            raise BuildError(f"{rel}: {len(offer)} offer checks in Item_Bottle_TutorialEvent_Talk")
        rec = step_info(fc, offer[0])
        started = _by_name(fc, rec["preds"][0][1]) if len(rec["preds"]) == 1 else None
        if started is None or rec["preds"][0][0] != "case" or \
                params(started).get("GameDataName") != "Market_Item_Bottle_TutorialEvent_Started":
            raise BuildError(f"{rel}: the offer check is reached other than by 'not started yet' ({rec['preds']})")
        gift = [e for e in fc["events"] if _what(fc, e) == "Dm_SY_GetInEvent:GetInEvent_NotTurn_FixedCamera_WarpLink"
                and params(e).get("ActorName") == "Item_Bottle"]
        pour = [e for e in fc["events"] if _what(fc, e) == "Dm_SY_GetInEvent:GetInEventInEquipedBottle"
                and params(e).get("ActorName") == "Item_Bottle_RedPotion"]
        if len(gift) != 1 or len(pour) != 1:
            raise BuildError(f"{rel}: {len(gift)} bottle gifts and {len(pour)} Red Potion pours")
        # every way to the gift passes the offer check
        seen, stack, entries = set(), [gift[0]["name"]], set()
        while stack:
            s = stack.pop()
            if s in seen or s == offer[0]["name"]:
                continue
            seen.add(s)
            for kind, where, _k in progressive.predecessors(fc, _by_name(fc, s)):
                if kind == "entry":
                    entries.add(where)
                else:
                    stack.append(where)
        if entries:
            raise BuildError(f"{rel}: the bottle gift is reached from {sorted(entries)} without the offer check")
        talk = [e for e in steps if _what(fc, e) == "Npc_EventStarter.EventTalk"
                and params(e).get("MessageId") == f"EventFlowMsg/{POTION_SHOP}:Talk_101"]
        if len(talk) != 1:
            raise BuildError(f"{rel}: {len(talk)} 'a bug escaped' talks")
        per.append((rel, {"file": POTION_SHOP, "flowchart": fc["name"], "offer": rec, "talk": talk[0]["name"],
                          "gift": gift[0]["name"], "gift_call": _what(fc, gift[0]),
                          "gift_params": _call_params(gift[0]), "pour": pour[0]["name"]}))
    return _same(per, "potion shop steps")


def poe_data(fs, romfs):
    name = "Dm_SY_InsertBottle"
    per = []
    for rel, fc in load_all(fs, romfs, name):
        calls = [e for e in fc["events"] if _what(fc, e) == ":Market_Item_Bottle_TutorialEvent_ClearFlow"]
        ends = {}
        for e in calls:
            nxt = _nx(fc, e)
            if nxt is None:
                ends["long"] = step_info(fc, e)
            elif _what(fc, nxt) == "Player_Event.EventQueryGetBottleContent":
                ends["short"] = step_info(fc, e)
        if sorted(ends) != ["long", "short"] or len(calls) != 2:
            raise BuildError(f"{rel}: bottle-catch endings found {sorted(ends)} ({len(calls)} calls)")
        pushes = [e for e in fc["events"] if _what(fc, e) == "PouchSystemActor.EventTriggerPushToEmptyBottle"]
        for e in pushes:
            arg = ((e.get("params") or {}).get("items") or {}).get("BigPoeFenceId") or {}
            if arg.get("type") != "argument" or arg.get("value") != "BigPoeFenceId":
                raise BuildError(f"{rel}:{e['name']}: BigPoeFenceId isn't the scene's argument")
        acts = {a["name"]: a for a in fc["actors"] if not a["sub_name"]}
        per.append((rel, {"file": name, "flowchart": fc["name"], "ends": ends, "pushes": [e["name"] for e in pushes],
                          "gamedata_actor": "GameDataActor" in acts}))
    return _same(per, "bottle-catch steps")


def sign_data(fs, romfs):
    spec = json.load(open(SPEC, encoding="utf-8"))["signs"]
    es = byml_load(fs.read("RSDB/EventSetting.Product.111.rstbl.byml.zs"))[0]
    rows = {r["__RowId"]: r for r in es}
    users = {}
    for r in es:
        key = (r.get("FlowchartFileName"), r.get("EntryPointName"))
        users.setdefault(key, []).append(r["__RowId"])
    out = {}
    for loc, s in spec["locations"].items():
        if "spot" in s:  # (a shared-row sign: shared_sign_data)
            continue
        recs = []
        for row in s["rows"]:
            r = rows.get(row)
            if r is None:
                raise BuildError(f"{loc}: no scene row {row}")
            key = (r.get("FlowchartFileName"), r.get("EntryPointName"))
            if users[key] != [row]:
                raise BuildError(f"{loc}: {row}'s entry {key} is shared with {users[key]}")
            flow = os.path.basename(r["FlowchartFileName"]).replace(".evfc", "")
            entry = r["EntryPointName"]
            per = []
            for rel, fc in load_all(fs, romfs, flow):
                if entry not in fc["entry_points"]:
                    raise BuildError(f"{rel}: no entry {entry}")
                first = fc["events"][fc["entry_points"][entry]["main"]]
                rec = step_info(fc, first)
                acts = sorted({a["name"] for a in fc["actors"] if not a["sub_name"]})
                per.append((rel, {"row": row, "file": flow, "flowchart": fc["name"], "entry": entry, "first": rec,
                                  "gamedata_actor": "GameDataActor" in acts}))
            recs.append(_same(per, f"{loc} entry"))
        # no other flow calls these entries, otherwise an item given there would be given away from the sign
        out[loc] = recs
    calls = {}
    d = os.path.join(romfs, "Event", "EventFlow")
    from evfl import Evfl
    wanted = {(r["file"], r["entry"]) for recs in out.values() for r in recs}
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".bfevfl.zs"):
            continue
        fc_name = fn.split(".")[0]
        ev = Evfl(fs.read("Event/EventFlow/" + fn))
        if not ev.flowcharts:  # timeline-only files (_Env, _Effect...) have no steps
            continue
        fc = ev.flowcharts[0]
        for e in fc["events"]:
            if e["type"] in ("subflow", "subflow_switch"):
                tgt = (e.get("flowchart") or fc_name, e["entry_point"])
                if tgt in wanted:
                    calls.setdefault(f"{tgt[0]}:{tgt[1]}", set()).add(f"{fc_name}:{e['name']}")
    for loc, recs in out.items():
        for r in recs:
            c = calls.get(f"{r['file']}:{r['entry']}")
            if c:
                raise BuildError(f"{loc}: {r['file']}:{r['entry']} is also called from {sorted(c)}")
    return out


GROUP = 10.0  # m: one sign check's placements this close in one level are one spot (Goron City's six signs)


def sign_places(fs, romfs, shared):
    """{location: [{"level", "pos"}]}: where each sign check is read. A placement is the sign's when its Gyaml or
    its EventNameFromInstanceParam is the check's scene row, else when the row names its Gyaml with more around it
    (the graves' Obj_Graveyard_Tombstone_A_02_D_T, the fishing sign's SignBoardChack_Obj_LakeHrl_SignBoard_A_01)
    and it's the only such object of its level file. A check's placements within GROUP m of each other in one
    level are one spot, at their middle. A shared-row sign's place is its spot, in each level it stands in."""
    import glob
    spec = {loc: s for loc, s in json.load(open(SPEC, encoding="utf-8"))["signs"]["locations"].items()
            if "spot" not in s}
    rows = {row: loc for loc, s in spec.items() for row in s["rows"]}
    exact, named = {}, {}
    for p in sorted(glob.glob(os.path.join(romfs, "Banc", "*", "*.bcett.byml.zs"))):
        rel = os.path.relpath(p, romfs).replace(os.sep, "/")
        level = os.path.basename(rel).split(".")[0].rsplit("_", 1)[0]  # (X_Child_Static -> X_Child)
        try:
            actors = byml_load(fs.read(rel))[0].get("Actors") or []
        except Exception:  # noqa: BLE001 - a level file the parser can't read holds no sign of ours
            continue
        for a in actors:
            g, pos = a.get("Gyaml") or "", a.get("Translate")
            if not pos:
                continue
            at = (level, str(a.get("Hash")), tuple(round(float(v), 2) for v in pos))
            for key in {g, (a.get("Dynamic") or {}).get("EventNameFromInstanceParam")}:
                if key in rows:
                    exact.setdefault(rows[key], set()).add(at)
            for row, loc in rows.items():
                if g.startswith("Obj_") and g != row and g in row:
                    named.setdefault(loc, {}).setdefault((rel, row), []).append(at)
    out = {}
    for loc in spec:
        found = exact.get(loc)
        if not found:
            per_file = (named.get(loc) or {}).values()
            if any(len(v) != 1 for v in per_file):
                raise BuildError(f"{loc}: its row names an object a level file has more than once")
            found = {v[0] for v in per_file}
        if not found:
            raise BuildError(f"{loc}: no placement for scene row {spec[loc]['rows']}")
        groups = []  # [(level, [pos])]
        for level, _, pos in sorted(found):
            g = next((g for g in groups if g[0] == level and
                      any(sum((x - y) ** 2 for x, y in zip(pos, q)) <= GROUP ** 2 for q in g[1])), None)
            if g is None:
                groups.append((level, [pos]))
            elif pos not in g[1]:
                g[1].append(pos)
        out[loc] = [{"level": level, "pos": [round(sum(c) / len(ps), 2) for c in zip(*ps)]} for level, ps in groups]
    for loc, ps in shared["places"].items():  # a spot: one place per level (its position in every layer file)
        by_level = {}
        for p in ps:
            by_level.setdefault(os.path.basename(p["file"]).split(".")[0].rsplit("_", 1)[0], p["pos"])
        out[loc] = [{"level": lv, "pos": pos} for lv, pos in sorted(by_level.items())]
    return out


SIGN_ROWS = ("SignboardCheck", "SignboardCheck_OnlyFront")  # the scene rows every plain sign shares
SIGN_FLOW = "SignboardWood"
SIGN_TEXT = "SignBoard_EventStarter.EventTalkWithInstanceNameLabel"  # the read: the sign's own text, by its Name
ANCHOR_FROM = ("Banc/DeathMountainTrail/DeathMountainTrail_Child_Static.bcett.byml.zs", "10491229337776050159")
SPOT_NEAR = 0.5  # m: a spot's placements stand on its position in every layer file


def _pack_base(ref):
    return ref.lstrip("?").split("/")[-1].replace(".gyml", ".bgyml")


def _sign_row(fs, gyaml, cache):
    """The scene row a sign actor reads with when its placement doesn't pick one: ActorParam ->
    GameParameterTableRef -> SignBoardParam -> EventName, each followed up its $parent chain. None when the actor
    has no SignBoardParam (it isn't a sign)."""
    if gyaml in cache:
        return cache[gyaml]
    from romtools import sarc_files
    cache[gyaml] = None
    try:
        files = {n.split("/")[-1]: bytes(d) for n, d in sarc_files(fs.read(f"Pack/Actor/{gyaml}.pack.zs")).items()}
    except Exception:  # noqa: BLE001 - no pack (or none the parser reads): not a sign
        return None

    def chain(name):
        while name in files:
            d = byml_load(files[name])[0]
            yield d
            par = d.get("$parent")
            name = _pack_base(par) if par else None
    gpt = next((c["GameParameterTableRef"] for d in chain(f"{gyaml}.engine__actor__ActorParam.bgyml")
                if (c := d.get("Components") or {}).get("GameParameterTableRef")), None)
    sbp = gpt and next((c["SignBoardParam"] for d in chain(_pack_base(gpt))
                        if (c := d.get("Components") or {}).get("SignBoardParam")), None)
    if sbp:
        ev = next((d["EventName"] for d in chain(_pack_base(sbp)) if d.get("EventName")), None)
        cache[gyaml] = ev.split("/")[-1].split(".")[0] if ev else ""
    return cache[gyaml]


def _anchor_hash(tag, taken):
    import hashlib
    h = int.from_bytes(hashlib.sha256(tag.encode()).digest()[:8], "little") & ((1 << 63) - 1) | (1 << 60)
    while h in taken:
        h += 1
    taken.add(h)
    return h


def _sign_steps(fc):
    """{row: (entry, text step)}: the one read step of each shared row, walking the row's entry through the
    flowchart's own sub-entries (the back side of a front-only sign is Navi's line, not a read)."""
    out = {}
    for row, entry in (("SignboardCheck", "Talk"), ("SignboardCheck_OnlyFront", "Talk_ReadableOnlyFront")):
        todo, seen, hits = [entry], set(), []
        while todo:
            ent = todo.pop()
            if ent in seen:
                continue
            seen.add(ent)
            for e in _reach(fc, ent):
                if e["type"] in ("subflow", "subflow_switch") and not e.get("flowchart"):
                    todo.append(e["entry_point"])
                elif _what(fc, e) == SIGN_TEXT:
                    hits.append((ent, e))
        if len(hits) != 1:
            raise BuildError(f"{SIGN_FLOW}:{entry} reads {len(hits)} times")
        out[row] = hits[0]
    return out


def shared_sign_data(fs, romfs):
    """The sign spots on the shared rows (data/rando/extras_npcs.json signs, entries with a "spot"). Every level
    file placement of a spot (its level, a Name of its labels, on its position) reads one of SIGN_ROWS and links
    nothing. Each gets a new DestinationAnchor in its file, named after the spot's flag, for the plugin to link from
    the sign: the read step of SignboardWood asks for each anchor among the starter's links. Every shared-row sign
    placement of the game is a spot's or in signs.left_out, so a sign the game adds can't be missed."""
    import glob
    spec = json.load(open(SPEC, encoding="utf-8"))["signs"]
    spots = {loc: s for loc, s in spec["locations"].items() if "spot" in s}
    flags = [s["own_flag"] for s in spots.values()]
    if len(set(flags)) != len(flags):
        raise BuildError("two sign spots share a flag")
    left_out = {k: v for k, v in (spec.get("left_out") or {}).items() if not k.startswith("_")}
    rows, places, taken, unclaimed, seen_left = {}, {loc: [] for loc in spots}, {}, [], set()
    for p in sorted(glob.glob(os.path.join(romfs, "Banc", "*", "*.bcett.byml.zs"))):
        rel = os.path.relpath(p, romfs).replace(os.sep, "/")
        level = rel.split("/")[1]
        try:
            actors = byml_load(fs.read(rel))[0].get("Actors") or []
        except Exception:  # noqa: BLE001 - a level file the parser can't read holds no sign of ours
            continue
        taken.setdefault(level, set()).update(int(a["Hash"]) for a in actors if "Hash" in a)
        for a in actors:
            g = a.get("Gyaml") or ""
            if _sign_row(fs, g, rows) is None:
                continue
            dyn = a.get("Dynamic") or {}
            row = dyn.get("EventNameFromInstanceParam", "SignboardCheck") if dyn.get("IsUseEventNameInstanceParam") \
                else rows[g]
            if row not in SIGN_ROWS:
                continue
            pos = [round(float(v), 2) for v in a["Translate"]]
            mine = [loc for loc, s in spots.items() if s["spot"]["level"] == level and a.get("Name") in s["labels"]
                    and sum((x - y) ** 2 for x, y in zip(pos, s["spot"]["pos"])) <= SPOT_NEAR ** 2]
            if not mine:
                key = f"{level}/{a.get('Name') or g}"
                if key in left_out:
                    seen_left.add(key)
                else:
                    unclaimed.append(f"{rel} {a.get('Name')} {g} {pos}")
                continue
            if len(mine) > 1:
                raise BuildError(f"{rel} {a.get('Name')}: on the spots of {mine}")
            if a.get("Links"):
                raise BuildError(f"{mine[0]}: {rel} {a['Hash']} already links {a['Links']}")
            places[mine[0]].append({"file": rel, "hash": str(a["Hash"]), "row": row, "pos": pos})
    if unclaimed:
        raise BuildError("shared-row signs that are no spot's and not in signs.left_out:\n  " + "\n  ".join(unclaimed))
    if set(left_out) - seen_left:
        raise BuildError(f"signs.left_out names no sign placement: {sorted(set(left_out) - seen_left)}")
    for loc, ps in places.items():
        if not ps:
            raise BuildError(f"{loc}: no placement on {spots[loc]['spot']}")
        for pl in ps:
            # (new in the whole level folder: a level loads its Static and Dynamic files together)
            pl["anchor"] = str(_anchor_hash(f"{pl['file']}/{loc}/sign anchor", taken[pl["file"].split("/")[1]]))
    src = {str(a["Hash"]): a for a in byml_load(fs.read(ANCHOR_FROM[0]))[0]["Actors"]}.get(ANCHOR_FROM[1])
    if not src or src.get("Gyaml") != "DestinationAnchor" or src.get("Links"):
        raise BuildError(f"{ANCHOR_FROM}: not a DestinationAnchor that links nothing")
    per = []
    for rel, fc in load_all(fs, romfs, SIGN_FLOW):
        acts = {a["name"] for a in fc["actors"] if not a["sub_name"]}
        if "GameSystemActor" not in acts:
            raise BuildError(f"{rel}: no GameSystemActor")
        hooks = {row: dict(step_info(fc, e), entry=ent) for row, (ent, e) in _sign_steps(fc).items()}
        per.append((rel, {"file": SIGN_FLOW, "flowchart": fc["name"], "hooks": hooks}))
    out = _same(per, "sign read steps")
    out["anchor_from"] = {"file": ANCHOR_FROM[0], "hash": ANCHOR_FROM[1]}
    out["places"] = places
    return out


def fish_data(fs, romfs):
    spec = json.load(open(SPEC, encoding="utf-8"))["fish"]
    per = []
    for rel, fc in load_all(fs, romfs, "MiniGame_Fishing"):
        catch = {}
        for age, entry in (("child", "Step01_CatchFish_Child"), ("adult", "Step01_CatchFish_Adult")):
            e = fc["events"][fc["entry_points"][entry]["main"]]
            if _what(fc, e) != ":CatchFish_Sub" or _nx(fc, e) is not None:
                raise BuildError(f"{rel}: {entry} is {_what(fc, e)} then {e.get('next')}, not a call of CatchFish_Sub "
                                 f"then the end")
            catch[age] = step_info(fc, e)
        callers = sorted(e["name"] for e in fc["events"] if _what(fc, e) == ":CatchFish_Sub")
        if callers != sorted(c["event"] for c in catch.values()):
            raise BuildError(f"{rel}: CatchFish_Sub is called by {callers}")
        per.append((rel, {"file": "MiniGame_Fishing", "flowchart": fc["name"], "catch": catch}))
    pond = _same(per, "fishing catch steps")
    per = []
    for rel, fc in load_all(fs, romfs, "Dm_SY_InsertBottle"):
        off = [e for e in fc["events"] if _what(fc, e) == "PouchContentGuestPerformer.EventTriggerAttentionOffClientAll"]
        if len(off) != 1 or _nx(fc, off[0]) is None:
            raise BuildError(f"{rel}: {len(off)} guest-performer attention steps")
        acts = {a["name"] for a in fc["actors"] if not a["sub_name"]}
        if "GameDataActor" not in acts:
            raise BuildError(f"{rel}: no GameDataActor")
        per.append((rel, {"file": "Dm_SY_InsertBottle", "flowchart": fc["name"], "guest": step_info(fc, off[0])}))
    bottle = _same(per, "bottle-catch guest step")
    zd = spec["zd"]
    acts = [a for a in byml_load(fs.read(zd["file"]))[0]["Actors"] if a.get("Gyaml") == "Animal_Fish_Blue"]
    if len(acts) != len(zd["locations"]) or any(a.get("Name") for a in acts):
        raise BuildError(f"{zd['file']}: {len(acts)} fish (named: {[a.get('Name') for a in acts if a.get('Name')]})")
    acts.sort(key=lambda a: (round(a["Translate"][0], 2), round(a["Translate"][2], 2)))
    fish = [{"location": n, "hash": str(a["Hash"]), "pos": [round(x, 1) for x in a["Translate"]]}
            for n, a in zip(zd["locations"], acts)]
    return {"pond": pond, "bottle": bottle, "zd": fish}


def flag_names(data):
    """Every save flag the plugin reads or sets as a check's 'given' record (extras_npcs.flags)."""
    spec = json.load(open(SPEC, encoding="utf-8"))
    out = {v for k, v in spec["flags_claimed"].items() if not k.startswith("_")}
    out |= {g["delete_flag"] for g in data["fire_gorons"].values()}
    out |= {f"HyruleField_Defeat_BigPoe_{v['fence']:02d}" for v in spec["big_poes"]["locations"].values()}
    out.add(spec["pole"]["flag"])
    for loc, s in spec["signs"]["locations"].items():
        if s.get("flag") != "claimed" and "own_flag" not in s:
            out.add("HavePlayedEvent." + s.get("flag_row", s["rows"][0]))
    return sorted(out)


def check_flags(fs, names):
    """Each flag must be a saved Bool (ResetTypeValue 8: only a new file resets it) defaulting to false."""
    from romtools import murmur3_32
    root = byml_load(fs.read("GameData/GameDataList.Product.110.byml.zs"), allow_big=True)[0]
    bools = {int(e["Hash"]): e for e in root["Data"]["Bool"]}
    for n in names:
        e = bools.get(murmur3_32(n))
        if e is None:
            raise BuildError(f"save flag {n} is not a Bool in GameDataList")
        if e.get("ResetTypeValue") != 8 or e.get("DefaultValue") is not False or e.get("SaveFileIndex") != 0:
            raise BuildError(f"save flag {n}: {e} (not a saved Bool defaulting to false)")
    return names


def check_new_flags(fs, names):
    """The plugin's own flags (added to the save by the patch) mustn't be a name the game already has."""
    from romtools import murmur3_32
    root = byml_load(fs.read("GameData/GameDataList.Product.110.byml.zs"), allow_big=True)[0]
    have = {int(e["Hash"]) for kind in root["Data"].values() if isinstance(kind, list) for e in kind if "Hash" in e}
    for n in names:
        if murmur3_32(n) in have:
            raise BuildError(f"save flag {n} is already one of the game's")


def main(romfs):
    fs = Romfs(romfs, os.path.join(HERE, "original"))
    data = {"_about": __doc__.strip().splitlines()[0] + " Built by tools/rando/parity/_extras_npcs_build.py.",
            "fire_gorons": goron_data(fs, romfs), "beggar": beggar_data(fs, romfs), "hat": hat_data(fs, romfs),
            "pole": pole_data(fs, romfs), "big_poes": poe_data(fs, romfs), "signs": sign_data(fs, romfs),
            "shared_signs": shared_sign_data(fs, romfs), "sign_places": None,
            "fish": fish_data(fs, romfs), "potion_shop": potion_shop_data(fs, romfs)}
    data["sign_places"] = sign_places(fs, romfs, data["shared_signs"])
    data["flags_checked"] = check_flags(fs, flag_names(data))
    check_new_flags(fs, [s["own_flag"] for s in json.load(open(SPEC, encoding="utf-8"))["signs"]["locations"].values()
                         if "own_flag" in s])
    json.dump(data, open(OUT, "w", encoding="utf-8"), indent=1, sort_keys=False)
    print(f"{len(data['fire_gorons'])} gorons, {len(data['beggar']['choices'])} beggar choices, hat, pole, big poes, "
          f"{len(data['signs'])} + {len(data['shared_signs']['places'])} signs, pond and {len(data['fish']['zd'])} ZD fish, potion shop -> {os.path.relpath(OUT, HERE)}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        main(sys.argv[1])
    except BuildError as e:
        sys.exit(f"build error: {e}")

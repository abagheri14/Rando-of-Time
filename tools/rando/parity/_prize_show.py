"""The counter displays for NPCs Reveal Shuffled Rewards (remake_npcs_reveal_rewards, parity/_prize_text.py). The milk
bottle on Talon's counter at Lon Lon Ranch and the empty bottle on the Market Potion Shop's counter show what the seed
put there, the way OOTRR does it.

The model is the one the prize shows on the ground (drops.item_display: a chest's show actor, a hold-up item, or one
of our displays' 'model_from'). Its ModelInfo goes into the counter actor's pack, the ActorParam points at it, and the
ActorInfo / GameActorInfo rows take the model's names, box, colour variation (ModelVariationFmab*, which a rupee
needs) and animation projects, plus the bigger heaps of the two. The placement stands the model up, puts its lowest
point on the counter and its box centre where the bottle stood, scaled up like the ground looks (drops.look_scales).
The bottles lie along their model's Z, which is why the game tilts them 90 degrees: the counter top is the placement's
height plus the bottle model's lowest Z.

- Talon: Item_OrnamentalBottle_Milk is a decoration that's only placed there (HyruleField_Child_Static, LonLon_Milk),
  so it takes the prize's model itself. Talon's camera step that looks at it (Minigame_FindOutCucco Event340) names
  it, and it keeps its name. Once you've won (IsClear_Minigame_FindOutCucco) it's gone, since the prize is yours.
- Potion Shop: that bottle is Weapon_Bottle, Link's own bottle, so it can't change. The counter gets NEW_ACTOR
  instead, a copy of Weapon_Bottle's pack and rows with the prize's model. The keeper's flowchart actor that takes
  the bottle off the counter (Npc_Hylia_020_Shop_Child Event133, EventGoOffstageForUser) is renamed to it. This one
  is only a check with remake_shuffle_potion_shop.
A counter keeps its bottle when the spot holds its own vanilla item, another player's item (Archipelago), or a prize
whose model is one we build (songs, Ocarina notes, the Master Sword: parity/_show_models.py; the Triforce piece). The
plan notes which and why. A prize with no ground look of its own (a heart piece) shows its own actor's model. A progressive
item shows its first tier, the one you'd get with none of it. An Ice Trap shows what it's dressed up as. With only
Honest NPC Rewards the bottles stay, like OOTRR.
The placements move with their SRTHash left as is, like remake_gs_positions. None of this has been tried in the game
yet.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))

NOTE = "remake_npcs_reveal_rewards counters"
NEW_ACTOR = "Rando_PotionPrize"  # under the 25 characters a new actor type may have (progressive.DISPLAY_NAME_MAX)
ROW_MODEL = ("ModelProjectName", "FmdbName", "ModelAabbMin", "ModelAabbMax", "ModelVariationFmabName",
             "ModelVariationFmabFrame")
GAME_MODEL = ("ModelVariationAnims",)
SPOTS = (
    {"loc": "LLR Talons Chickens", "file": "Banc/HyruleField/HyruleField_Child_Static.bcett.byml.zs",
     "hash": 11457557478267217151, "actor": "Item_OrnamentalBottle_Milk", "tilt": -math.pi / 2, "yaw": None,
     "until": "IsClear_Minigame_FindOutCucco", "new": None, "flow": None},
    {"loc": "Market Potion Shop Free Bottle", "file": "Banc/Market/Market_Child_Dynamic.bcett.byml.zs",
     "hash": 6177505292770218128, "actor": "Weapon_Bottle", "tilt": math.pi / 2, "yaw": -math.pi / 2,
     "until": None, "new": NEW_ACTOR, "flow": ("Npc_Hylia_020_Shop_Child", "Event133")},
)


def _fs(romfs, patch=None):
    from romtools import Romfs
    return Romfs(romfs, os.path.join(HERE, "original"), [patch] if patch else [])


def _pack(fs, rel):
    import romtools
    return romtools.sarc_files(fs.read(rel))


def _rows(fs, table):
    import romtools
    return {r.get("__RowId"): r for r in romtools.byml_load(fs.read(table))[0]}


def _placement(fs, spot):
    import romtools
    root = romtools.byml_load(fs.read(spot["file"]))[0]
    hit = [a for a in root.get("Actors") or [] if a.get("Hash") == spot["hash"]]
    if len(hit) != 1:
        raise RuntimeError(f"{NOTE}: {spot['file']} has {len(hit)} actors of hash {spot['hash']}")
    return hit[0]


def _param(actor):
    return f"Actor/{actor}.engine__actor__ActorParam.bgyml"


def _prize(world, spot):
    """(OoTR item name, None) the counter shows for `spot`, or (None, why it keeps its bottle)."""
    from parity import _prize_text as pt
    loc = pt._location(world, spot["loc"])
    if loc is None or not pt._shuffled(loc):
        return None, "not shuffled"
    if pt._home(loc):
        return None, "its own item"
    ap = sys.modules.get("parity.archipelago")
    if ap is not None and ap.foreign_name(loc.name):
        return None, "another player's item"
    return pt._shown_item(loc), None


def _display(item, romfs):
    """The display actor the ground look of `item` shows (its first tier). An item with no ground look of its own
    (a heart piece, whose carrier is itself) gives its own actor, since we only take the model."""
    import drops
    d = drops.item_display(item, romfs)
    if not d:
        return drops._item_map().get(item)
    return d.get("actor") or (d.get("tiers") or [[None, None]])[0][1]


def _model(fs, display, rows, romfs):
    """({"src": actor whose model it is, "pack", "modelinfo"}, None), or (None, why not)."""
    import progressive as prog
    src = display
    spec = prog.HOLD_DISPLAYS.get(display)
    if spec:
        if prog.show_model(display, romfs):
            return None, f"{display}'s model is one of ours"
        src = spec.get("model_from")
        if not src:
            return None, f"{display} has no model yet"
    key = (prog.HOLD_OWN.get(src) or {}).get("model_key")  # the songs: their model is ours (own_model_ops)
    if key and prog.show_model(key, romfs):
        return None, f"{src}'s model is one of ours"
    rel = f"Pack/Actor/{src}.pack.zs"
    try:
        files = _pack(fs, rel)
    except (OSError, KeyError):
        return None, f"no game pack for {src}"
    mi = (prog._chain_comps(files, src).get("ModelInfoRef") or "").lstrip("?")
    if mi not in files or src not in rows:
        return None, f"{src} has no model"
    return {"src": src, "pack": rel, "modelinfo": mi}, None


def _row_ops(table, row_id, target, src, keys, extra=None, add_from=None):
    """One byml op giving row `row_id` (an existing row, or a copy of `add_from`) src's `keys`: set where src has them,
    taken out where only the target has them."""
    sets = {k: src[k] for k in keys if k in src}
    sets.update(extra or {})
    gone = [k for k in keys if k in target and k not in src]
    op = {"file": table, "note": NOTE}
    if add_from:
        op["add_row"] = {"copy_of": add_from, "set": dict(sets, __RowId=row_id)}
    else:
        op["set"] = {f"[__RowId={row_id}].{k}": v for k, v in sets.items()}
    if gone:
        op["delete_keys"] = [f"[__RowId={row_id}].{k}" for k in gone]
    return op


def _transform(place, target_row, model_row, yaw, scale):
    """Rotate, Translate (and Scale) that stand the model on the counter where the bottle stood."""
    ox, oy, oz = place["Translate"]
    top = oy + target_row["ModelAabbMin"]["Z"]  # the tilted bottle's lowest point is its model's lowest Z
    mn, mx = model_row["ModelAabbMin"], model_row["ModelAabbMax"]
    cx, cz = (mn["X"] + mx["X"]) / 2 * scale, (mn["Z"] + mx["Z"]) / 2 * scale
    c, s = math.cos(yaw), math.sin(yaw)  # the box centre, turned by the yaw, goes where the bottle stood
    out = {"Rotate": [0.0, round(yaw, 6), 0.0],
           "Translate": [round(ox - (cx * c + cz * s), 4), round(top - mn["Y"] * scale, 4),
                         round(oz - (-cx * s + cz * c), 4)]}
    if scale != 1.0:
        out["Scale"] = [scale, scale, scale]
    return out


def plan(world, romfs):
    """(plan sections, notes) for the two counters, or ({}, notes) when neither changes."""
    import drops
    import progressive as prog
    fs = _fs(romfs)
    rows, grows = _rows(fs, prog.ACTOR_INFO), _rows(fs, prog.GAME_ACTOR_INFO)
    out = {"new_files": [], "packs": [], "byml": [], "placements": [], "events": []}
    shown, notes = {}, []
    for spot in SPOTS:
        item, why = _prize(world, spot)
        display = _display(item, romfs) if item else None
        if item and not display:
            why = f"{item} has no display model"
        m, why_m = _model(fs, display, rows, romfs) if display else (None, None)
        if display and not m:
            why = why_m
        if not m:
            notes.append(f"{spot['loc']}: keeps its bottle ({why})")
            continue
        place, actor = _placement(fs, spot), spot["actor"]
        rot = place.get("Rotate") or []
        if place.get("Gyaml") != actor or not rot or abs(rot[0] - spot["tilt"]) > 1e-3:
            raise RuntimeError(f"{NOTE}: {spot['file']} {spot['hash']} isn't the tilted {actor} any more")
        target, src = rows[actor], rows[m["src"]]
        files = _pack(fs, f"Pack/Actor/{actor}.pack.zs")
        own = spot["new"] or actor
        rel = f"Pack/Actor/{own}.pack.zs"
        if spot["new"]:
            if own in rows or own in grows:
                raise RuntimeError(f"{NOTE}: the game already has an actor named {own}")
            out["new_files"].append({"to": rel, "from": f"Pack/Actor/{actor}.pack.zs",
                                     "note": f"{own}: {actor} showing {item} ({NOTE})"})
            out["packs"].append({"pack": rel, "file": _param(own), "new_from": _param(actor),
                                 "set": {"Components.ModelInfoRef": "?" + m["modelinfo"]}})
        else:
            out["packs"].append({"pack": rel, "file": _param(actor),
                                 "set": {"Components.ModelInfoRef": "?" + m["modelinfo"]}, "note": NOTE})
        if m["modelinfo"] not in files:
            out["packs"].append({"pack": rel, "file": m["modelinfo"], "from_pack": m["pack"]})
        anims = list(target.get("AnimationResources") or [])
        anims += [r for r in src.get("AnimationResources") or [] if r not in anims]
        extra = {k: max(int(target.get(k) or 0), int(src.get(k) or 0)) for k in prog.HEAPS}
        if anims:
            extra["AnimationResources"] = [dict(r) for r in anims]
        out["byml"].append(_row_ops(prog.ACTOR_INFO, own, target, src, ROW_MODEL, extra,
                                    add_from=actor if spot["new"] else None))
        gsrc, gtarget = grows.get(m["src"]) or {}, grows.get(actor) or {}
        if spot["new"] or any(k in gsrc or k in gtarget for k in GAME_MODEL):
            out["byml"].append(_row_ops(prog.GAME_ACTOR_INFO, own, gtarget, gsrc, GAME_MODEL,
                                        add_from=actor if spot["new"] else None))
        scale = drops.look_scales([display], romfs).get(display, 1.0)
        sets = _transform(place, target, src, rot[1] if spot["yaw"] is None else spot["yaw"], scale)
        if spot["new"]:
            sets["Gyaml"] = own
        if spot["until"]:
            sets["Presence"] = {"FlagName": spot["until"], "IsCheckLazy": False, "IsNegation": True}
        out["placements"].append({"file": spot["file"], "hash": str(spot["hash"]), "set": sets, "note": NOTE})
        if spot["flow"]:
            out["events"].append({"file": spot["flow"][0], "flowchart": spot["flow"][0], "rename_actor": actor,
                                  "to": own, "note": NOTE})
        shown[spot["loc"]] = {"item": item, "display": display, "model": m["src"], "modelinfo": m["modelinfo"],
                              "actor": own, "set": sets}
        notes.append(f"{spot['loc']}: the counter shows {item} ({m['src']}'s model)")
    out = {k: v for k, v in out.items() if v}
    if shown:
        out["_prize_show"] = shown
    return out, notes


def verify(patch, plan_, romfs):
    """[problem] reading the counters back from a built patch."""
    import romtools
    import progressive as prog
    from evfl import Evfl
    from parity._story_build import newest
    shown = plan_.get("_prize_show") or {}
    if not shown:
        return []
    bad = []
    fs = _fs(romfs, patch)
    rows, grows = _rows(fs, prog.ACTOR_INFO), _rows(fs, prog.GAME_ACTOR_INFO)
    by_loc = {s["loc"]: s for s in SPOTS}
    for loc, r in sorted(shown.items()):
        spot, own = by_loc[loc], r["actor"]
        try:
            files = _pack(fs, f"Pack/Actor/{own}.pack.zs")
        except (OSError, KeyError):
            bad.append(f"{NOTE}: no pack for {own}")
            continue
        p = romtools.byml_load(files[_param(own)])[0] if _param(own) in files else {}
        if (p.get("Components") or {}).get("ModelInfoRef") != "?" + r["modelinfo"] or r["modelinfo"] not in files:
            bad.append(f"{NOTE}: {own} doesn't show {r['model']}'s model")
        if (rows.get(own) or {}).get("ModelProjectName") != rows[r["model"]].get("ModelProjectName") \
                or own not in grows:
            bad.append(f"{NOTE}: {own}'s rows don't name {r['model']}'s model")
        place = _placement(fs, spot)
        for k, v in r["set"].items():
            got = place.get(k)
            if isinstance(v, list):
                ok = isinstance(got, list) and len(got) == len(v) and all(abs(a - b) < 1e-3 for a, b in zip(got, v))
            else:
                ok = got == v
            if not ok:
                bad.append(f"{NOTE}: {loc}'s placement {k} is {got!r}, not {v!r}")
        if spot["flow"]:
            rel, _ = newest(romfs, spot["flow"][0])
            fc = next(f for f in Evfl(fs.read(rel)).flowcharts if f["name"] == spot["flow"][0])
            names = {a["name"] for a in fc["actors"]}
            ev = next((e for e in fc["events"] if e["name"] == spot["flow"][1]), None)
            if own not in names or spot["actor"] in names or ev is None or fc["actors"][ev["actor"]]["name"] != own:
                bad.append(f"{NOTE}: {spot['flow'][0]} {spot['flow'][1]} doesn't take {own} off the counter")
    return bad


UNTESTED_TEXT = ("remake_npcs_reveal_rewards counters (Talon's milk bottle and the Potion Shop's bottle show the "
                 "prize's model; a new actor type at the Potion Shop)")

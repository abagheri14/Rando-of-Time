"""Just-for-fun options from OOTRR's difficulty mod (extras_qol settings, off by default).

remake_cucco_revenge: one hit on a Cucco brings the flock down on Link, instead of four. The hit count lives in the
  Cucco's own AI: SelectorBSAKokkoInterruptAction's StartSpecialAttackCount (4) in its three interrupt graphs
  (Kokko, Animal_SuperCucco, Animal_Cucco_FallLiftedCuccoWhenInArea). Those graphs are shared by every Cucco pack,
  Anju's and Talon's included, and a file has to be the same in every pack that holds it, so all Cuccos get it.
  Picking one up, carrying it and throwing it isn't a hit, so both Cucco games still work: just don't swing at
  them.
remake_harder_talon_cuccos: Talon's Cucco game at Lon Lon Ranch. 20 seconds instead of 30 (Minigame_FindOutCucco's
  timer step, 60 frames a second), five more ordinary Cuccos in the house (copies of the two that link to nothing,
  between the others, so they're plain decoys), and a thrown Cucco walks off again at once (its own wander file:
  MoveIntervalMin/Max 100/600 and NoMoveTime 60 frames become 5/40/5). Talon says "20 seconds" where he said 30, in
  every language. Anju's game isn't touched.
remake_zora_ambush, remake_fireball_storms, remake_special_encounters, remake_more_enemies, remake_mega_like_likes,
  remake_fake_pots, remake_spawn_combo: each has its own section below, with how it's built."""
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))

CUCCO_GRAPHS = ("AI/Kokko.interruptseq.root.ainb", "AI/Animal_SuperCucco.interruptseq.root.ainb",
                "AI/Animal_Cucco_FallLiftedCuccoWhenInArea.interruptseq.root.ainb")
CUCCO_NODE, CUCCO_INPUT, CUCCO_VANILLA, CUCCO_ANGRY = "SelectorBSAKokkoInterruptAction", "StartSpecialAttackCount", 4, 1

TALON_FLOW, TALON_TIMER, TIMER_VANILLA, TIMER_NEW = "Minigame_FindOutCucco", "Event27", 1800, 1200
WANDER_PACK = "Pack/Actor/Animal_Cucco_FindOutCucco.pack.zs"
WANDER = "Game/BSA/ActionSeqContainer/Animal_Cucco_FindOutCucco_Wander.game__bsa__ActionSeqContainer.bgyml"
WANDER_SET = {"MoveIntervalMin": (100.0, 5.0), "MoveIntervalMax": (600.0, 40.0), "NoMoveTime": (60.0, 5.0)}
HOUSE = "Banc/HyruleField/HyruleField_Child_Static.bcett.byml.zs"
HOUSE_CUCCO = "Animal_Cucco_FindOutCucco"
MORE_CUCCOS = 5
TALON_TEXT = "EventFlowMsg/Npc_Hylia_Talon_Child.msbt"
TALON_LINES = ("Talk_02", "Talk_07")  # "30 seconds" before the game and on a retry
TAG = re.compile(r"(\{tag:[^}]*\})")


def _fs(romfs):
    from romtools import Romfs
    return Romfs(romfs, os.path.join(HERE, "original"))


def cucco_revenge(romfs):
    """(ainb ops, read-back) for remake_cucco_revenge."""
    import ainb
    import packpaths
    from romtools import sarc_files
    fs = _fs(romfs)
    idx = packpaths.index(romfs)
    ops, rb = [], []
    for graph in CUCCO_GRAPHS:
        packs = sorted(idx.get(graph) or ())
        if not packs:
            raise RuntimeError(f"remake_cucco_revenge: no pack holds {graph}")
        a = ainb.Ainb(sarc_files(fs.read(packs[0]))[graph])
        if CUCCO_NODE not in ainb.describe(a) or f"in int {CUCCO_INPUT} = {CUCCO_VANILLA}" not in ainb.describe(a):
            raise RuntimeError(f"remake_cucco_revenge: {graph} has no {CUCCO_NODE} counting {CUCCO_VANILLA} hits")
        ops.append({"pack": "*", "file": graph, "note": "remake_cucco_revenge",
                    "edits": [{"set_input": {"node": CUCCO_NODE, "name": CUCCO_INPUT, "value": CUCCO_ANGRY}}]})
        rb.append([graph, packs])
    return ops, rb


def _thirty_to_twenty(markup):
    """The message with its one whole number 30 (outside tags) made 20, or None when it hasn't exactly one."""
    parts = TAG.split(markup)
    hits = [i for i, p in enumerate(parts) if not TAG.fullmatch(p) and re.search(r"(?<!\d)30(?!\d)", p)]
    if len(hits) != 1 or len(re.findall(r"(?<!\d)30(?!\d)", parts[hits[0]])) != 1:
        return None
    parts[hits[0]] = re.sub(r"(?<!\d)30(?!\d)", "20", parts[hits[0]])
    return "".join(parts)


def harder_talon(romfs):
    """(events, packs, placements, text, read-back) for remake_harder_talon_cuccos."""
    import msbt
    import packpaths
    from evfl import Evfl
    from romtools import byml_load, sarc_files
    fs = _fs(romfs)
    fc = Evfl(fs.read(f"Event/EventFlow/{TALON_FLOW}.bfevfl.zs")).flowcharts[0]
    timer = next((e for e in fc["events"] if e["name"] == TALON_TIMER), None)
    limit = (((timer or {}).get("params") or {}).get("items") or {}).get("TimerLimit") or {}
    if limit.get("value") != TIMER_VANILLA:
        raise RuntimeError(f"remake_harder_talon_cuccos: {TALON_FLOW} {TALON_TIMER} isn't the {TIMER_VANILLA}-frame timer")
    events = [{"file": TALON_FLOW, "flowchart": fc["name"], "event": TALON_TIMER, "param": "TimerLimit",
               "value": TIMER_NEW, "note": "remake_harder_talon_cuccos"}]
    if tuple(sorted(packpaths.index(romfs).get(WANDER) or ())) != (WANDER_PACK,):
        raise RuntimeError(f"remake_harder_talon_cuccos: {WANDER} isn't only in {WANDER_PACK}")
    seq = byml_load(sarc_files(fs.read(WANDER_PACK))[WANDER])[0]["ActionSeqs"]
    if [seq[0].get(k) for k in WANDER_SET] != [v[0] for v in WANDER_SET.values()]:
        raise RuntimeError(f"remake_harder_talon_cuccos: {WANDER} doesn't wait {[v[0] for v in WANDER_SET.values()]}")
    packs = [{"pack": WANDER_PACK, "file": WANDER, "note": "remake_harder_talon_cuccos",
              "set": {f"ActionSeqs.0.{k}": v[1] for k, v in WANDER_SET.items()}}]
    actors = byml_load(fs.read(HOUSE))[0]["Actors"]
    cuccos = [a for a in actors if a.get("Gyaml") == HOUSE_CUCCO]
    plain = [a for a in cuccos if not a.get("Links")]
    taken = {int(a["Hash"]) for a in actors}
    if len(cuccos) != 10 or not plain:
        raise RuntimeError(f"remake_harder_talon_cuccos: {HOUSE} doesn't have the 10 house Cuccos")
    placements, rb_new = [], []
    pts = [a["Translate"] for a in cuccos]
    for k in range(MORE_CUCCOS):  # each between two of the game's own Cuccos, so it's on the house floor
        p, q = pts[k], pts[(k + 3) % len(pts)]
        pos = [round((p[0] + q[0]) / 2, 3), round(max(p[1], q[1]), 3), round((p[2] + q[2]) / 2, 3)]
        src = int(plain[k % len(plain)]["Hash"])
        new = src ^ (0x5A5A0000 + k)
        while new in taken:
            new += 1
        taken.add(new)
        placements.append({"file": HOUSE, "hash": str(src), "twin": str(new), "set": {"Translate": pos},
                           "note": "remake_harder_talon_cuccos"})
        rb_new.append([str(new), pos])
    text = []
    for lang in msbt.archives(romfs):
        m = msbt.Msbt(msbt.read_archive(fs, lang)[TALON_TEXT])
        for label in TALON_LINES:
            new = _thirty_to_twenty(m.markup(label))
            if new is None:
                raise RuntimeError(f"remake_harder_talon_cuccos: {lang} {TALON_TEXT}:{label} doesn't say 30 once")
            text.append({"lang": lang, "file": TALON_TEXT, "label": label, "markup": new,
                         "note": "remake_harder_talon_cuccos"})
    rb = {"cuccos": rb_new, "languages": sorted(msbt.archives(romfs))}
    return events, packs, placements, text, rb


def verify(patch, rb, romfs):
    """[problem] reading the chaos options back from a built patch."""
    import ainb
    from evfl import Evfl
    from romtools import Romfs, byml_load, sarc_files
    fs = Romfs(romfs, os.path.join(HERE, "original"), [patch])
    bad = []
    for graph, packs in rb.get("cucco_revenge") or []:
        for pk in packs:
            text = ainb.describe(ainb.Ainb(sarc_files(fs.read(pk))[graph]))
            if f"in int {CUCCO_INPUT} = {CUCCO_ANGRY}" not in text:
                bad.append(f"cucco revenge: {pk} {graph} still waits for {CUCCO_VANILLA} hits")
    talon = rb.get("harder_talon")
    if talon:
        fc = Evfl(fs.read(f"Event/EventFlow/{TALON_FLOW}.bfevfl.zs")).flowcharts[0]
        e = next(x for x in fc["events"] if x["name"] == TALON_TIMER)
        if e["params"]["items"]["TimerLimit"]["value"] != TIMER_NEW:
            bad.append(f"harder Talon cuccos: the timer isn't {TIMER_NEW} frames")
        seq = byml_load(sarc_files(fs.read(WANDER_PACK))[WANDER])[0]["ActionSeqs"][0]
        if [seq.get(k) for k in WANDER_SET] != [v[1] for v in WANDER_SET.values()]:
            bad.append("harder Talon cuccos: the thrown Cuccos still sit still")
        actors = {str(a["Hash"]): a for a in byml_load(fs.read(HOUSE))[0]["Actors"]}
        for h, pos in talon["cuccos"]:
            a = actors.get(h)
            if a is None or a.get("Gyaml") != HOUSE_CUCCO or a.get("Links"):
                bad.append(f"harder Talon cuccos: the extra Cucco {h} isn't a plain {HOUSE_CUCCO}")
    for static, made in rb.get("zora_ambush") or []:
        y = byml_load(fs.read(static))[0]
        actors = {str(a["Hash"]): a for a in y.get("Actors", [])}
        groups = {str(g["Hash"]): g for g in y.get("AiGroups") or []}
        for row in made:
            if row[0] == "wall":
                if actors.get(row[1], {}).get("Gyaml") != "Enemy_Skullwalltula":
                    bad.append(f"Zora ambush: {static} has no wall Skulltula {row[1]}")
                continue
            _, skull, area, grp = row
            g = groups.get(grp)
            refs = {r.get("Id"): str(r.get("Reference")) for r in (g or {}).get("References") or []}
            if actors.get(skull, {}).get("Gyaml") != "Enemy_Skulltula" or actors.get(area, {}).get("Gyaml") != "Area" \
                    or g is None or g.get("Logic") != FT_MODULE or refs != {FT_IDS[0]: skull, FT_IDS[1]: area}:
                bad.append(f"Zora ambush: {static}: the ambush {skull} isn't a Skulltula made by its box")
    if rb.get("fireball_storms"):
        import os as _os
        if not _os.path.exists(_os.path.join(patch, STORM_MODULE)):
            bad.append(f"fireball storms: {STORM_MODULE} isn't in the patch")
        else:
            mod = open(_os.path.join(patch, STORM_MODULE), "rb").read()
            if STORM_FLAG[0].encode() in mod or STORM_EXP[0].encode() in mod or STORM_FLAG[1].encode() not in mod:
                bad.append("fireball storms: the module still stops for good on Death Mountain's flags")
    for static, name, m, a, g, anchors in rb.get("fireball_storms") or []:
        y = byml_load(fs.read(static))[0]
        actors = {str(x["Hash"]): x for x in y.get("Actors", [])}
        grp = next((x for x in y.get("AiGroups") or [] if str(x["Hash"]) == g), None)
        links = {str(ln.get("Dst")) for ln in actors.get(m, {}).get("Links") or []}
        if actors.get(m, {}).get("Gyaml") != "Obj_FallingRockManager_A_04" or links != set(anchors) or \
                grp is None or grp.get("Logic") != STORM_LOGIC or \
                any(actors.get(x, {}).get("Name") != str(k) for k, x in enumerate(anchors)):
            bad.append(f"fireball storms: {static} {name} isn't a manager aiming at its anchors, run by our module")
    for row in rb.get("special_encounters") or []:
        static, name, kind = row[:3]
        y = byml_load(fs.read(static))[0]
        actors = {str(x["Hash"]): x for x in y.get("Actors", [])}
        if kind == "knight":
            if actors.get(row[3], {}).get("Gyaml") != "Enemy_IronKnuckle_Silver":
                bad.append(f"special encounters: {static} has no Iron Knuckle {row[3]}")
            continue
        body, hands, middle = row[3], row[4], row[5]
        links = {str(ln.get("Dst")) for ln in actors.get(body, {}).get("Links") or []}
        together = [set(map(str, g)) for g in y.get("FarDeleteGroups") or []]
        if actors.get(body, {}).get("Gyaml") != "Enemy_DeadHand" or links != set(hands) | {middle} or \
                any(actors.get(x, {}).get("Gyaml") != "Enemy_DeadHand_Hand" for x in hands) or \
                set(hands) | {body, middle} not in together:
            bad.append(f"special encounters: {static} {name}: the Dead Hand isn't linked to its hands in one group")
    for rel, h, kind in rb.get("fake_pots") or []:
        a = next((x for x in byml_load(fs.read(rel))[0].get("Actors", []) if str(x["Hash"]) == h), None)
        if (a or {}).get("Gyaml") != kind:
            bad.append(f"fake pots: {rel} {h} isn't a {kind}")
    if rb.get("spawn_combo"):
        bad += verify_spawn(fs, rb["spawn_combo"])
    if rb.get("mega_like_likes"):
        bad += verify_mega(fs, rb["mega_like_likes"])
    by_file = {}
    for rel, src, new, kind in rb.get("more_enemies") or []:
        by_file.setdefault(rel, []).append((src, new, kind))
    for rel, rows in sorted(by_file.items()):
        actors = {str(x["Hash"]): x for x in byml_load(fs.read(rel))[0].get("Actors", [])}
        missing = [new for src, new, kind in rows if actors.get(new, {}).get("Gyaml") != kind]
        if missing:
            bad.append(f"more enemies: {rel}: {len(missing)} copies aren't there")
    return bad


# Zora's Domain ambush (remake_zora_ambush) ---------------------------------------------------------------------------
# The hidden hole in Zora's Domain is the same cave piece (Land_HidingHole_Base_D_01) as Hyrule Castle's, turned
# another way: a middle chamber with three side caves. In the castle the side caves are shut by bombable walls (the
# three WallCracks) and two of them hold a wall Skulltula; in Zora's Domain they're open and empty. Moved from the
# castle's frame into this one: the two wall Skulltulas, a hanging Skulltula 3.8 m over each doorway, and a trigger
# box just inside each side cave. Each box and its Skulltula get a logic group running the Forest Temple's first-room
# module (ForestTemple_Level_Room_01_Prefab_c0f3: the Skulltula is made once the player touches the box), so walking
# into a side cave drops one in its doorway behind you. In all three Zora's Domain maps.
AMBUSH_MAPS = ("ZoraDomain_Child", "ZoraDomain_Adult", "ZoraDomain_Adult_Alternative")
CAVE = "Land_HidingHole_Base_D_01"
CASTLE_CAVE = ("Banc/HyruleCastle/HyruleCastle_Dynamic.bcett.byml.zs", "9480464483961610201")
CASTLE_WALL_SKULLS = (("Banc/HyruleCastle/HyruleCastle_Static.bcett.byml.zs", "713960731573095603"),
                      ("Banc/HyruleCastle/HyruleCastle_Dynamic.bcett.byml.zs", "12986670475511585134"))
CASTLE_DOORS = "Banc/HyruleCastle/HyruleCastle_Static.bcett.byml.zs"  # its WallCracks
FT_ROOM = "Banc/ForestTemple/ForestTemple_Static.bcett.byml.zs"
FT_SKULL, FT_AREA = "13046508257388254562", "16817117241609711534"
FT_MODULE = "Logic/Module/ForestTemple_Level_Room_01_Prefab/ForestTemple_Level_Room_01_Prefab_c0f3.logic.module.ain"
FT_IDS = ("Enemy_Skulltula_27d5", "Area_b05f")
HANG_HEIGHT, AREA_IN, AREA_SCALE = 3.8, 2.0, [2.5, 3.0, 2.5]


def _rot(e):
    """3x3 matrix of a placement's Rotate (radians, applied X, then Y, then Z)."""
    import math
    (cx, sx), (cy, sy), (cz, sz) = ((math.cos(a), math.sin(a)) for a in e)
    rx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    ry = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    rz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]
    return _mul(rz, _mul(ry, rx))


def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _euler(m):
    import math
    y = -math.asin(max(-1.0, min(1.0, m[2][0])))
    return [math.atan2(m[2][1], m[2][2]), y, math.atan2(m[1][0], m[0][0])]


def _yaw(rotate):
    """The yaw of a Rotate that only turns about Y ((x, y, z) with x, z both 0 or both pi)."""
    import math
    x, y, z = rotate or (0.0, 0.0, 0.0)
    if abs(x) < 1e-3 and abs(z) < 1e-3:
        return y
    if abs(abs(x) - math.pi) < 1e-3 and abs(abs(z) - math.pi) < 1e-3:
        return math.pi - y
    raise RuntimeError(f"a Rotate that isn't a plain turn: {rotate}")


def _new_hash(tag, taken):
    import hashlib
    h = int.from_bytes(hashlib.sha1(tag.encode()).digest()[:8], "little") | (1 << 60)
    while h in taken:
        h += 1
    taken.add(h)
    return h


def zora_ambush(romfs):
    """(placements, groups, read-back) for remake_zora_ambush."""
    import math
    from romtools import byml_load
    fs = _fs(romfs)

    def actors(rel):
        return byml_load(fs.read(rel))[0].get("Actors", [])

    def find(rel, h):
        a = next((x for x in actors(rel) if str(x.get("Hash")) == h), None)
        if a is None:
            raise RuntimeError(f"remake_zora_ambush: {rel} has no actor {h}")
        return a
    castle = find(*CASTLE_CAVE)
    if castle.get("Gyaml") != CAVE:
        raise RuntimeError("remake_zora_ambush: the castle's hidden hole isn't the cave piece")
    doors = [a for a in actors(CASTLE_DOORS) if a.get("Gyaml") == "WallCrack"
             and math.dist(a["Translate"], castle["Translate"]) < 20.0]
    if len(doors) != 3:
        raise RuntimeError(f"remake_zora_ambush: the castle cave has {len(doors)} wall cracks, not 3")
    if find(FT_ROOM, FT_SKULL).get("Gyaml") != "Enemy_Skulltula" or find(FT_ROOM, FT_AREA).get("Gyaml") != "Area":
        raise RuntimeError("remake_zora_ambush: the Forest Temple's first-room Skulltula and box aren't there")
    placements, groups, rb = [], [], []
    for level in AMBUSH_MAPS:
        lvl = level.split("_")[0]
        dyn, static = f"Banc/{lvl}/{level}_Dynamic.bcett.byml.zs", f"Banc/{lvl}/{level}_Static.bcett.byml.zs"
        caves = [a for a in actors(dyn) if a.get("Gyaml") == CAVE]
        if len(caves) != 1:
            raise RuntimeError(f"remake_zora_ambush: {dyn} has {len(caves)} hidden-hole caves")
        cave = caves[0]
        d = _yaw(cave.get("Rotate")) - _yaw(castle.get("Rotate"))
        c, s = math.cos(d), math.sin(d)

        def move(p, cave=cave, c=c, s=s):
            rx, ry, rz = (p[i] - castle["Translate"][i] for i in range(3))
            return [round(cave["Translate"][0] + rx * c + rz * s, 4), round(cave["Translate"][1] + ry, 4),
                    round(cave["Translate"][2] - rx * s + rz * c, 4)]
        taken = {int(a["Hash"]) for a in actors(static)} | {int(a["Hash"]) for a in actors(dyn)}
        made = []
        turn = [[c, 0, s], [0, 1, 0], [-s, 0, c]]
        for k, (rel, h) in enumerate(CASTLE_WALL_SKULLS):
            src = find(rel, h)
            rot = _euler(_mul(turn, _rot(src["Rotate"])))
            new = _new_hash(f"{level}/ambush/wall{k}", taken)
            placements.append({"file": static, "hash": h, "from_file": rel, "twin": str(new),
                               "set": {"Translate": move(src["Translate"]), "Rotate": [round(r, 6) for r in rot]},
                               "note": "remake_zora_ambush"})
            made.append(["wall", str(new)])
        for k, door in enumerate(doors):
            p = move(door["Translate"])
            out = [p[0] - cave["Translate"][0], p[2] - cave["Translate"][2]]
            n = math.hypot(*out)
            out = [out[0] / n, out[1] / n]
            yaw = math.atan2(out[0], out[1])
            skull, area, grp = (_new_hash(f"{level}/ambush/{x}{k}", taken) for x in ("hang", "area", "group"))
            placements.append({"file": static, "hash": FT_SKULL, "from_file": FT_ROOM, "twin": str(skull),
                               "set": {"Translate": [p[0], round(p[1] + HANG_HEIGHT, 4), p[2]],
                                       "Rotate": [0.0, round(yaw, 6), 0.0]},
                               "remove": ["Dynamic.DefaultDungeonRoomIndex"], "note": "remake_zora_ambush"})
            placements.append({"file": static, "hash": FT_AREA, "from_file": FT_ROOM, "twin": str(area),
                               "set": {"Translate": [round(p[0] + out[0] * AREA_IN, 4), round(p[1] + 1.5, 4),
                                                     round(p[2] + out[1] * AREA_IN, 4)],
                                       "Rotate": [0.0, round(yaw, 6), 0.0], "Scale": list(AREA_SCALE)},
                               "note": "remake_zora_ambush"})
            groups.append({"file": static, "logic": FT_MODULE, "hash": str(grp),
                           "references": [{"id": FT_IDS[0], "reference": str(skull)},
                                          {"id": FT_IDS[1], "reference": str(area)}]})
            made.append(["hang", str(skull), str(area), str(grp)])
        rb.append([static, made])
    return placements, groups, rb


# Fireball storms (remake_fireball_storms) ----------------------------------------------------------------------------
# Death Mountain Trail's burning-rock storm is a plain map actor, Obj_FallingRockManager_A_04: while its IsActive input
# is on it throws a rock (and the fire on it) every IntervalFrame frames from its own spot at its linked
# DestinationAnchors named "0", "1"... in turn, each rock FallTime seconds in the air. Its logic module
# (DeathMountainTrail_Child_Prefab_0656) turns it on while the player is in an Area box, and deletes the box for good
# once the peak is reached or that Great Fairy met. Our copy of that module (a new file, same size) is renamed and
# asks two flags of ours that are never true instead, so a storm never stops for good. Each spot gets a manager high
# above, its landing anchors on the ground (heights from the level's own collision) and a box, in the maps listed.
# The spots are open, flat stretches away from entrances, NPCs and checks.
STORM_MODULE_SRC = "Logic/DeathMountainTrail_Child_Prefab_0656.logic.module.ainb"
STORM_NAME_OLD, STORM_NAME = "DeathMountainTrail_Child_Prefab_0656", "RandoFireballStorm_Child_Prefab_0656"
STORM_MODULE = f"Logic/{STORM_NAME}.logic.module.ainb"
STORM_LOGIC = f"Logic/Module/RandoFireballStorm_Child_Prefab/{STORM_NAME}.logic.module.ain"
STORM_FLAG = ("MountainTrail_HasReachedPeak_Child", "Rando_FireballStorms_NeverStopped1")
STORM_EXP = ("Meet_GreatFairy_IsAfter_GetFairyBreath_Exp", "Rando_FireballStorms_NeverStopped_Exp_0001")
STORM_IDS = ("Obj_FallingRockManager_A_04_bdc5", "Area_e893")
TRAIL = "Banc/DeathMountainTrail/DeathMountainTrail_Child_Static.bcett.byml.zs"
TRAIL_MANAGER, TRAIL_ANCHOR, TRAIL_AREA = "6983923719394326603", "10491229337776050159", "11275613958305709883"
FIELD = ("HyruleField_Child", "HyruleField_Adult")
STORMS = (  # (name, levels, box centre, box size, manager, landing (x, z)s, interval frames, fall seconds)
    ("field_middle_road", FIELD, (75.0, 152.9, 95.0), (64.0, 12.0, 60.0), (170.0, 216.0, 60.0),
     ((75, 95), (85, 100), (65, 100), (80, 85), (70, 105), (85, 90)), 45.0, 3.5),
    ("field_south_central", FIELD, (55.0, 163.0, 190.0), (64.0, 12.0, 60.0), (150.0, 226.0, 160.0),
     ((55, 190), (65, 195), (45, 195), (60, 180), (50, 200), (65, 185)), 45.0, 3.5),
    ("field_west_road", FIELD, (-170.0, 137.1, 170.0), (64.0, 12.0, 60.0), (-75.0, 200.0, 135.0),
     ((-170, 170), (-160, 175), (-180, 175), (-165, 160), (-175, 180), (-160, 165)), 45.0, 3.5),
    ("castle_front_garden", ("HyruleCastle",), (14.0, 118.0, -76.0), (88.0, 10.0, 52.0), (14.0, 186.0, -165.0),
     ((25, -74), (28, -80), (4, -71), (25, -89), (-14, -86)), 60.0, 3.5),
)


def _cstr_edit(data, old, new):
    """A same-size bytes edit renaming a zero-ended string that's in the file once."""
    o = b"\0" + old.encode() + b"\0"
    if len(old) != len(new) or data.count(o) != 1:
        raise RuntimeError(f"remake_fireball_storms: {old} isn't in the module once, or {new} isn't as long")
    at = data.index(o) + 1
    return {"offset": at, "expect": old.encode().hex(), "bytes": new.encode().hex()}


def fireball_storms(romfs):
    """(new files, gamedata op, placements, groups, read-back) for remake_fireball_storms."""
    from romtools import byml_load
    from parity import _test_start as T
    fs = _fs(romfs)
    src = fs.raw(STORM_MODULE_SRC)
    edits = [_cstr_edit(src, STORM_NAME_OLD + ".logic.module", STORM_NAME + ".logic.module")
             if (b"\0" + (STORM_NAME_OLD + ".logic.module").encode() + b"\0") in src
             else _cstr_edit(src, STORM_NAME_OLD, STORM_NAME),
             _cstr_edit(src, *STORM_FLAG), _cstr_edit(src, *STORM_EXP)]
    for i in STORM_IDS:
        if src.count(b"\0" + i.encode() + b"\0") != 1:
            raise RuntimeError(f"remake_fireball_storms: the module has no node {i}")
    new_files = [{"to": STORM_MODULE, "from": STORM_MODULE_SRC, "bytes": edits, "note": "remake_fireball_storms"}]
    never = [[0, "Sequence_IsChildhood"], [0, "Sequence_IsChildhood"], [5], [4], [5]]  # not (it or not it)
    gamedata = {"add_bools": {STORM_FLAG[1]: False}, "add_boolexp": {STORM_EXP[1]: never}}
    trail = {str(a["Hash"]): a for a in byml_load(fs.read(TRAIL))[0]["Actors"]}
    if trail.get(TRAIL_MANAGER, {}).get("Gyaml") != "Obj_FallingRockManager_A_04" or \
            trail.get(TRAIL_ANCHOR, {}).get("Name") != "0" or trail.get(TRAIL_AREA, {}).get("Gyaml") != "Area":
        raise RuntimeError("remake_fireball_storms: Death Mountain Trail's storm actors aren't as expected")
    placements, groups, rb = [], [], []
    for name, levels, box, size, mgr, lands, interval, fall in STORMS:
        for level in levels:
            lvl = level.split("_")[0]
            static = f"Banc/{lvl}/{level}_Static.bcett.byml.zs"
            taken = {int(a["Hash"]) for a in byml_load(fs.read(static))[0].get("Actors", [])}
            w = T._world(fs, level, "adult" if level.endswith("Adult") else "child", list(box), radius=45.0)
            if w is None:
                raise RuntimeError(f"remake_fireball_storms: no collision read for {level}")
            anchors = []
            for k, (x, z) in enumerate(lands):
                floor = T._snap(w, [float(x), box[1] + 2.0, float(z)], "child")
                if floor is None or abs(floor[1] - box[1]) > 8.0:
                    raise RuntimeError(f"remake_fireball_storms: {name} in {level}: no ground at ({x}, {z})")
                h = _new_hash(f"{level}/storm/{name}/anchor{k}", taken)
                placements.append({"file": static, "hash": TRAIL_ANCHOR, "from_file": TRAIL, "twin": str(h),
                                   "set": {"Name": str(k), "Translate": [float(x), round(floor[1] + 0.5, 3),
                                                                         float(z)]},
                                   "note": "remake_fireball_storms"})
                anchors.append(str(h))
            m, a, g = (_new_hash(f"{level}/storm/{name}/{x}", taken) for x in ("manager", "area", "group"))
            placements.append({"file": static, "hash": TRAIL_MANAGER, "from_file": TRAIL, "twin": str(m),
                               "set": {"Translate": list(mgr), "Dynamic": {"FallTime": fall,
                                                                           "IntervalFrame": interval}},
                               "add_links": [{"dst": x} for x in anchors], "note": "remake_fireball_storms"})
            placements.append({"file": static, "hash": TRAIL_AREA, "from_file": TRAIL, "twin": str(a),
                               "set": {"Translate": list(box), "Rotate": [0.0, 0.0, 0.0], "Scale": list(size)},
                               "note": "remake_fireball_storms"})
            groups.append({"file": static, "logic": STORM_LOGIC, "hash": str(g), "spawn_group": True,
                           "references": [{"id": STORM_IDS[0], "reference": str(m)},
                                          {"id": STORM_IDS[1], "reference": str(a)}]})
            rb.append([static, name, str(m), str(a), str(g), anchors])
    return new_files, gamedata, placements, groups, rb


# Special encounters (remake_special_encounters) ----------------------------------------------------------------------
# A Dead Hand in two dark holes (east Hyrule Field's ReDead hole and the Baby Dodongo hole at the foot of Death
# Mountain), and a silver Iron Knuckle in the open grass between Kakariko, the ranch and the Kokiri road. The Dead Hand
# is the Bottom of the Well's: its body links its four hands and an anchor in the ring's middle, and the five sit in
# one load group. The ring here is as wide as the cave allows (each hand on the body's floor, checked on the level's
# collision), hands facing the middle like the Well's. No room logic comes with it, so there's no chest or locked
# door, just the fight. The knight is the Spirit Temple's, without its chair: it sits until you hit it or bump it.
WELL = "Banc/BottomOfTheWell/BottomOfTheWell_Static.bcett.byml.zs"
DEAD_HAND = "10792357661756255471"
DEAD_HAND_HANDS = ("6556237354808971088", "15788122918496444273", "17101304283078169858", "17564396431463511503")
DEAD_HAND_MIDDLE = "1194749428614080105"
SPIRIT = "Banc/SpiritTemple/SpiritTemple_Static.bcett.byml.zs"
KNIGHT = "7930694341815014340"
ENCOUNTERS = (  # (name, levels, spot, cave axis in degrees or None for the knight)
    ("redead_hole", ("HyruleField_Child", "HyruleField_Adult"), (156.9, 135.84, 21.2), 45.0),
    ("dodongo_hole", ("DeathMountainTrail_Child", "DeathMountainTrail_Adult"), (-5.2, 58.17, -34.2), 15.0),
    ("field_knight", ("HyruleField_Child", "HyruleField_Adult"), (134.0, 157.7, 168.5), None),
)
ROOM_KEY = "Dynamic.DefaultDungeonRoomIndex"


def special_encounters(romfs):
    """(placements, groups, read-back) for remake_special_encounters."""
    import math
    from romtools import byml_load
    from parity import _test_start as T
    fs = _fs(romfs)
    well = {str(a["Hash"]): a for a in byml_load(fs.read(WELL))[0]["Actors"]}
    if well.get(DEAD_HAND, {}).get("Gyaml") != "Enemy_DeadHand" or \
            {str(ln["Dst"]) for ln in well[DEAD_HAND].get("Links") or []} != set(DEAD_HAND_HANDS) | {DEAD_HAND_MIDDLE}:
        raise RuntimeError("remake_special_encounters: the Bottom of the Well's Dead Hand isn't as expected")
    spirit = {str(a["Hash"]): a for a in byml_load(fs.read(SPIRIT))[0]["Actors"]}
    if spirit.get(KNIGHT, {}).get("Gyaml") != "Enemy_IronKnuckle_Silver":
        raise RuntimeError("remake_special_encounters: the Spirit Temple's silver Iron Knuckle isn't there")
    placements, groups, rb = [], [], []
    for name, levels, spot, axis in ENCOUNTERS:
        for level in levels:
            lvl = level.split("_")[0]
            static = f"Banc/{lvl}/{level}_Static.bcett.byml.zs"
            taken = {int(a["Hash"]) for a in byml_load(fs.read(static))[0].get("Actors", [])}
            age = "adult" if level.endswith("Adult") else "child"
            w = T._world(fs, level, age, list(spot), radius=20.0)
            floor = T._snap(w, [spot[0], spot[1] + 1.5, spot[2]], age) if w else None
            if floor is None or abs(floor[1] - spot[1]) > 1.0:
                raise RuntimeError(f"remake_special_encounters: {name} in {level}: no floor at {spot}")
            if axis is None:
                h = _new_hash(f"{level}/encounter/{name}", taken)
                placements.append({"file": static, "hash": KNIGHT, "from_file": SPIRIT, "twin": str(h),
                                   "set": {"Translate": [round(v, 3) for v in floor], "Rotate": [0.0, 0.0, 0.0]},
                                   "remove": [ROOM_KEY], "note": "remake_special_encounters"})
                rb.append([static, name, "knight", str(h)])
                continue
            ring = None
            for radius in (3.0, 2.5, 2.0):
                spots = []
                for k, deg in enumerate((90.0, 180.0, 0.0, 270.0)):  # the Well's order: +x, -z, +z, -x
                    t = math.radians(deg + axis)
                    p = [floor[0] + radius * math.sin(t), floor[1] + 1.0, floor[2] + radius * math.cos(t)]
                    f = T._snap(w, p, age)
                    if f is None or abs(f[1] - floor[1]) > 0.6:
                        break
                    spots.append((f, math.atan2(floor[0] - f[0], floor[2] - f[2])))
                if len(spots) == 4:
                    ring = spots
                    break
            if ring is None:
                raise RuntimeError(f"remake_special_encounters: {name} in {level}: no room for the hands")
            body = _new_hash(f"{level}/encounter/{name}/body", taken)
            middle = _new_hash(f"{level}/encounter/{name}/middle", taken)
            hands = []
            for k, ((f, yaw), src) in enumerate(zip(ring, DEAD_HAND_HANDS)):
                h = _new_hash(f"{level}/encounter/{name}/hand{k}", taken)
                placements.append({"file": static, "hash": src, "from_file": WELL, "twin": str(h),
                                   "set": {"Translate": [round(v, 3) for v in f], "Rotate": [0.0, round(yaw, 6), 0.0]},
                                   "remove": [ROOM_KEY], "note": "remake_special_encounters"})
                hands.append(str(h))
            placements.append({"file": static, "hash": DEAD_HAND_MIDDLE, "from_file": WELL, "twin": str(middle),
                               "set": {"Translate": [round(v, 3) for v in floor]}, "note": "remake_special_encounters"})
            placements.append({"file": static, "hash": DEAD_HAND, "from_file": WELL, "twin": str(body),
                               "set": {"Translate": [round(v, 3) for v in floor], "Rotate": [0.0, 0.0, 0.0]},
                               "remove": [ROOM_KEY], "add_links": [{"dst": x} for x in hands + [str(middle)]],
                               "note": "remake_special_encounters"})
            groups.append({"file": static, "spawn_only": [str(body)] + hands + [str(middle)]})
            rb.append([static, name, "dead_hand", str(body), hands, str(middle)])
    return placements, groups, rb


# More enemies (remake_more_enemies: off | half | double) -------------------------------------------------------------
# A copy of plain enemies (no links either way, in no logic group, no rail) 1.2 m from each, from
# data/rando/chaos_enemies.json (_chaos_build.py: a walking kind's spot is floor next to its own, a flier keeps its
# height). "double" copies all of them, "half" about every other one (picked by the seed). A copy takes its enemy's
# place in the level's load groups and isn't counted by any room, so a room that opens once its enemies are beaten
# still opens when the game's own are. Left out: anything tied to water, walls, ceilings, puzzles or one room
# (Octoroks, Skulltulas, flying pots, Beamos, Armos, tricky doors, Gohma's eggs), and bosses and minibosses. More
# enemies cost frame rate.
MORE_GROUND = ("Enemy_Dekubaba", "Enemy_Dekubaba_Withered", "Enemy_ReDead", "Enemy_Tektite_Blue", "Enemy_Tektite_Red",
               "Enemy_BabyDodongo", "Enemy_Dodongo", "Enemy_LikeLike", "Enemy_TorchSlug", "Enemy_Freezard_Fixed",
               "Enemy_Peahat")
MORE_FLY = ("Enemy_Keese", "Enemy_Keese_Fire", "Enemy_Keese_Ice", "Enemy_Guay_Fixed", "Enemy_Biri",
            "Enemy_Bubble_Red", "Enemy_Bubble_Green", "Enemy_Poe")
MORE_DATA = os.path.join(HERE, "data", "rando", "chaos_enemies.json")


def more_enemies(mode, seed):
    """(placements, read-back) for remake_more_enemies."""
    import hashlib
    import json
    files = json.load(open(MORE_DATA, encoding="utf-8"))["files"]
    placements, rb = [], []
    for rel, rows in sorted(files.items()):
        taken = {int(r[0]) for r in rows}
        for h, kind, spot in rows:
            if mode == "half" and hashlib.sha1(f"{seed}/more/{rel}/{h}".encode()).digest()[0] & 1:
                continue
            new = _new_hash(f"{rel}/more/{h}", taken)
            placements.append({"file": rel, "hash": h, "twin": str(new), "set": {"Translate": spot},
                               "note": "remake_more_enemies"})
            rb.append([rel, h, str(new), kind])
    return placements, rb


# Mega Like Likes (remake_mega_like_likes) ----------------------------------------------------------------------------
# Three big Like Likes in the Deku Tree's meadow, for each age, that eat shields. A new actor, Enemy_LikeLike_Mega: a
# copy of the Like Like's pack with three times the life (36), a grab that lasts half again as long and takes half
# again as much mashing (RestraintParam), and its own copies of four AI graphs (a file inside a pack has to be the same
# in every pack holding it, so the copies get their own names and the action graph calls them by those):
# - utility root: the game's own steal is off (the two root steps reading the rider message and acting on it), so a
#   swallow takes one shield, ours.
# - BasicAttack: when Link is swallowed (the Enter of that state), the first shield he holds of the Mirror, Hylian and
#   Deku Shield leaves his pouch and its flag of ours goes on (a mega Like Like holds it).
# - die: before the game's death steps, the first shield whose flag is on comes back to the pouch (if he hasn't got
#   another one meanwhile) and its flag goes off. One shield per kill. The queries read once, on entering.
# Our flags are saved, and the placements have no defeat flag, so the megas are back on every visit: leave with a
# shield inside and you win it back next time. Each placement is 1.6 times the size. The game's tag table marks the
# Like Like "bombs burst on touch" and a new actor can't join that packed table, so a bomb thrown at a mega bounces.
MEGA = "Enemy_LikeLike_Mega"
LL = "Enemy_LikeLike"
LL_PACK = f"Pack/Actor/{LL}.pack.zs"
MEGA_PACK = f"Pack/Actor/{MEGA}.pack.zs"
MEGA_LIFE, MEGA_SCALE, MEGA_GRAB, MEGA_HEAP = 36, 1.6, 1.5, 32 * 1024
MEGA_SHIELDS = (("Mirror", "Weapon_Shield_Mirror"), ("Hylian", "Weapon_Shield_Hylian"), ("Deku", "Weapon_Shield_Deku"))
MEGA_FLAG = "Rando_MegaLikeLike_Has{}Shield"
MEGA_LEVELS = ("KokiriForest_Child", "KokiriForest_Adult")
MEGA_SPOTS = ((76.0, 112.016, -44.0), (80.0, 114.959, -32.0), (82.0, 113.592, -14.0))  # flat, 5.6 m+ from any enemy
MEGA_YAW = -1.5708  # facing the village (west)
MEGA_FROM = ("Banc/BottomOfTheWell/BottomOfTheWell_Dynamic.bcett.byml.zs", "12994891237969030014")
ACTOR_INFO_TABLE = "RSDB/ActorInfo.Product.111.rstbl.byml.zs"
GAME_ACTOR_INFO_TABLE = "RSDB/GameActorInfo.Product.111.rstbl.byml.zs"
AI_PATH = "AI/{}.ainb"
GRAPHS = ("action.root", "utility.root", "action.BasicAttack.module", "action.die.module")
GLOBAL = "Pack/AI.Global.Product.111.pack.zs"
MEGA_NODES = {  # label: (pack, None for the Like Like's own; AI file; node index; node name) we copy from
    "sim": (None, "action.BasicAttack.module", 96, "Simultaneous"),
    "sel": (None, "action.BasicAttack.module", 90, "BoolSelector"),
    "none": (None, "action.BasicAttack.module", 91, "ExecuteGenericDummyAction"),
    "off": (None, "utility.root", 4, "ExecuteGenericDummyAction"),
    "num": (GLOBAL, "AI/Enemy_Tentacle_Red.utility.root.ainb", 2, "QueryGetPouchContentNumByActorName"),
    "eq": ("*", "AI/Animal_Cucco.action.Stop.module.ainb", 116, "QueryMathEqualS32"),
    "take": ("*", "AI/Player.action.rangedattack.module.ainb", 9, "OneShotAddOrRemovePouchContent"),  # Num -1
    "give": (GLOBAL, "AI/EquipmentCommon.event.root.ainb", 75, "OneShotAddOrRemovePouchContent"),  # Reason Put
    "flag": (GLOBAL, "AI/Door.root.ainb", 21, "OneShotSetNonStructGameDataBool"),
    "has": (GLOBAL, "AI/BeforehandLoadEventForEscapeFromRanch.module.ainb", 5, "QueryGetNonStructGameDataBool"),
}


def _mega_sources(romfs, fs):
    """{label: ({"pack", "file"}, node index)} for MEGA_NODES, each checked to be the node it names."""
    import ainb
    import packpaths
    from romtools import sarc_files
    out = {}
    for label, (pack, f, i, name) in MEGA_NODES.items():
        path = AI_PATH.format(f"{LL}.{f}") if pack is None else f
        pk = LL_PACK if pack is None else packpaths.index(romfs)[path][0] if pack == "*" else pack
        a = ainb.Ainb(sarc_files(fs.read(pk))[path])
        if a.nodes[i]["name"] != name and ainb.NODE_TYPES.get(a.nodes[i]["type"]) != name:
            raise RuntimeError(f"remake_mega_like_likes: {path} node {i} isn't {name}")
        out[label] = ({"pack": pk, "file": path}, i)
    return out


def mega_like_likes(romfs):
    """(new files, packs, ainb, byml, gamedata, placements, read-back) for remake_mega_like_likes."""
    import ainb
    from romtools import byml_load, sarc_files
    fs = _fs(romfs)
    src = _mega_sources(romfs, fs)
    files = sarc_files(fs.read(LL_PACK))
    ap = f"Actor/{LL}.engine__actor__ActorParam.bgyml"
    if not all(AI_PATH.format(f"{LL}.{g}") in files for g in GRAPHS) or ap not in files:
        raise RuntimeError("remake_mega_like_likes: the Like Like's pack isn't as expected")
    ba = ainb.Ainb(files[AI_PATH.format(f"{LL}.action.BasicAttack.module")])
    swallow = ba.nodes[23]  # the swallowed state: Enter 94, Update the EatSuccess sequence
    if ainb.NODE_TYPES.get(swallow["type"]) != "SplitTiming" or \
            {pl["name"]: pl["node"] for pl in swallow["plugs"][ainb.PLUG_CHILD]}.get("Enter") != 94 or \
            "EatSuccess" not in ainb.describe_node(ba, 13):
        raise RuntimeError("remake_mega_like_likes: BasicAttack's swallowed state isn't node 23")
    ut = ainb.Ainb(files[AI_PATH.format(f"{LL}.utility.root")])
    if [pl["node"] for pl in ut.nodes[0]["plugs"][ainb.PLUG_CHILD]][:2] != [1, 3] or \
            ut.nodes[1]["name"] != "ExecuteLikeLikeRiderMessage":
        raise RuntimeError("remake_mega_like_likes: the utility root doesn't start with the rider message")
    die = ainb.Ainb(files[AI_PATH.format(f"{LL}.action.die.module")])
    if die.nodes[5]["name"] != "OneShotDropReserveDropItemCreate" or \
            5 not in [pl["node"] for pl in die.nodes[4]["plugs"][ainb.PLUG_CHILD]]:
        raise RuntimeError("remake_mega_like_likes: the die module's drop step isn't in node 4")

    def own(g, who=MEGA):
        return f"{who}.{g}"

    def path(g, who=MEGA):
        return AI_PATH.format(own(g, who))

    flag = {k: MEGA_FLAG.format(k) for k, _ in MEGA_SHIELDS}
    actor = {k: f"Work/Actor/{n}.engine__actor__ActorParam.gyml" for k, n in MEGA_SHIELDS}
    life_c = f"Component/LifeParam/{MEGA}.game__component__LifeParam.bgyml"
    life_f = f"Life/LifeParameters/{MEGA}.game__life__LifeParameters.bgyml"
    gpt = f"GameParameter/GameParameterTable/{MEGA}.engine__actor__GameParameterTable.bgyml"
    grab = f"GameParameter/RestraintParam/{MEGA}.game__enemy__RestraintParam.bgyml"
    bsa = f"Component/BSAParam/{MEGA}.game__component__BSAParam.bgyml"
    restraint = byml_load(files[f"GameParameter/RestraintParam/{LL}.game__enemy__RestraintParam.bgyml"])[0]
    new_files = [{"to": MEGA_PACK, "from": LL_PACK, "note": f"{MEGA}: remake_mega_like_likes (a copy of {LL})"}]
    packs = [
        {"pack": MEGA_PACK, "file": f"Actor/{MEGA}.engine__actor__ActorParam.bgyml", "new_from": ap,
         "set": {"Components.BSARef": "?" + bsa, "Components.LifeRef": "?" + life_c,
                 "Components.GameParameterTableRef": "?" + gpt}},
        {"pack": MEGA_PACK, "file": bsa, "new_from": f"Component/BSAParam/{LL}.game__component__BSAParam.bgyml",
         "set": {"ActionSlotMainAin": f"Work/AI/Root/Enemy/{own('action.root')}.ain",
                 "UtilityAinPath": f"Work/AI/Root/Enemy/{own('utility.root')}.ain"}},
        {"pack": MEGA_PACK, "file": life_c, "new_from": f"Component/LifeParam/{LL}.game__component__LifeParam.bgyml",
         "set": {"LifeParameters": f"Work/Life/LifeParameters/{MEGA}.game__life__LifeParameters.gyml"}},
        {"pack": MEGA_PACK, "file": life_f, "new_from": f"Life/LifeParameters/{LL}.game__life__LifeParameters.bgyml",
         "set": {"MaxLife": MEGA_LIFE}},
        {"pack": MEGA_PACK, "file": gpt,
         "new_from": f"GameParameter/GameParameterTable/{LL}.engine__actor__GameParameterTable.bgyml",
         "set": {"Components.RestraintParam": "?" + grab}},
        {"pack": MEGA_PACK, "file": grab,
         "new_from": f"GameParameter/RestraintParam/{LL}.game__enemy__RestraintParam.bgyml",
         "set": {"MaxRestraintFrame": round(restraint["MaxRestraintFrame"] * MEGA_GRAB, 1),
                 "GachaInputFrame": round(restraint["GachaInputFrame"] * MEGA_GRAB, 1)}}]
    packs += [{"pack": MEGA_PACK, "file": path(g), "new_from": path(g, LL)} for g in GRAPHS]

    def cp(label, i):
        spec, k = src[label]
        return {"copy": {"from": spec, "nodes": [k], "label": f"{label}{i}", "follow": False}}

    def r(label, i):
        return f"{label}{i}:{src[label][1]}"

    root_edits = [{"rename": {"old": own("action.root", LL), "new": own("action.root")}},
                  {"rename": {"old": own("action.BasicAttack.module", LL), "new": own("action.BasicAttack.module")}},
                  {"rename": {"old": own("action.die.module", LL), "new": own("action.die.module")}}]
    util_edits = [cp("off", 1), cp("off", 2),
                  {"rename": {"old": own("utility.root", LL), "new": own("utility.root")}},
                  {"set_child": {"parent": 0, "which": 0, "child": r("off", 1)}},
                  {"set_child": {"parent": 0, "which": 1, "child": r("off", 2)}}]
    take_kinds, give_kinds = [("sim", "E"), ("none", "T")], [("none", "F")]
    take = [{"rename": {"old": own("action.BasicAttack.module", LL), "new": own("action.BasicAttack.module")}},
            {"set_child": {"parent": 23, "which": "Enter", "child": r("sim", "E")}},
            {"add_child": {"parent": r("sim", "E"), "child": 94}},
            {"add_child": {"parent": r("sim", "E"), "child": r("sel", "T0")}}]
    give = [{"rename": {"old": own("action.die.module", LL), "new": own("action.die.module")}},
            {"add_child": {"parent": 4, "child": r("sel", "F0"), "first": True}}]
    for i, (k, name) in enumerate(MEGA_SHIELDS):
        last = i + 1 == len(MEGA_SHIELDS)
        t, nxt = f"T{i}", (r("none", "T") if last else r("sel", f"T{i + 1}"))
        take_kinds += [("num", t), ("eq", t), ("sel", t), ("sim", t), ("take", t), ("flag", t)]
        take += [{"set_input": {"node": r("num", t), "name": "ActorName", "value": name}},
                 {"set_property": {"node": r("num", t), "name": "OutputOnlyOnEnter", "value": True}},
                 {"set_input": {"node": r("eq", t), "name": "S32", "value": 0}},
                 {"set_property": {"node": r("eq", t), "name": "OutputOnlyOnEnter", "value": True}},
                 {"feed": {"from": r("num", t), "output": "Num", "to": r("eq", t), "input": "S32Base"}},
                 {"feed": {"from": r("eq", t), "output": "Bool", "to": r("sel", t), "input": "Input"}},
                 {"set_input": {"node": r("take", t), "name": "Actor", "value": actor[k]}},
                 {"set_input": {"node": r("flag", t), "name": "GameDataFullName", "value": flag[k]}},
                 {"set_input": {"node": r("flag", t), "name": "Value", "value": True}},
                 {"add_child": {"parent": r("sim", t), "child": r("take", t)}},
                 {"add_child": {"parent": r("sim", t), "child": r("flag", t)}},
                 {"add_child": {"parent": r("sel", t), "child": nxt, "name": "True"}},  # none of it held: the next
                 {"add_child": {"parent": r("sel", t), "child": r("sim", t), "name": "False"}}]
        f, g, nxt = f"F{i}", f"G{i}", (r("none", "F") if last else r("sel", f"F{i + 1}"))
        give_kinds += [("has", f), ("sel", f), ("sim", g), ("num", g), ("eq", g), ("sel", g), ("give", g),
                       ("none", g), ("flag", g)]
        give += [{"set_input": {"node": r("has", f), "name": "GameDataFullName", "value": flag[k]}},
                 {"set_property": {"node": r("has", f), "name": "OutputOnlyOnEnter", "value": True}},
                 {"feed": {"from": r("has", f), "output": "Value", "to": r("sel", f), "input": "Input"}},
                 {"set_input": {"node": r("num", g), "name": "ActorName", "value": name}},
                 {"set_property": {"node": r("num", g), "name": "OutputOnlyOnEnter", "value": True}},
                 {"set_input": {"node": r("eq", g), "name": "S32", "value": 0}},
                 {"set_property": {"node": r("eq", g), "name": "OutputOnlyOnEnter", "value": True}},
                 {"feed": {"from": r("num", g), "output": "Num", "to": r("eq", g), "input": "S32Base"}},
                 {"feed": {"from": r("eq", g), "output": "Bool", "to": r("sel", g), "input": "Input"}},
                 {"set_input": {"node": r("give", g), "name": "Actor", "value": actor[k]}},
                 {"set_input": {"node": r("flag", g), "name": "GameDataFullName", "value": flag[k]}},
                 {"set_input": {"node": r("flag", g), "name": "Value", "value": False}},
                 {"add_child": {"parent": r("sel", g), "child": r("give", g), "name": "True"}},  # none since: give it
                 {"add_child": {"parent": r("sel", g), "child": r("none", g), "name": "False"}},
                 {"add_child": {"parent": r("sim", g), "child": r("sel", g)}},
                 {"add_child": {"parent": r("sim", g), "child": r("flag", g)}},
                 {"add_child": {"parent": r("sel", f), "child": r("sim", g), "name": "True"}},
                 {"add_child": {"parent": r("sel", f), "child": nxt, "name": "False"}}]
    note = "remake_mega_like_likes"
    ainb_ops = [{"pack": MEGA_PACK, "file": path("action.root"), "edits": root_edits, "note": note},
                {"pack": MEGA_PACK, "file": path("utility.root"), "edits": util_edits, "note": note},
                {"pack": MEGA_PACK, "file": path("action.BasicAttack.module"),
                 "edits": [cp(*x) for x in take_kinds] + take, "note": note},
                {"pack": MEGA_PACK, "file": path("action.die.module"),
                 "edits": [cp(*x) for x in give_kinds] + give, "note": note}]
    info = next(x for x in byml_load(fs.read(ACTOR_INFO_TABLE), allow_big=True)[0] if x.get("__RowId") == LL)
    byml = [{"file": ACTOR_INFO_TABLE, "add_row": {"copy_of": LL, "set": {
                "__RowId": MEGA, "InstanceHeapSize": int(info["InstanceHeapSize"]) + MEGA_HEAP}},
             "note": f"{MEGA}: {note}"},
            {"file": GAME_ACTOR_INFO_TABLE, "add_row": {"copy_of": LL, "set": {"__RowId": MEGA, "MaxLife": MEGA_LIFE}}}]
    gamedata = {"add_bools": {x: False for x in flag.values()}}
    placements, rb = [], {"placements": [], "flags": sorted(flag.values())}
    for level in MEGA_LEVELS:
        rel = f"Banc/{level.split('_')[0]}/{level}_Dynamic.bcett.byml.zs"
        taken = {int(a["Hash"]) for a in byml_load(fs.read(rel))[0].get("Actors", [])}
        for n, spot in enumerate(MEGA_SPOTS):
            h = _new_hash(f"{level}/mega_like_like/{n}", taken)
            placements.append({"file": rel, "hash": MEGA_FROM[1], "from_file": MEGA_FROM[0], "twin": str(h),
                               "set": {"Gyaml": MEGA, "Translate": list(spot), "Rotate": [0.0, MEGA_YAW, 0.0],
                                       "Scale": [MEGA_SCALE] * 3},
                               "remove": [ROOM_KEY], "note": note})
            rb["placements"].append([rel, str(h)])
    return new_files, packs, ainb_ops, byml, gamedata, placements, rb


def verify_mega(fs, rb):
    """[problem] reading the mega Like Likes back: their pack, graphs, rows and placements."""
    import ainb
    from romtools import byml_load, sarc_files
    bad = []
    try:
        files = sarc_files(fs.read(MEGA_PACK))
    except Exception:  # noqa: BLE001 (not written at all)
        return [f"mega Like Likes: {MEGA_PACK} isn't in the patch"]
    apm = byml_load(files[f"Actor/{MEGA}.engine__actor__ActorParam.bgyml"])[0]["Components"]
    if MEGA not in apm.get("BSARef", "") or MEGA not in apm.get("LifeRef", ""):
        bad.append("mega Like Likes: its ActorParam doesn't point at its own AI and life")
    life = byml_load(files[f"Life/LifeParameters/{MEGA}.game__life__LifeParameters.bgyml"])[0]
    if life.get("MaxLife") != MEGA_LIFE:
        bad.append(f"mega Like Likes: life {life.get('MaxLife')}, not {MEGA_LIFE}")
    graphs = {g: ainb.Ainb(files[AI_PATH.format(f"{MEGA}.{g}")]) for g in GRAPHS}
    if {m["path"] for m in graphs["action.root"].modules} & {f"{LL}.action.BasicAttack.module.ainb",
                                                             f"{LL}.action.die.module.ainb"}:
        bad.append("mega Like Likes: its action graph still calls the Like Like's own BasicAttack or die module")
    if any(graphs["utility.root"].nodes[pl["node"]]["name"] == "ExecuteLikeLikeRiderMessage"
           for pl in graphs["utility.root"].nodes[0]["plugs"][ainb.PLUG_CHILD]):
        bad.append("mega Like Likes: the game's own steal still runs")
    for g, num in (("action.BasicAttack.module", -1), ("action.die.module", 1)):
        hits = [n for n in graphs[g].nodes if n["name"] == "OneShotAddOrRemovePouchContent"
                and any(e["name"] == "Num" and e["value"] == num for e in n["inputs"]["int"])]
        if len(hits) != len(MEGA_SHIELDS):
            bad.append(f"mega Like Likes: {g} has {len(hits)} shield {'takes' if num < 0 else 'returns'}, "
                       f"not {len(MEGA_SHIELDS)}")
    if MEGA not in {x.get("__RowId") for x in byml_load(fs.read(ACTOR_INFO_TABLE), allow_big=True)[0]}:
        bad.append(f"mega Like Likes: no ActorInfo row {MEGA}")
    for rel, h in rb.get("placements") or []:
        a = next((x for x in byml_load(fs.read(rel))[0].get("Actors", []) if str(x["Hash"]) == h), None)
        if a is None or a.get("Gyaml") != MEGA or [round(v, 2) for v in a.get("Scale") or []] != [MEGA_SCALE] * 3:
            bad.append(f"mega Like Likes: {rel} {h} isn't a {MEGA} at {MEGA_SCALE}x")
    return bad


# Fake pots (remake_fake_pots) ----------------------------------------------------------------------------------------
# About one in FAKE_ONE_IN plain pots is a flying pot that looks just like it. Only pot kinds whose flying twin the game
# itself places among them: the Ice Cavern's flying pots sit with Obj_Pot_A_04, the Shadow Temple's with _07, the
# Spirit Temple's and Gerudo Fortress's with _05 (the flying pot model with that colour). A pot qualifies when nothing
# else is tied to it: no links either way, in no logic group, no fixed drop (its Dynamic holds only its room), not in a
# shop or game room. A pot that's a check in this seed (shuffled pots, empty ones too) stays a pot. Picked by the seed.
FAKE_POTS = {"Obj_Pot_A_04": "Enemy_FlyingPot_IceCavern", "Obj_Pot_A_05": "Enemy_FlyingPot_SpiritTemple",
             "Obj_Pot_A_07": "Enemy_FlyingPot_ShadowTemple"}
FAKE_KEYS = {"Dynamic", "Gyaml", "Hash", "IsPhysicsStable", "Phive", "Rotate", "SRTHash", "Translate"}
FAKE_ONE_IN = 4
FAKE_SKIP = ("Shop", "Bazaar", "Shooting", "Bowling", "Mask", "Treasure")


def fake_pots(romfs, seed, check_names=()):
    """(placements, read-back) for remake_fake_pots. check_names: the drop_map locations that are checks in this seed
    (parity.drops.kept), whose objects stay as they are."""
    import hashlib
    import json
    from romtools import byml_load
    fs = _fs(romfs)
    checks = set()

    def walk(o):
        if isinstance(o, dict):
            if "file" in o and "hash" in o:
                checks.add(str(o["hash"]))
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    if check_names:
        dm = json.load(open(os.path.join(HERE, "data", "rando", "drop_map.json"), encoding="utf-8"))
        for sec in ("drops", "new"):
            for name, e in (dm.get(sec) or {}).items():
                if name in check_names:
                    walk(e)
    placements, rb = [], []
    banc = os.path.join(romfs, "Banc")
    for lvl in sorted(os.listdir(banc)):
        if not os.path.isdir(os.path.join(banc, lvl)) or lvl in ("BancBasedResource", "DreamWorld"):
            continue
        names = [f for f in sorted(os.listdir(os.path.join(banc, lvl))) if f.endswith(".bcett.byml.zs")]
        docs = {f: byml_load(fs.read(f"Banc/{lvl}/{f}"))[0] for f in names}
        tied = set()
        for y in docs.values():
            tied |= {str(ln.get("Dst")) for a in y.get("Actors", []) for ln in a.get("Links") or []}
            tied |= {str(r.get("Reference")) for g in y.get("AiGroups") or [] for r in g.get("References") or []}
        for f, y in docs.items():
            if any(k in f for k in FAKE_SKIP):
                continue
            rel = f"Banc/{lvl}/{f}"
            for a in y.get("Actors", []):
                h = str(a["Hash"])
                if a.get("Gyaml") not in FAKE_POTS or set(a) - FAKE_KEYS or a.get("Links") or h in tied or \
                        set(a.get("Dynamic") or {}) - {"DefaultDungeonRoomIndex"} or h in checks:
                    continue
                if hashlib.sha1(f"{seed}/fake_pot/{rel}/{h}".encode()).digest()[0] % FAKE_ONE_IN:
                    continue
                op = {"file": rel, "hash": h, "set": {"Gyaml": FAKE_POTS[a["Gyaml"]]}, "note": "remake_fake_pots"}
                if "IsPhysicsStable" in a:
                    op["remove"] = ["IsPhysicsStable"]
                placements.append(op)
                rb.append([rel, h, FAKE_POTS[a["Gyaml"]]])
    return placements, rb


# Spawn combo (remake_spawn_combo) ------------------------------------------------------------------------------------
# Hold both sticks in and press D-pad Down: a random one of SPAWN_KINDS appears 3 m in front of Link. D-pad Up (sticks
# still in): the same kind again. Link's scheduler root (AI/Player.scheduler.root, the same file in the Base, Child and
# Adult packs: a Simultaneous of three modules) gets one more branch:
# - buttons: QueryControllerGetMask and two QueryControllerTrigMaskChecker (the hold mask for the stick clicks, the
#   press mask for the D-pad, which is true on the press frame only, so one press makes one enemy), as the game's own
#   GameSystemActor event graph reads buttons;
# - Down: three QueryGenericGetRandomBool pick one of eight through a tree of BoolSelectors; the leaf saves its three
#   bits in our flags (SPAWN_BITS) and asks Link's actor holder for the enemy
#   (OneShotActorHolderTryRequestCreateActorWithActorFileName, the way chests make their contents). Up walks the same
#   tree on the saved bits;
# - every frame: once the holder has a created enemy waiting (QueryActorHolderIsExistEnableCancelSleepActorHolderData),
#   it's woken at Link's position plus three times his forward direction plus 1 m up (OneShotActorHolderTryCancelSleepActor).
# The holder entry SPAWN_KEY is a copy of the chest's "Content" one: no fixed actor, and a wild actor once woken.
SPAWN_KINDS = ("Enemy_Keese", "Enemy_Tektite_Red", "Enemy_Dekubaba", "Enemy_Wolfos", "Enemy_Stalfos", "Enemy_ReDead",
               "Enemy_LikeLike", "Enemy_Moblin")
SPAWN_BITS = tuple(f"Rando_SpawnCombo_Bit{k}" for k in range(3))
SPAWN_KEY = "RandoSpawn"
SPAWN_GRAPH = "AI/Player.scheduler.root.ainb"
SPAWN_PACKS = ("Pack/Actor/Player_Base.pack.zs", "Pack/Actor/Player_Child.pack.zs", "Pack/Actor/Player_Adult.pack.zs")
SPAWN_HOLDER = "Component/ActorHolderParam/Player.game__component__ActorHolderParam.bgyml"
SPAWN_CHEST = ("Pack/Actor/Obj_TBox_A_01.pack.zs", "Component/ActorHolderParam/Obj_TBox.game__component__ActorHolderParam.bgyml",
               "Content")
SPAWN_HEAP = 64 * 1024
SPAWN_NODES = {  # label: (pack, AI file, node index, node name) we copy from
    "mask": ("Pack/Actor/GameSystemActor.pack.zs", "AI/GameSystemActor.event.root.ainb", 278, "QueryControllerGetMask"),
    "chk": ("Pack/Actor/GameSystemActor.pack.zs", "AI/GameSystemActor.event.root.ainb", 277,
            "QueryControllerTrigMaskChecker"),
    "rnd": (GLOBAL, "AI/ExecuteDarkLinkMirrorAction.module.ainb", 21, "QueryGenericGetRandomBool"),
    "make": ("Pack/Actor/Npc_Zora_001.pack.zs", "AI/Npc_Zora_001.event.root.ainb", 20,
             "OneShotActorHolderTryRequestCreateActorWithActorFileName"),
    "ready": ("Pack/Actor/Enemy_BabyDodongo.pack.zs", "AI/Enemy_Dodongo.utility.root.ainb", 8,
              "QueryActorHolderIsExistEnableCancelSleepActorHolderData"),
    "wake": ("Pack/Actor/Animal_Frog_Base.pack.zs", "AI/Animal_Frog.event.root.ainb", 5,
             "OneShotActorHolderTryCancelSleepActor"),
    "pos": (GLOBAL, "AI/AISchedule.action.ReflectFlyMove.module.ainb", 5, "QueryActorGetPosition"),
    "fwd": (GLOBAL, "AI/ActorCommon.QueryMathCalcTargetIsInFront.module.ainb", 0, "QueryActorGetForwardDir"),
    "add": (GLOBAL, "AI/ActorCommon.ExecuteSimpleCctTurn.module.ainb", 13, "QueryMathAddVector3f"),
}


def spawn_combo(romfs):
    """(packs, ainb, byml, gamedata, read-back) for remake_spawn_combo."""
    import ainb
    from romtools import byml_load, sarc_files
    fs = _fs(romfs)
    for k in SPAWN_KINDS:
        if not os.path.exists(os.path.join(romfs, "Pack", "Actor", f"{k}.pack.zs")):
            raise RuntimeError(f"remake_spawn_combo: no pack for {k}")
    src = dict(_mega_sources(romfs, fs))  # sim, sel, none, flag, has
    for label, (pk, f, i, name) in SPAWN_NODES.items():
        a = ainb.Ainb(sarc_files(fs.read(pk))[f])
        if a.nodes[i]["name"] != name:
            raise RuntimeError(f"remake_spawn_combo: {f} node {i} isn't {name}")
        src[label] = ({"pack": pk, "file": f}, i)
    root = ainb.Ainb(sarc_files(fs.read(SPAWN_PACKS[0]))[SPAWN_GRAPH])
    start = next(c["main"] for c in root.commands if c["name"] == "Root")
    if not root.is_plain_simultaneous(start):
        raise RuntimeError("remake_spawn_combo: Link's scheduler root doesn't start at a Simultaneous")
    chest = byml_load(sarc_files(fs.read(SPAWN_CHEST[0]))[SPAWN_CHEST[1]])[0]["ActorHoldSettings"][SPAWN_CHEST[2]]
    copies, edits = [], []

    def node(label, tag):
        spec, k = src[label]
        copies.append({"copy": {"from": spec, "nodes": [k], "label": f"{label}{tag}", "follow": False}})
        return f"{label}{tag}:{k}"

    def sel(tag, feed_from, output, true, false):
        s = node("sel", tag)
        edits.extend([{"feed": {"from": feed_from, "output": output, "to": s, "input": "Input"}},
                      {"add_child": {"parent": s, "child": true, "name": "True"}},
                      {"add_child": {"parent": s, "child": false, "name": "False"}}])
        return s

    def make(tag, kind):
        m = node("make", tag)
        edits.extend([{"set_input": {"node": m, "name": "ActorFileName", "value": kind}},
                      {"set_input": {"node": m, "name": "Key", "value": SPAWN_KEY}}])
        return m

    def tree(tag, bits, leaf, depth=0, path=()):
        if depth == len(bits):
            return leaf(path)
        t = tree(tag, bits, leaf, depth + 1, path + (True,))
        f = tree(tag, bits, leaf, depth + 1, path + (False,))
        src_node, output = bits[depth]
        return sel(f"{tag}{''.join('1' if b else '0' for b in path)}", src_node, output, t, f)

    def kind_of(path):  # the path's bits, most significant first, as an index
        return SPAWN_KINDS[sum(1 << (len(path) - 1 - k) for k, b in enumerate(path) if b)]

    mask, hold, press = node("mask", "M"), node("chk", "H"), node("chk", "P")
    edits += [{"link": {"from": mask, "output": "ControllerHoldMask", "to": hold, "input": "ControllerTrigMask"}},
              {"link": {"from": mask, "output": "ControllerTrigMask", "to": press, "input": "ControllerTrigMask"}}]
    rnd = [node("rnd", k) for k in range(3)]
    saved = []
    for k, flag in enumerate(SPAWN_BITS):
        h = node("has", f"B{k}")
        edits.append({"set_input": {"node": h, "name": "GameDataFullName", "value": flag}})
        saved.append(h)

    def rolled(path):
        s = node("sim", "R" + "".join("1" if b else "0" for b in path))
        for k, b in enumerate(path):
            f = node("flag", "R" + "".join("1" if b else "0" for b in path) + str(k))
            edits.extend([{"set_input": {"node": f, "name": "GameDataFullName", "value": SPAWN_BITS[k]}},
                          {"set_input": {"node": f, "name": "Value", "value": b}},
                          {"add_child": {"parent": s, "child": f}}])
        edits.append({"add_child": {"parent": s, "child": make("R" + "".join("1" if b else "0" for b in path),
                                                                   kind_of(path))}})
        return s

    def again(path):
        return make("S" + "".join("1" if b else "0" for b in path), kind_of(path))

    roll = tree("R", [(x, "Bool") for x in rnd], rolled)
    same = tree("S", [(x, "Value") for x in saved], again)
    up = sel("UP", press, "TrigUp", same, node("none", "U"))
    down = sel("DN", press, "TrigDown", roll, up)
    rs = sel("RS", hold, "TrigRSPush", down, node("none", "R"))
    ls = sel("LS", hold, "TrigLSPush", rs, node("none", "L"))
    ready, wake, pos, fwd = node("ready", "W"), node("wake", "W"), node("pos", "W"), node("fwd", "W")
    adds = [node("add", k) for k in range(4)]
    edits += [{"set_input": {"node": ready, "name": "Key", "value": SPAWN_KEY}},
              {"set_input": {"node": wake, "name": "Key", "value": SPAWN_KEY}},
              {"link": {"from": pos, "output": "Position", "to": adds[0], "input": "InputA"}},
              {"link": {"from": fwd, "output": "Forward", "to": adds[0], "input": "InputB"}},
              {"link": {"from": adds[0], "output": "Result", "to": adds[1], "input": "InputA"}},
              {"link": {"from": fwd, "output": "Forward", "to": adds[1], "input": "InputB"}},
              {"link": {"from": adds[1], "output": "Result", "to": adds[2], "input": "InputA"}},
              {"link": {"from": fwd, "output": "Forward", "to": adds[2], "input": "InputB"}},
              {"link": {"from": adds[2], "output": "Result", "to": adds[3], "input": "InputA"}},
              {"set_input": {"node": adds[3], "name": "InputB", "value": [0.0, 1.0, 0.0]}},
              {"link": {"from": adds[3], "output": "Result", "to": wake, "input": "Pos"}}]
    woken = sel("WK", ready, "IsExist", wake, node("none", "W"))
    branch = node("sim", "TOP")
    edits += [{"add_child": {"parent": branch, "child": ls}}, {"add_child": {"parent": branch, "child": woken}},
              {"add_child": {"parent": start, "child": branch}}]
    ainb_ops = [{"pack": list(SPAWN_PACKS), "file": SPAWN_GRAPH, "edits": copies + edits, "note": "remake_spawn_combo"}]
    entry = {k: v for k, v in chest.items()}
    packs = [{"pack": "*", "file": SPAWN_HOLDER, "set": {f"ActorHoldSettings.{SPAWN_KEY}": entry},
              "note": "remake_spawn_combo"}]
    rows = {x.get("__RowId"): x for x in byml_load(fs.read(ACTOR_INFO_TABLE), allow_big=True)[0]}
    heap = {p.rsplit("/", 1)[-1].replace(".pack.zs", ""): None for p in SPAWN_PACKS}
    heap = {a: int(rows[a]["InstanceHeapSize"]) + SPAWN_HEAP for a in heap if rows.get(a, {}).get("InstanceHeapSize")}
    byml = [{"file": ACTOR_INFO_TABLE, "set": {f"[__RowId={a}].InstanceHeapSize": v for a, v in heap.items()},
             "note": "remake_spawn_combo"}]
    return packs, ainb_ops, byml, {"add_bools": {b: False for b in SPAWN_BITS}}, {"heap": heap, "kinds": list(SPAWN_KINDS)}


def verify_spawn(fs, rb):
    """[problem] reading the spawn combo back: Link's scheduler branch, the holder entry, the heap."""
    import ainb
    from romtools import byml_load, sarc_files
    bad = []
    for pk in SPAWN_PACKS:
        files = sarc_files(fs.read(pk))
        a = ainb.Ainb(files[SPAWN_GRAPH])
        names = [n["name"] for n in a.nodes]
        makes = sorted(e["value"] for n in a.nodes if n["name"] == SPAWN_NODES["make"][3]
                       for e in n["inputs"]["string"] if e["name"] == "ActorFileName")
        if names.count("QueryControllerTrigMaskChecker") != 2 or "OneShotActorHolderTryCancelSleepActor" not in names \
                or makes != sorted(SPAWN_KINDS * 2):
            bad.append(f"spawn combo: {pk} {SPAWN_GRAPH} hasn't the button branch making {len(SPAWN_KINDS)} kinds twice")
        if SPAWN_HOLDER in files and SPAWN_KEY not in byml_load(files[SPAWN_HOLDER])[0].get("ActorHoldSettings", {}):
            bad.append(f"spawn combo: {pk} {SPAWN_HOLDER} has no {SPAWN_KEY} entry")
    rows = {x.get("__RowId"): x for x in byml_load(fs.read(ACTOR_INFO_TABLE), allow_big=True)[0]}
    for actor, want in (rb.get("heap") or {}).items():
        if rows.get(actor, {}).get("InstanceHeapSize") != want:
            bad.append(f"spawn combo: {actor} InstanceHeapSize isn't {want}")
    return bad

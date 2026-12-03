"""remake_keys_page (OOTRR's Dungeon Keys tracker in Threads of Time): the tapestry shows one quest, "Dungeon Keys",
with an entry per dungeon that has keys. Each entry reads "Small Key: 1 (3/5)", the keys you hold now, then the ones
you've found out of the ones this seed has, and for a dungeon with a Boss Key, "Boss Key: 1/1" or "0/1". The game's
own quests still move on as usual; they're just not on the tapestry.

How (Longshot v3.2.0's game files):
- Quests are rows of RSDB/Challenge (copied from SubEvent_GetMelodySun's row, as main quests, with two steps: Ready
  and Tracking), and each one's step is a saved Enum, Step_<quest> (copied from Step_SubEvent_GetMelodySun's row).
  Ours start a new file at Tracking, so the page is there from the start without an event moving them on.
- The tapestry is Game/UI/ChallengeMenu/ChallengeMenuTable in Pack/Bootup: a list of panels by quest name. A panel
  with IsChildChallenge sits under the panel before it (the Door of Time panel has the Fire and Water Stones under
  it). Ours is the Door of Time's panel renamed, with a copy of the Fire Stone's panel per dungeon, and nothing else.
- A quest's lines are ChallengeMsg/Info_<quest>.msbt in each language: Name, then per step its text, its heading
  (_NextAction) and a checklist (_NextActionContent_NN). The panel's NextActionContent names a save-data flag per
  checklist line, and a line shows while its flag is true. A number tag in a line ({tag:2,1,...}, the same one the
  Great Fairies' prices use) shows a save-data Int as it is now, so the counts follow DungeonInfo.<dungeon>.
  SmallKeyNum and SmallKeyTotalNum by themselves.
- The menu only opens after the first Hyrule Field owl (UI_IsFinishChallengeMenuOpenEvent), so a new file starts with
  it open.
Words are the game's own where it has them (the key names, the dungeon names), and the rest is translated below."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))

TABLE = "RSDB/Challenge.Product.111.rstbl.byml.zs"
TEMPLATE_ROW = "Work/Challenge/SubEvent_GetMelodySun.game__challenge__Challenge.gyml"
TEMPLATE_STEP = "Step_SubEvent_GetMelodySun"
MAIN_CATEGORY = 460120899  # the main quests' category (AllSage, DoorOfTime, Get_StoneOfFire...)
PACK = "Pack/Bootup.Nin_Ounce_NVN2.pack.zs"
MENU = "Game/UI/ChallengeMenu/ChallengeMenuTable/ChallengeMenuTable.game__ui__ChallengeMenuTable.bgyml"
PARENT_PANEL, CHILD_PANEL = "DoorOfTime", "Get_StoneOfFire"
CHECKLIST_KEYS = ("NextActionContent", "UseNextActionContentStep", "IsDisplayGameDataFalse")
TEMPLATE_TEXT = "ChallengeMsg/Info_Meet_DekuTree.msbt"
MENU_OPEN = "UI_IsFinishChallengeMenuOpenEvent"
PARENT = "Rando_DungeonKeys"
STEPS = ("NotReady", "Ready", "Tracking", "Complete")
SHOWN = "Tracking"
ALWAYS = "Rando_KeysPage_Always_Exp"
HI, LO = "{tag:0,3,0000}", "{tag:0,3,ffff}"
# (game data name, OoTR dungeon, hint area for the game's own name, has a Boss Key)
DUNGEONS = (("ForestTemple", "Forest Temple", "FOREST_TEMPLE", True),
            ("FireTemple", "Fire Temple", "FIRE_TEMPLE", True),
            ("WaterTemple", "Water Temple", "WATER_TEMPLE", True),
            ("ShadowTemple", "Shadow Temple", "SHADOW_TEMPLE", True),
            ("SpiritTemple", "Spirit Temple", "SPIRIT_TEMPLE", True),
            ("BottomOfTheWell", "Bottom of the Well", "BOTTOM_OF_THE_WELL", False),
            ("GerudoTrainingGround", "Gerudo Training Ground", "GERUDO_TRAINING_GROUND", False),
            ("InsideGanonCastle", "Ganons Castle", "INSIDE_GANONS_CASTLE", True))
NAME = {"en": "Dungeon Keys", "de": "Dungeon-Schlüssel", "fr": "Clés des donjons", "es": "Llaves de las mazmorras",
        "it": "Chiavi dei dungeon", "nl": "Kerkersleutels", "pt": "Chaves das masmorras", "pl": "Klucze do lochów",
        "ru": "Ключи подземелий", "ja": "ダンジョンのカギ", "ko": "던전 열쇠", "zh_cn": "迷宫钥匙", "zh_tw": "迷宮鑰匙"}
# what the numbers after a Small Key mean: held now, then found / in this seed
LEGEND = {"en": "held now (found/in all)", "de": "jetzt (gefunden/insgesamt)", "fr": "en main (trouvées/en tout)",
          "es": "ahora (encontradas/en total)", "it": "ora (trovate/in tutto)", "nl": "nu (gevonden/in totaal)",
          "pt": "agora (encontradas/no total)", "pl": "teraz (znalezione/wszystkie)", "ru": "сейчас (найдено/всего)",
          "ja": "今 (見つけた数/全部)", "ko": "현재 (찾은 수/전체)", "zh_cn": "现有（已找到/总数）",
          "zh_tw": "現有（已找到/總數）"}
GANON_FALLBACK = {"de": "In Ganondorfs Schloss"}  # the German text has no name of its own for the castle's inside


def quest(data):
    return f"Rando_Keys_{data}"


def step_flag(q):
    return f"Step_{q}"


def row_id(q):
    return f"Work/Challenge/{q}.game__challenge__Challenge.gyml"


def text_file(q):
    return f"ChallengeMsg/Info_{q}.msbt"


def no_boss(data):
    return f"Rando_Keys_{data}_NoBoss_Exp"


def key_flag(data, member):
    return f"DungeonInfo.{data}.{member}"


def number_tag(name):
    """The game's number tag: the save-data Int `name` as it is when the line shows."""
    raw = struct.pack("<H", len(name)) + name.encode("ascii") + b"\xff\xff\x00"
    return "{tag:2,1," + raw.hex() + "}"


def totals(world):
    """{OoTR dungeon: Small Keys this seed has}: its keys placed anywhere, a key ring counting what it gives (the
    remake's own count, data/rando/dungeons_world.json, which the dungeons plugin's rings add). With the keys removed
    a new file starts with that count found."""
    import json
    with open(os.path.join(HERE, "data", "rando", "dungeons_world.json"), encoding="utf-8") as f:
        world_data = json.load(f)["dungeons"]
    ring = {d[1]: max(world_data[d[1]]["keys"], world_data[d[1]]["doors"]) for d in DUNGEONS}
    if getattr(world.settings, "shuffle_smallkeys", None) == "remove":
        return ring
    out = {d[1]: 0 for d in DUNGEONS}
    for loc in world.get_locations():
        name = loc.item.name if loc.item is not None else ""
        for dg in out:
            if name == f"Small Key ({dg})":
                out[dg] += 1
            elif name == f"Small Key Ring ({dg})":
                out[dg] += ring[dg]
    return out


def _texts(lang_key, small, boss, area, data, total, boss_key):
    """{label: markup} of one dungeon's quest in one language."""
    legend = f"{small}: {LEGEND[lang_key]}"
    lines = {"Name": area, "Ready": legend, "Ready_NextAction": NAME[lang_key], SHOWN: legend,
             f"{SHOWN}_NextAction": NAME[lang_key], "Complete": legend,
             f"{SHOWN}_NextActionContent_00": f"{small}: {HI}{number_tag(key_flag(data, 'SmallKeyNum'))}{LO} "
                                              f"({number_tag(key_flag(data, 'SmallKeyTotalNum'))}/{total})"}
    if boss_key:
        lines[f"{SHOWN}_NextActionContent_01"] = f"{boss}: {HI}1/1{LO}"
        lines[f"{SHOWN}_NextActionContent_02"] = f"{boss}: 0/1"
    return lines


def plan(romfs, world):
    """(byml ops, pack ops, gamedata op, text ops, read-back) for remake_keys_page."""
    from romtools import Romfs, byml_load, sarc_files
    from parity import _hints_extra as X
    fs = Romfs(romfs, os.path.join(HERE, "original"))
    rows = byml_load(fs.read(TABLE))[0]
    tmpl = next((r for r in rows if r.get("__RowId") == TEMPLATE_ROW), None)
    if tmpl is None or not tmpl.get("Steps"):
        raise RuntimeError(f"remake_keys_page: {TABLE} has no {TEMPLATE_ROW} with steps")
    have = {r.get("__RowId") for r in rows}
    step = {k: v for k, v in tmpl["Steps"][0].items()}
    quests = [PARENT] + [quest(d[0]) for d in DUNGEONS]
    if any(row_id(q) in have for q in quests):
        raise RuntimeError("remake_keys_page: the quest table already has our quests")
    byml = [{"file": TABLE, "add_row": {"copy_of": TEMPLATE_ROW, "set": {
        "__RowId": row_id(q), "Category": MAIN_CATEGORY, "IsCompleteTarget": False,
        "Steps": [dict(step, Name="Ready"), dict(step, Name=SHOWN)]}}, "note": "remake_keys_page"} for q in quests]
    menu = byml_load(sarc_files(fs.read(PACK))[MENU])[0]["ChallengeMenuParamArray"]
    panels = {p.get("ChallengeShort"): p for p in menu}
    if PARENT_PANEL not in panels or not panels.get(CHILD_PANEL, {}).get("IsChildChallenge"):
        raise RuntimeError(f"remake_keys_page: {MENU} has no {PARENT_PANEL} panel with {CHILD_PANEL} under it")
    parent = {k: v for k, v in panels[PARENT_PANEL].items() if k not in CHECKLIST_KEYS}
    group = [dict(parent, ChallengeShort=PARENT)]
    for data, _dg, _area, boss_key in DUNGEONS:
        child = {k: v for k, v in panels[CHILD_PANEL].items() if k not in CHECKLIST_KEYS}
        checklist = [ALWAYS] + ([key_flag(data, "IsGetBossKey"), no_boss(data)] if boss_key else [])
        group.append(dict(child, ChallengeShort=quest(data), NextActionContent=checklist,
                          UseNextActionContentStep=["Ready", SHOWN]))
    packs = [{"pack": PACK, "file": MENU, "set": {"ChallengeMenuParamArray": group}, "note": "remake_keys_page"}]
    exps = {ALWAYS: [[0, "Sequence_IsChildhood"], [0, "Sequence_IsChildhood"], [5], [4]]}  # it, or not it
    exps.update({no_boss(d[0]): [[0, key_flag(d[0], "IsGetBossKey")], [5]] for d in DUNGEONS if d[3]})
    gamedata = {"add_enums": {step_flag(q): {"like": TEMPLATE_STEP, "values": list(STEPS), "default": SHOWN}
                              for q in quests},
                "add_boolexp": exps, "defaults": {MENU_OPEN: True}}
    have_totals = totals(world)
    names = X._load(X.DATA)["item_names"]
    text = []
    for lang in sorted(names):
        key = X.LANG[lang]
        small = X._plain(names[lang]["Item_Dungeon_SmallKey"])
        boss = X._plain(names[lang]["Item_Dungeon_BossKey"])
        per = {PARENT: {"Name": NAME[key], "Ready": f"{small}: {LEGEND[key]}", "Ready_NextAction": NAME[key],
                        SHOWN: f"{small}: {LEGEND[key]}", f"{SHOWN}_NextAction": NAME[key],
                        "Complete": f"{small}: {LEGEND[key]}"}}
        for data, dg, area, boss_key in DUNGEONS:
            name = X.area_name(area, lang) or GANON_FALLBACK.get(key)
            if not name:
                raise RuntimeError(f"remake_keys_page: no {lang} name for {dg}")
            per[quest(data)] = _texts(key, small, boss, name, data, have_totals[dg], boss_key)
        for q, labels in per.items():
            for label, markup in labels.items():
                text.append({"lang": lang, "file": text_file(q), "label": label, "markup": markup, "add": True,
                             "new_file_from": TEMPLATE_TEXT, "note": "remake_keys_page"})
    rb = {"quests": quests, "totals": have_totals,
          "boss": {quest(d[0]): d[3] for d in DUNGEONS}, "languages": sorted(names)}
    return byml, packs, gamedata, text, rb


def verify(patch, rb, romfs):
    """[problem] reading the keys page back: the quest rows and their saved step flags, the menu holding only our
    panels, and every language's text with its live key counts."""
    import msbt
    from romtools import Romfs, byml_load, murmur3_32, sarc_files
    fs = Romfs(romfs, os.path.join(HERE, "original"), [patch])
    bad = []
    rows = {r.get("__RowId"): r for r in byml_load(fs.read(TABLE))[0]}
    for q in rb["quests"]:
        r = rows.get(row_id(q))
        if r is None or [s.get("Name") for s in r.get("Steps") or []] != ["Ready", SHOWN]:
            bad.append(f"keys page: {TABLE} has no {q} row with the steps Ready and {SHOWN}")
    gd = byml_load(fs.read("GameData/GameDataList.Product.110.byml.zs"), allow_big=True)[0]["Data"]
    enums = {e["Hash"]: e for e in gd["Enum"]}
    for q in rb["quests"]:
        e = enums.get(murmur3_32(step_flag(q)))
        if e is None or e.get("DefaultValue") != murmur3_32(SHOWN) or e.get("SaveFileIndex") != 0:
            bad.append(f"keys page: {step_flag(q)} isn't a saved step flag starting at {SHOWN}")
    menu = byml_load(sarc_files(fs.read(PACK))[MENU])[0]["ChallengeMenuParamArray"]
    if [p.get("ChallengeShort") for p in menu] != rb["quests"]:
        bad.append(f"keys page: the tapestry's panels are {[p.get('ChallengeShort') for p in menu][:4]}..., "
                   f"not only ours")
    elif not all(p.get("IsChildChallenge") for p in menu[1:]):
        bad.append("keys page: a dungeon's panel isn't under Dungeon Keys")
    for lang in rb["languages"]:
        files = msbt.read_archive(fs, lang)
        for q in rb["quests"]:
            f = files.get(text_file(q))
            if f is None:
                bad.append(f"keys page: {lang} has no {text_file(q)}")
                continue
            m = msbt.Msbt(f)
            need = ["Name", SHOWN, f"{SHOWN}_NextAction"]
            if q != PARENT:
                need.append(f"{SHOWN}_NextActionContent_00")
                if rb["boss"].get(q):
                    need += [f"{SHOWN}_NextActionContent_01", f"{SHOWN}_NextActionContent_02"]
            missing = [lb for lb in need if lb not in m.labels]
            if missing:
                bad.append(f"keys page: {lang} {text_file(q)} lacks {missing}")
            elif q != PARENT and "{tag:2,1," not in m.markup(f"{SHOWN}_NextActionContent_00"):
                bad.append(f"keys page: {lang} {q}'s key line has no live count")
    return bad

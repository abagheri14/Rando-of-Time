"""Part colours (OOTRR's colours, its 52 parts): every part of Link's gear, his hair and eyes, Navi's body and glow, the
Echo Gem and the heart pickups can take its own colour. Six parts are OoTR's own colour settings already (the three
tunics, both gauntlets, the mirror shield's frame, cosmetics.py). The other 46 are remake settings here,
remake_color_<part>:
  "Original" (the game's own look), "[Same as Parent]" (a part split off another follows it: the tunic's cloth,
  ropes and pants, the Zora tunic's pattern, ropes and scales, the Zora feather, the eyebrows, Navi's glow), "Random
  Choice" (a
  colour from OoTR's tunic list), "Completely Random", any colour of that list by name, or "#rrggbb".
remake_part_colors is OOTRR's colour mode: "picked" (each part as set), "random" (every part left at its default
takes its own random colour, OoTR's six included) or "shades" (one random colour, each of those parts a shade of it).
A split part left to follow its parent gets its own colour there unless the parent was picked.

How a part is painted (PARTS):
- A part's textures get recoloured in place like the tunics (_cosmetics_tex: its end colours mapped, so nothing
  gets decoded or re-encoded). Its selection is a hue band and a look (_cosmetics_tex.LOOKS): how colourful a
  colour has to be, or the greys for steel, and a lightness window. I took the parts, their textures and bands from
  OOTRR's list and checked each against the game's textures (hue histograms and renders). Several parts can share
  a texture: each reads the game's own colour and their changes add up (_cosmetics_apply._stacked).
- Colours that live in a model's material (gems, the child's hair, the eyebrows, the sword's grip) are the
  material's colour values (ns_param_color0..3). The first one listed for a model takes the colour and the others
  keep their brightness against it, no channel past 1 or past the game's own. They're same-size "bytes" edits in
  the model ("names" ops), checked against the game's bytes first.
- Navi's glow is her normal glow's particle colours, the ones OoTR's Navi Idle colour paints (cosmetics.py EFFECTS
  navi_color_default_inner). It follows her body's pick like OOTRR's does, and OoTR's own Navi Idle pick wins.
- Link's iris is shared by 61 models (most people's eyes). Link's three eye models read a recoloured copy instead
  (Eye_Inner_Iris_CmnTex_Plyer_Eye_Alb, a new texture), the others keep theirs.
I listed every model that reads each texture (all of Model/): besides Link's own models they're his item models
(the tunics, which follow correct_model_colors), the cutscene hat and boots, Dark Link, the broken Biggoron Sword,
the burning Deku Shield, the Master Sword in its pedestal, Dark Link's Master Sword scabbard and Navi's cutscene
model, which all wear the colour. The scabbards, the Kokiri Sword and the Echo Gem have one model each.
Kept from OOTRR on purpose: the heart container and heart piece (grey textures tinted by their materials) take the
colour through their material too, the Navi body's grey textures and wings stay as they are where they're grey.
Not tried in the game yet.
"""
import os
import random
import struct


def _sibling(name):
    """A module next to this one, as the plugins import them (parity.X) or by itself when that isn't a package."""
    import importlib
    try:
        return importlib.import_module(f"parity.{name}")
    except ImportError:
        return importlib.import_module(name)

ORIGINAL = "Original"
FOLLOW = "[Same as Parent]"
RANDOM = "Random Choice"
ANY = "Completely Random"
MODE = "remake_part_colors"
MODES = ("picked", "random", "shades")

C0, C1, C2, C3 = (f"ns_param_color{i}" for i in range(4))
LEATHER = (25, 12)
RED = (0, 8)
GOLD = (38, 12)
ZORA_BLUE = (222, 25)
END = "cosmetics_tab/equipment_color_section"
ADULT, CHILD, CHILD_OP = "Player_Adult.Player_Adult", "Player_Child.Player_Child", "Player_Child_Op.Player_Child_Op"
SWORD, PEDESTAL = "Weapon_Sword_Master.Weapon_Sword_Master", "Weapon_Sword_Master.Land_HrlCity_MasterSword"
MASTER = "Mt_Weapon_Sword_Master_Alb"
BIG0 = "Mt_Weapon_Sword_Biggoron_Alb.00"
HYLIAN = "Mt_Weapon_Shield_Hylian_Alb"
MIRROR = "Mt_Weapon_Shield_Mirror_Alb"
BRACELET = "Mt_Item_Gauntlet_Goron_Alb"
BELT, CHILD_LEATHER = "Mt_Leater_Upper_Player_Adult_Alb", "Mt_Leather_Player_Child_Alb"
BOOTS, GLOVE, GAUNTLET_GLOVE = ("Mt_Boots_Player_Adult_Alb", "Mt_Glove_Player_Adult_Alb",
                                "Mt_Glove_Armor_Adult_Gauntlet_Silver_Alb")
IRIS, LINK_IRIS = "Eye_Inner_Iris_CmnTex_Chara_Eye_Alb", "Eye_Inner_Iris_CmnTex_Plyer_Eye_Alb"
KOKIRI = "Mt_Weapon_Sword_Kokiri_Alb"
MASTER_SHEATH = "Mt_Weapon_Sheath_Master_Alb"
ECHO_GEM = "Item_AgonyStone.Item_AgonyStone"
NAVI_GLOW = "navi_color_default_inner"  # OoTR's Navi Idle colour, whose effects the glow part paints


def _part(pid, label, after, tex=(), band=None, look="plain", light=(0.0, 1.0), whole=(), vals=(), follow=None,
          via=None, copy=None, fx=None):
    return {"id": pid, "label": label, "after": after, "tex": list(tex), "band": band, "look": look, "light": light,
            "whole": list(whole), "vals": list(vals), "follow": follow, "via": via, "copy": copy, "fx": fx}


# "after": the setting the part sits after in the app (remake_ui.py). "via": the part is some of the textures of
# OoTR's tunic setting and is painted the way that setting paints them (cosmetics.py TUNIC_TEXTURES / EQUIPMENT).
# Textures whose part matches no colour of theirs are left out (Navi's grey body and wings, the Navi wings' second
# glow, the Biggoron Sword's second texture, which has none of the hilt's blue): there'd be nothing to paint.
PARTS = [
    _part("kokiri_cloth", "Kokiri Tunic: Cloth Weave", "kokiri_color", ["Angin_Tile_A_Alb"],
          follow="kokiri_color", via="kokiri_color"),
    _part("kokiri_ropes", "Kokiri Tunic: Ropes and Collar", "kokiri_color",
          ["Mt_Angin_Acs_Player_Adult_Alb", "Mt_Cloth_Parts_Player_Child_Alb"], follow="kokiri_color",
          via="kokiri_color"),
    _part("kokiri_pants", "Kokiri Tunic: Child Pants", "kokiri_color",
          ["Angin_Tile_A_Dark_Alb", "Mt_PantsParts_Player_Child_Alb"], follow="kokiri_color", via="kokiri_color"),
    _part("kokiri_shirt", "Kokiri Tunic: Undershirt", "kokiri_color", ["Mt_Inner_Player_Adult_Alb"], look="whole"),
    _part("kokiri_belt", "Kokiri Tunic: Belts and Child Boots", "kokiri_color", [BELT, CHILD_LEATHER], LEATHER,
          "cloth"),
    _part("feathers", "Kokiri Tunic: Feathers", "kokiri_color",
          ["Mt_Feather_Player_Adult_Alb", "Mt_Feather_Player_Child_Alb"]),
    _part("goron_trim", "Goron Tunic: Gold Trim", "goron_color",
          ["Mt_Angin_Armor_Adult_Goron_Alb", "Mt_HoodAcs_Armor_Adult_Goron_Alb"], (38, 10), "cloth"),
    _part("goron_belt", "Goron Tunic: Belt", "goron_color", ["Mt_Leater_Upper_Armor_Adult_Goron_Alb"], LEATHER,
          "cloth"),
    _part("goron_beads", "Goron Tunic: Beads", "goron_color",
          ["Mt_Beads_Armor_Adult_Goron_Alb", "Mt_Beads_B_Armor_Adult_Goron_Alb"]),
    _part("zora_pattern", "Zora Tunic: Pattern", "zora_color", ["Mt_Vest_Armor_Adult_Zora_Alb"],
          follow="zora_color", via="zora_color"),
    _part("zora_ropes", "Zora Tunic: Ropes", "zora_color", ["Mt_Angin_Acs_Armor_Adult_Zora_Alb"],
          follow="zora_color", via="zora_color"),
    _part("zora_scales", "Zora Tunic: Scale Trim", "zora_color", ["Mt_Parts_Armor_Adult_Zora_Alb"],
          follow="zora_color", via="zora_color"),
    _part("zora_belt", "Zora Tunic: Belt Sash", "zora_color", ["Mt_Leater_Upper_Armor_Adult_Zora_Alb"], (305, 18),
          "cloth"),
    _part("zora_shirt", "Zora Tunic: Undershirt", "zora_color", ["Mt_Inner_Armor_Adult_Zora_Alb"], look="whole"),
    _part("zora_feather", "Zora Tunic: Feather", "zora_color", ["Mt_Feather_Armor_Adult_Zora_Alb"],
          follow="feathers"),
    _part("gauntlet_jewels", "Gauntlet Jewels", "golden_gauntlets_color",
          vals=[(m, "Mt_Jewelry", [C0, C1, C2]) for m in ("Armor_Adult_Gauntlet_Silver.Armor_Adult_Gauntlet_Silver",
                                                          "Armor_Adult_Gauntlet_Gold.Armor_Adult_Gauntlet_Gold")]),
    # the mirror face is a pale rainbow (green over blue to pink), so it takes every hue but the warm ones of the
    # frame, the rivets and the leather, above a lightness that keeps it off them; its shine is a sphere map
    _part("mirror_face", "Mirror Shield Mirror", "mirror_shield_frame_color", [MIRROR], (225, 100), "sheen",
          (0.58, 1.0), whole=["Mt_Weapon_Shield_Mirror_Sphere_Emc"]),
    _part("boots", "Boots", END, [BOOTS], LEATHER, "cloth"),
    _part("gloves", "Gloves", END, [GLOVE, GAUNTLET_GLOVE], LEATHER, "cloth"),
    _part("leather_trim", "Red Leather Trim", END, [BELT, CHILD_LEATHER, BOOTS, GLOVE, GAUNTLET_GLOVE], RED, "cloth"),
    # the Kokiri Sword's one texture holds the red gem, the brown wood of the hilt and the pale grey blade (told from
    # greyish wood by its lightness)
    _part("kokiri_sword", "Kokiri Sword Gem", END, [KOKIRI], (350, 18)),
    _part("kokiri_hilt", "Kokiri Sword Hilt", END, [KOKIRI], LEATHER, "cloth"),
    _part("kokiri_blade", "Kokiri Sword Blade", END, [KOKIRI], look="metal", light=(0.52, 1.0)),
    # scabbards: the wood and leather, the Master Sword's blue panels and their gold (the grey clips and the Kokiri
    # scabbard's red stripe stay)
    _part("kokiri_sheath", "Kokiri Sword Scabbard", END, ["Mt_Weapon_Sheath_Kokiri_Alb"], LEATHER, "cloth"),
    # the grip is color1, the wrap's stripes color0 (a darker shade of it)
    _part("master_sword", "Master Sword Hilt", END, [MASTER], (250, 20),
          vals=[(SWORD, "Mt_Weapon_Sword_Master", [C1, C0]), (PEDESTAL, "Mt_Weapon_Sword_Master", [C1, C0])]),
    _part("master_blade", "Master Sword Blade", END, [MASTER], (195, 20), "cloth"),
    _part("master_sheath", "Master Sword Scabbard", END, [MASTER_SHEATH], (225, 30)),
    _part("master_sheath_gold", "Master Sword Scabbard Gold", END, [MASTER_SHEATH], GOLD, "vivid"),
    _part("biggoron_sword", "Biggoron Sword Hilt", END, [BIG0], ZORA_BLUE),
    _part("biggoron_gold", "Biggoron Sword Gold", END, [BIG0], (40, 18), "vivid"),
    _part("biggoron_blade", "Biggoron Sword Blade", END, [BIG0], look="metal", light=(0.62, 1.0)),
    _part("biggoron_sheath", "Biggoron Sword Scabbard", END, ["Mt_Weapon_Sheath_Biggoron_Alb"], LEATHER, "cloth"),
    _part("deku_shield", "Deku Shield Emblem", END, ["Mt_Body_Weapon_Shield_Deku_Alb"], (2, 14)),
    _part("hylian_shield", "Hylian Shield", END, [HYLIAN], (231, 35)),
    _part("hylian_trim", "Hylian Shield Trim", END, [HYLIAN], look="metal", light=(0.42, 1.0)),
    _part("boomerang", "Boomerang Gem", END,
          vals=[("Item_Boomerang.Item_Boomerang", "Mt_Item_Boomerang_Gem", [C0, C1, C2])]),
    _part("goron_bracelet", "Goron's Bracelet", END, [BRACELET], (42, 20), "cloth"),
    _part("bracelet_gem", "Goron's Bracelet Gem", END, [BRACELET], (345, 18),
          vals=[("Item_Gauntlet_Goron.Item_Gauntlet_Goron", "Mt_Item_Gauntlet_Goron_Glass", [C0, C2, C1])]),
    # the Echo Gem (the Stone of Agony): the gem has no colour texture, its green is three material values (the
    # brightest leads) and the swirl of its emission texture; the frame is the gold of its colour texture
    _part("echo_gem", "Echo Gem Glow", END, ["Mt_Item_AgonyStone_Emc"], (90, 30),
          vals=[(ECHO_GEM, "Mt_Item_AgonyStone", [C2, C0, C1])]),
    _part("echo_gem_frame", "Echo Gem Frame", END, ["Mt_Item_AgonyStone_Alb"], GOLD, "cloth"),
    # adult hair is its BC7 texture; the child's has no colour texture, it's the material's colours (the cutscene
    # child model too)
    _part("hair", "Link's Hair", END, ["Mt_Hairs_Player_Adult_Alb"],
          vals=[(m, "Mt_Hairs", [C0, C1, C3]) for m in (CHILD, CHILD_OP)]),
    # the eyebrow texture is grey, its colour is the material's (the hair's brown)
    _part("eyebrows", "Link's Eyebrows", END,
          vals=[(m, "Mt_Eyebrow", [C0, C1, C2, C3]) for m in (ADULT, CHILD, CHILD_OP)], follow="hair"),
    _part("eyes", "Link's Eyes", END, [LINK_IRIS], copy=(IRIS, [ADULT, CHILD, CHILD_OP])),
    _part("navi", "Navi's Body", "navi_color_prop_outer", ["Npc_Navi_Wings_Emc.00"],
          vals=[("Npc_Navi.Npc_Navi", m, [C1]) for m in ("Mt_Body", "Mt_Body_AlphaMask")]),
    _part("navi_glow", "Navi's Glow", "navi_color_prop_outer", follow="navi", fx=NAVI_GLOW),
    # the recovery heart is a red texture; the container and the piece are grey ones tinted by their material
    _part("hearts", "Heart Pickups", "heart_color", ["Mt_Obj_Heart_Alb"],
          vals=[("Obj_Heart_Container.Obj_Heart_Container", "Mt_Heart_Container", [C0]),
                ("Obj_Heart_Piece.Obj_Heart_Piece", "Mt_Heart_Piece", [C0])]),
]
BY_ID = {p["id"]: p for p in PARTS}
# OoTR's own colour settings that are parts too: their default (the game's own look) and label
OOTR = {"kokiri_color": ("Kokiri Green", "Kokiri Tunic"), "goron_color": ("Goron Red", "Goron Tunic"),
        "zora_color": ("Zora Blue", "Zora Tunic"), "silver_gauntlets_color": ("Silver", "Silver Gauntlets"),
        "golden_gauntlets_color": ("Gold", "Golden Gauntlets"), "mirror_shield_frame_color": ("Red", "Mirror Shield")}
# the item models (the tunics' Obj_Armor_*): the part textures each one reads (correct_model_colors off: they read
# vanilla copies of the recoloured ones)
ITEM_READS = {
    "Obj_Armor_Adult_Normal.Obj_Armor_Adult_Normal": ["Angin_Tile_A_Alb", "Mt_Angin_Acs_Player_Adult_Alb",
                                                      "Mt_Vest_Player_Adult_Alb", BELT],
    "Obj_Armor_Child_Normal.Obj_Armor_Child_Normal": ["Angin_Tile_A_Alb", "Mt_Cloth_Parts_Player_Child_Alb",
                                                      "Mt_Vest_Player_Child_Alb", CHILD_LEATHER],
    "Obj_Armor_Goron.Obj_Armor_Goron": ["Mt_Angin_Armor_Adult_Goron_Alb", "Mt_Vest_Armor_Adult_Goron_Alb",
                                        "Mt_Beads_Armor_Adult_Goron_Alb", "Mt_Beads_B_Armor_Adult_Goron_Alb",
                                        "Mt_HoodAcs_Armor_Adult_Goron_Alb", "Mt_Leater_Upper_Armor_Adult_Goron_Alb"],
    "Obj_Armor_Zora.Obj_Armor_Zora": ["Mt_Angin_Armor_Adult_Zora_Alb", "Mt_Angin_Acs_Armor_Adult_Zora_Alb",
                                      "Mt_Vest_Armor_Adult_Zora_Alb", "Mt_Parts_Armor_Adult_Zora_Alb",
                                      "Mt_Leater_Upper_Armor_Adult_Zora_Alb"],
}
# the Zora tunic's own colour value (its cloth material's color0, blue-violet): it goes with zora_color, on its item
# model too while that wears the colours (correct_model_colors)
ZORA_VALS = [("Armor_Adult_Zora.Armor_Adult_Zora", "Mt_Angin", [C0])]
ZORA_ITEM_VALS = [("Obj_Armor_Zora.Obj_Armor_Zora", "Mt_Angin", [C0])]


def setting(pid):
    return f"remake_color_{pid}"


SETTINGS = {setting(p["id"]): None for p in PARTS}  # every value is checked in problems()
SETTINGS[MODE] = MODES
DEFAULTS = {setting(p["id"]): FOLLOW if p["follow"] else ORIGINAL for p in PARTS}
DEFAULTS[MODE] = "picked"


def palette():
    import Colors  # vendor/ootr, on the path while the generator runs
    return Colors.tunic_colors


def choices(p):
    """[value, label] choices of a part's setting, for the app."""
    out = [[ORIGINAL, "Original"]]
    if p["follow"]:
        parent = OOTR[p["follow"]][1] if p["follow"] in OOTR else BY_ID[p["follow"]]["label"].split(": ")[-1]
        out = [[FOLLOW, f"Same as {parent}"]] + out
    return out + [[RANDOM, RANDOM], [ANY, ANY]] + [[n, n] for n in palette()]


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(int(v) for v in rgb[:3])


def accepts(pid, value):
    p = BY_ID[pid]
    if value in (ORIGINAL, RANDOM, ANY) or (value == FOLLOW and p["follow"]) or value in palette():
        return True
    return (isinstance(value, str) and len(value) == 7 and value[0] == "#"
            and all(ch in "0123456789abcdefABCDEF" for ch in value[1:]))


def problems(remake):
    out = []
    for p in PARTS:
        v = remake.get(setting(p["id"]), DEFAULTS[setting(p["id"])])
        if not accepts(p["id"], v):
            out.append(f"{setting(p['id'])} = {v!r}: takes Original, "
                       f"{'[Same as Parent], ' if p['follow'] else ''}Random Choice, Completely Random, a colour "
                       f"of OoTR's tunic list or #rrggbb")
    mode = remake.get(MODE, "picked")
    if mode not in MODES:
        out.append(f"{MODE} = {mode!r}: takes {', '.join(MODES)}")
    return out


# OOTRR's ids for OoTR's six in its color_parts map (the 46 others are our ids too)
OOTRR_PARENTS = {"kokiri": "kokiri_color", "goron": "goron_color", "zora": "zora_color",
                 "silver_gauntlets": "silver_gauntlets_color", "golden_gauntlets": "golden_gauntlets_color",
                 "mirror_shield": "mirror_shield_frame_color"}


def from_ootrr(picks):
    """Our settings for an OOTRR settings file's color_parts ({part: "original", "random" or "#rrggbb"}). Their
    "original" on a split part means it follows its parent, which is our "[Same as Parent]", and their "random" is any
    colour (Completely Random). OoTR's six only take its named colours (OoTR's settings check refuses anything else),
    so a #rrggbb on one of those is refused: pick a named one or colour the parts. Raises ValueError."""
    if not isinstance(picks, dict):
        raise ValueError(f"color_parts takes a map of part to colour, not {picks!r}")
    out = {}
    for pid, pick in picks.items():
        v = str(pick).strip().lower()
        same = v in ("", "original", "follow")
        if pid in OOTRR_PARENTS:
            name = OOTRR_PARENTS[pid]
            if not same and v != "random":
                raise ValueError(f"color_parts: {pid} = {pick!r}: OoTR's {OOTR[name][1]} setting ({name}) only takes "
                                 f"its named colours, Random Choice or Completely Random")
            out[name] = OOTR[name][0] if same else ANY
        elif pid in BY_ID:
            if not same and v != "random" and not (len(v) == 7 and v[0] == "#"
                                                   and all(c in "0123456789abcdef" for c in v[1:])):
                raise ValueError(f"color_parts: {pid} = {pick!r}: takes original, random or a #rrggbb colour")
            out[setting(pid)] = (FOLLOW if BY_ID[pid]["follow"] else ORIGINAL) if same else ANY if v == "random" else v
        else:
            raise ValueError(f"color_parts: there's no part named {pid!r}")
    return out


def _pick(value, rng):
    """('#rrggbb' or None, the option shown in the log)."""
    if value == ORIGINAL:
        return None, value
    if value == RANDOM:
        value = rng.choice(sorted(palette()))
    if value == ANY:
        return _hex([rng.randint(0, 255) for _ in range(3)]), ANY
    if value.startswith("#"):
        return value.lower(), value.lower()
    return _hex(palette()[value]), value


def _hsv(h, s, v):
    import colorsys
    return _hex([round(x * 255) for x in colorsys.hsv_to_rgb((h % 360) / 360, max(0.0, min(1.0, s)),
                                                              max(0.0, min(1.0, v)))])


def _mode_colour(mode, seed, key):
    """A part's colour in the random or shades mode, from its own generator."""
    if mode == "random":
        r = random.Random(f"cosmetics-part-random-{seed}-{key}")
        return _hsv(r.uniform(0, 360), r.uniform(0.35, 1.0), r.uniform(0.3, 1.0)), "random"
    base = random.Random(f"cosmetics-part-shades-{seed}")
    h, s, v = base.uniform(0, 360), base.uniform(0.55, 1.0), base.uniform(0.55, 1.0)
    r = random.Random(f"cosmetics-part-shades-{seed}-{key}")
    return _hsv(h + r.uniform(-8, 8), s * r.uniform(0.6, 1.15), v * r.uniform(0.55, 1.2)), "shade"


def resolve(remake, seed, ootr):
    """{OoTR colour setting or part id: ('#rrggbb' or None, option)}. `ootr` holds what cosmetics.py drew for OoTR's
    six settings and whether each was picked: {setting: (colour, option, picked)}."""
    mode = remake.get(MODE, "picked")
    out, picked = {}, {}
    for key, (colour, option, chosen) in ootr.items():
        if colour is None and not chosen and mode != "picked":
            colour, option = _mode_colour(mode, seed, key)
        out[key], picked[key] = (colour, option), chosen
    for p in PARTS:
        pid = p["id"]
        value = remake.get(setting(pid), DEFAULTS[setting(pid)])
        if value == FOLLOW:
            parent = p["follow"]
            out[pid] = (out[parent] if picked[parent] or mode == "picked" else _mode_colour(mode, seed, pid))
            picked[pid] = picked[parent]
        elif value == ORIGINAL:
            out[pid] = _mode_colour(mode, seed, pid) if mode != "picked" else (None, ORIGINAL)
            picked[pid] = False
        else:
            out[pid] = _pick(value, random.Random(f"cosmetics-part-{seed}-{pid}"))
            picked[pid] = True
    return out


def _tex(name):
    return f"Tex/{name}.bntx.zs"


def selection(p):
    T = _sibling("_cosmetics_tex")
    return T.part_name(*(p["band"] or (None, None)), p["look"], p["light"])


def texture_ops(p, colour, option):
    """The plan's "textures" ops of a (non-"via") part, and its new files and model renames."""
    note = f"{setting(p['id'])} {option}"
    ops, new_files, names = [], [], []
    for t in p["tex"]:
        op = {"file": _tex(t), "colour": colour, "ref": _tex(p["tex"][0]), "select": selection(p), "note": note}
        if p["copy"]:
            src, models = p["copy"]
            op.update({"from": _tex(src), "rename": [[src, t]], "ref": _tex(src)})
            new_files.append({"to": _tex(t), "from": _tex(src), "rename": [[src, t]],
                              "note": f"{setting(p['id'])}: Link's own {src}"})
            names += [{"file": f"Model/{m}.bfres.zs", "rename": [[src, t]]} for m in models]
        ops.append(op)
    whole = _sibling("_cosmetics_tex").part_name(None, None, "whole")
    ops += [{"file": _tex(t), "colour": colour, "ref": _tex(t), "select": whole, "note": note} for t in p["whole"]]
    return ops, new_files, names


def _lin(v):
    v = v / 255
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def _luma(c):
    return 0.2126 * max(c[0], 0.0) + 0.7152 * max(c[1], 0.0) + 0.0722 * max(c[2], 0.0)


def value_edits(fs, vals, colour, note):
    """{model file: [same-size "bytes" edits]} that give a part's material colour values the colour. The first value
    listed for a model takes it exactly (linear, as the values are) and the others keep their brightness against it,
    no channel going past 1 or the game's own brightest channel. Alpha stays."""
    A = _sibling("_appearance_bfres")
    target = [_lin(v) for v in _sibling("_cosmetics_tex").hex_rgb(colour)]
    by_model = {}
    for model, material, params in vals:
        by_model.setdefault(model, []).append((material, params))
    out = {}
    for model, mats in sorted(by_model.items()):
        rel = f"Model/{model}.bfres.zs"
        d = fs.read(rel)
        fmats = {}
        for m in A.materials(d):
            fmats.setdefault(m["material"], []).append(m["fmat"])
        found = []
        for material, params in mats:
            if len(fmats.get(material, [])) != 1:
                raise ValueError(f"{note}: {model} has {len(fmats.get(material, []))} materials {material}, not one")
            fmat = fmats[material][0]
            ps = A.params(fs, d, fmat)
            base = struct.unpack_from("<Q", d, fmat + 0x58)[0]
            for name in params:
                if name not in ps or ps[name][1] != 15:
                    raise ValueError(f"{note}: {model} {material} has no colour {name}")
                found.append(base + ps[name][0])
        now = [struct.unpack_from("<3f", d, o) for o in found]
        lead = _luma(now[0])
        edits = []
        for o, v in zip(found, now):
            k = _luma(v) / lead if lead > 0 else 1.0
            cap = max(1.0, *v)
            new = struct.pack("<3f", *(min(cap, t * k) for t in target))
            edits.append({"offset": o, "expect": d[o:o + 12].hex(), "bytes": new.hex()})
        out[rel] = edits
    return out


def romfs_fs():
    import romtools
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    return romtools.Romfs(os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs(), os.path.join(here, "original"))

"""The code patch behind the file-select save card's background: it follows which Spiritual Stones and Medallions
you have, not how many.

How the card is set up (main = 0x80020000 + offset in image.bin, Longshot v3.2.0): a loop (LOOP) goes over its 9
icons, Pa_ImportantIcon_00..08, which are the 3 stones and then the 6 medallions (Item_Stone_Forest, _Fire, _Water,
Item_Medal_Light, _Forest, _Fire, _Water, _Spirit, _Shadow). It asks the save whether you have each one, shows or
hides its icon (HAVE / NOT_HAVE) and adds 1 to w21 for each you have. After the loop (STATE) the card's
ImportantState animation goes to frame 0 with none, 1 with 1 to 3 and 2 with 4 or more. That picks the picture behind
the icons (P_ImportantBg_00: DataFileImportantStateBase _00 or _01). It only works in the game's own order, where
every stone comes before any medallion: a seed that gives you a medallion first gets the stones-only picture.

The patch records a bit per icon instead (bit n for icon n), so w21 is 8 or more exactly when you have a medallion,
and STATE compares with 8 instead of 4. Frame 2 means "any medallion", frame 1 "stones only", so the card looks the way
the game has it at every point of the game's own order. It's the loop's last 10 words rearranged (the same calls,
the same order) and one word after it, so nothing new goes in the padding after main's code (all of it is taken:
the gear wheel's code, the map logic's memory, unequip's code).

It only comes with code the seed's own mod carries anyway, the map tracker's (add_to). The gear wheels' and
unequip's code go in mods of their own on Longshot 4.0 (install.CODE_MODS), and a seed shouldn't start asking for
your yes to its code just for the card."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))
import a64  # noqa: E402

MAIN_BUILD_ID = "e0f3ccfaf50065ae4ea01eb5aeb13b1a45da3348"
IMAGE_BASE, MAIN_BASE = 0x80000000, 0x80020000
PATCH_FILE = "rando_of_time_file_card.pchtxt"
LOOP = 0x833EDA4C       # the loop's first word (icon x22: its pane, its name, has it)
SITE = 0x833EDAB4       # after "ldr x0, [pane + 0x38]": w9 = have it (0 / 1), x22 = the icon
LOOP_END = 0x833EDADC   # the loop's last word + 4
STATE = 0x833EDADC      # cmp w21, #4: frame 2 from here, frame 1 below, 0 with none
HAVE, NOT_HAVE = 0x802F0F00, 0x802F0FE0


def _program(ours):
    """The words from SITE to LOOP_END, the game's (ours False) or the patch's."""
    p = a64.Program(SITE)
    if ours:
        p.op("lslv", "w10", "w9", "w22")    # have it << the icon
        p.op("orr", "w21", "w21", "w10")    # into the icons you have
    p.op("cmp", "w9", 1)
    p.op("b.ne", "not_have")
    p.op("bl", HAVE)
    p.op("b", "next")
    p.label("not_have")
    p.op("bl", NOT_HAVE)
    p.label("next")
    if not ours:
        p.op("ldrb", "w8", "sp", 0x48)      # have it, again
        p.op("add", "x22", "x22", 1)
        p.op("add", "w21", "w21", "w8")     # counted
    else:
        p.op("add", "x22", "x22", 1)
    p.op("cmp", "x22", 9)
    p.op("b.ne", LOOP)
    words = p.assemble()
    if words[-1][0] + 4 != LOOP_END:
        raise a64.AsmError("the card's loop doesn't keep its length")
    return words


def _vanilla_words():
    return dict(_program(False) + [(STATE, a64.encode("cmp", ["w21", 4]))])


def writes():
    """[(address, new word)] of the whole patch."""
    return _program(True) + [(STATE, a64.encode("cmp", ["w21", 8]))]


def check(image_path):
    """Problems ([] when the patch fits this game): the loop's words as expected, or ours (a game Longshot built with
    this patch before)."""
    if not os.path.exists(image_path):
        return [f"{image_path}: missing (build the game once in Longshot first)"]
    with open(image_path, "rb") as f:
        def word(a):
            f.seek(a - IMAGE_BASE)
            return struct.unpack("<I", f.read(4))[0]
        have = {a: word(a) for a in _vanilla_words()}
    if have == dict(writes()):
        return []
    return [f"main+{a - MAIN_BASE:X}: {w:08X}, expected {want:08X} (another game build?)"
            for a, want in sorted(_vanilla_words().items()) for w in [have[a]] if w != want]


def pchtxt():
    """The IPSwitch text Longshot's Builder reads (offsets into main, offset_shift 0x100 cancels the NSO header)."""
    lines = [f"@nsobid-{MAIN_BUILD_ID}", "@flag offset_shift 0x100", "",
             "// Rando of Time: the file-select card's background follows which stones and medallions you have. Made "
             "by tools/rando/parity/_file_card_code.py.", "@enabled"]
    run, start = b"", None
    for a, w in sorted(writes()) + [(None, 0)]:
        if run and (a is None or a != start + len(run)):
            lines.append(f"{start - MAIN_BASE:08X} {run.hex().upper()}")
            run, start = b"", None
        if a is not None:
            start = a if start is None else start
            run += struct.pack("<I", w)
    lines += ["@stop", ""]
    return "\n".join(lines)


def check_here():
    """check() on this PC's Longshot game when there is one, else []."""
    try:
        import romtools
        romfs = romtools.longshot_romfs()
    except Exception:  # noqa: BLE001
        return []
    import longshot_game
    path = longshot_game.image_of(romfs) if romfs else ""
    return check(path) if path and os.path.exists(path) else []


def add_to(plan):
    """Adds the card's code patch, and its read-back, to a plan whose seed carries code of its own already."""
    import install
    exefs = plan.get("exefs") or []
    if all(e["file"] in install.CODE_MODS for e in exefs) or any(e["file"] == PATCH_FILE for e in exefs):
        return
    bad = check_here()
    if bad:
        raise RuntimeError("file-select card: the code patch doesn't fit this game: " + "; ".join(bad[:3]))
    plan["exefs"] = exefs + [{"file": PATCH_FILE, "text": pchtxt()}]
    plan["_verify_plugins"] = sorted(set(plan.get("_verify_plugins") or []) | {"_file_card_code"})


def verify(patch, plan=None, romfs=None):
    """[problem]: the code patch is beside the built patch, as this module makes it."""
    exe = os.path.join(os.path.dirname(os.path.abspath(patch)), "exefs", PATCH_FILE)
    if not os.path.exists(exe):
        return [f"exefs/{PATCH_FILE}: not beside the patch"]
    if open(exe, encoding="utf-8").read() != pchtxt():
        return [f"exefs/{PATCH_FILE}: not the code patch this build makes"]
    return []

"""Longshot's button icons in a seed that brings its own copy of the UI's common files.

Longshot shows the buttons of the pad you play with: it rewrites bits of the UI's common textures (the ocarina
buttons, the A B X Y letters, the controller guide) and moves the Talk ring's A B X Y to where those buttons sit on
your pad. It does that from files it builds in its prompts folder. But it leaves a file alone when a mod brings its
own copy (3.2.0 and 4.0 alike), and the in-game map tracker and the HUD colours bring their own
UI/Layout2Archive/Common...bntx and .blarc. So with those on, the game showed the Switch's buttons. Here the install
does to the seed's copies what Longshot does to the game's, for the pad and bindings you last played with.

What Longshot 3.2.0's files hold (read from them, and checked: this rebuilds Longshot's own patched texture file,
which it keeps in cache/prompts, byte for byte, with the 2488 runs its log names):
- prompts/<pad>/textures.bin: "HPTX", a u32 group count, then each group: a u32 key, a u32 run count, and runs of
  (u32 offset, u32 length, bytes). The offsets are in the unpacked Common...bntx. The key is
  (pad button << 8) | Switch button, Switch buttons numbered like longshot_options.ini's pad_<button> list below
  (0 A, 1 B ... 11 Minus) and 255 for the runs every binding gets. A group goes in when that Switch button is bound
  to that pad button (pad_<button> in longshot_options.ini, SDL's numbering).
- prompts/ring.bin: "HPRG", the same layout, offsets in the unpacked Common...blarc. The key is
  (spot << 16) | (button << 8) | ring icon: every ring icon holds a position for each of A B X Y, and button v's
  group for spot u writes the position of spot u (east, south, north, west, the Switch's own A B X Y spots).
- prompts/<pad>/hint.bin: "HPHN", a width per pad button and the ocarina hint's icon positions. With every bound
  button's width 0 (all of them on the pads Longshot ships, with the face and shoulder buttons) it's "as is". We
  don't redo the other case on 3.2.0: the hint keeps the game's spacing there, and the install says so.
Longshot's prompts folder has to be made from this game's files (its .prompt_key lists their sizes and hashes),
and prompts/Common.bntx and Common.blarc are its unpacked copies of the game's, which we read the original bytes from.

Longshot 4.0 (Longshot4 below) keeps them in the game folder's data/prompts, in the same three kinds of files:
- <face>/textures.bin: each group's key is now a u8 Switch button (255: always), a u8 pad input and u16 flags. Flag 1
  is a note the way the Switch 2 plays it (left out when the Ocarina controls row is N64 / GameCube), flag 2 a note
  the way that row plays it (only then). There are 16 Switch buttons now, the d-pad's four after Minus, and the
  keyboard has a face of its own, whose groups are picked by the first key bound to each button.
- ring.bin as on 3.2.0. Where A B X Y go: each one where its pad input sits among the face buttons, else its own
  place if that's free, else the first free one (the keyboard keeps the Switch's places).
- <face>/hint.bin: "HPHN", u32 pad inputs (the keyboard's: key codes), an f32 extra width each, u32 panes, then each
  pane: u32 offset, u8 slot, 3 bytes, f32 x. The hint's icons are L R Y X A's in that order: each one moves left by the
  extra widths of the ones after it (A stays), slot 5 (the text) with the first one. Done here too.
- Common.bntx.base and Common.blarc.base: "HPBS", u32 version 1, u64 the game's file's size unpacked, u32 samples,
  u64 each, u32 runs, then each run: u32 offset, u32 length, the game's bytes there (under every byte any face's runs
  write). The game's file must have that size and those bytes, or the folder is from another game.
The face is the Button prompts row's, and Auto's is the one the newest game log names (any of the launcher's builds:
a new profile's has none yet); the controls are the profile's
pad_<button> and key_<button> lines. All of it from the profile's settings/settings.toml: a setting under its mod's
table (or any table), a choice by its label's name ("PlayStation 5" is playstation-5: a number there counts as no
choice), the controls under [lines]. A settings.ini beside it (numbers) only counts while there's no settings.toml.

A run only goes in where the seed's copy still has the game's bytes (the textures by name, the layouts by their
place in the archive), so it never lands on anything the seed changed.
"""
import bisect
import glob
import hashlib
import json
import os
import re
import struct

BNTX = "UI/Layout2Archive/Common.Product.100.Nin_Ounce_NVN2.bntx.zs"
BLARC = "UI/Layout2Archive/Common.Product.100.Nin_Ounce_NVN2.blarc.zs"
SLOTS = ("a", "b", "x", "y", "ls", "rs", "l", "r", "zl", "zr", "plus", "minus")  # Switch button k is pad_<SLOTS[k]>
ALWAYS = 255
SPOT = {1: 0, 0: 1, 3: 2, 2: 3}  # SDL's east, south, north, west -> the ring's spots (where A B X Y sit on a Switch)
PAD_LINE = re.compile(r"\] prompts: (\w+) icons, \d+ buttons")
LEVEL = 3  # these two get packed at every install, so fast (the game unpacks any level alike)

# Longshot 4.0
FACES = ("switch", "xbox", "ps4", "ps5", "steamdeck", "keyboard")  # the Button prompts row's choices after Auto
BUTTON_PROMPTS = ("Auto", "Switch", "Xbox", "PlayStation 4", "PlayStation 5", "Steam Deck", "Keyboard")
OCARINA_CONTROLS = ("Switch 2", "N64 / GameCube")
BUTTONS = SLOTS + ("left", "up", "right", "down")  # its Switch buttons, by number
PAD_DEFAULT = (1, 0, 3, 2, 7, 8, 9, 10, 15, 16, 6, 4, 13, 11, 14, 12)  # each one's pad input with no line for it
KEY_DEFAULT = (0x45, 0x10, 0x20, 0x01, 0x11, 0x43, 0x51, 0x52, 0x5A, 0x58, 0x09, 0x4D, 0x31, 0x32, 0x33, 0x34)  # keys
PAD_INPUTS = 21  # the pad inputs a button can be bound to (south, east, west, north, back ...)
OF_PAD = {0: 1, 1: 0, 2: 3, 3: 2}  # pad south, east, west, north -> the ring's places (east 0, south 1, north 2, west 3)
HINT_NOTES = (6, 7, 3, 2, 0)  # the ocarina hint's icons in its order: L R Y X A
NOTE_SWITCH2, NOTE_N64 = 1, 2  # textures.bin flags


def _groups(raw, magic):
    if raw[:4] != magic:
        raise ValueError(f"not {magic.decode()}")
    count, pos, out = struct.unpack_from("<I", raw, 4)[0], 8, []  # a key can come more than once
    for _ in range(count):
        key, n = struct.unpack_from("<II", raw, pos)
        pos += 8
        runs = []
        for _ in range(n):
            off, ln = struct.unpack_from("<II", raw, pos)
            runs.append((off, raw[pos + 8:pos + 8 + ln]))
            pos += 8 + ln
        out.append((key, runs))
    if pos != len(raw):
        raise ValueError(f"{magic.decode()}: {len(raw) - pos} bytes after the last group")
    return out


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def _textures(read):
    """{name: (data offset, size)} of a BNTX, read(offset, n) giving its bytes."""
    head = read(0, 0x40)
    if head[:4] != b"BNTX":
        raise ValueError("not BNTX")
    count, infos = struct.unpack_from("<IQ", head, 0x24)
    ptrs = read(infos, 8 * count)
    out = {}
    for i in range(count):
        b = struct.unpack_from("<Q", ptrs, 8 * i)[0]
        brti = read(b, 0x78)
        size = struct.unpack_from("<I", brti, 0x50)[0]
        name_off, mips = struct.unpack_from("<Q", brti, 0x60)[0], struct.unpack_from("<Q", brti, 0x70)[0]
        nl = struct.unpack_from("<H", read(name_off, 2))[0]
        name = read(name_off + 2, nl).decode()
        out[name] = (struct.unpack_from("<Q", read(mips, 8))[0], size)
    return out


def _sarc_nodes(data):
    """[(name hash, start, end)] of a SARC in node order, offsets in the file (every copy of a name kept)."""
    hdr, bom = struct.unpack_from("<HH", data, 4)
    if data[:4] != b"SARC" or bom != 0xFEFF:
        raise ValueError("not a little-endian SARC")
    data_off = struct.unpack_from("<I", data, 0x0C)[0]
    sfat, count = struct.unpack_from("<HH", data, hdr + 4)
    nodes = []
    for i in range(count):
        h, _attr, s, e = struct.unpack_from("<IIII", data, hdr + sfat + 16 * i)
        nodes.append((h, data_off + s, data_off + e))
    return nodes


def _texture_where(orig, data):
    """where(offset, length): a run's place in the seed's textures (data), by the game's texture it falls in (orig
    reads the game's file), None when that texture isn't in the seed's file at the same size."""
    vt = sorted((off, off + size, name) for name, (off, size) in _textures(orig).items())
    starts = [t[0] for t in vt]
    ours = _textures(lambda off, n: bytes(data[off:off + n]))

    def where(off, n):
        k = bisect.bisect_right(starts, off) - 1
        if k < 0 or off + n > vt[k][1] or vt[k][2] not in ours or ours[vt[k][2]][1] != vt[k][1] - vt[k][0]:
            return None
        return ours[vt[k][2]][0] + off - vt[k][0]
    return where


def _layout_where(orig, data):
    """where(offset, length): a run's place in the seed's layouts (data), by the game's archive file it falls in (the
    same place in the archive and name hash), None when it isn't there or is shorter."""
    head = orig(0, 0x20)
    data_off = struct.unpack_from("<I", head, 0x0C)[0]
    vn = _sarc_nodes(orig(0, data_off))
    on = _sarc_nodes(bytes(data[:struct.unpack_from("<I", data, 0x0C)[0]]))
    starts = [s for _h, s, _e in vn]

    def where(off, n):
        k = bisect.bisect_right(starts, off) - 1
        if k < 0 or k >= len(on) or off + n > vn[k][2] or on[k][0] != vn[k][0] \
                or on[k][2] - on[k][1] < off + n - vn[k][1]:
            return None
        return on[k][1] + off - vn[k][1]
    return where


def _apply(data, runs, where, orig, raw, zs):
    """Writes the runs into data (unpacked) where where(offset, length) finds their spot and the seed still has the
    game's bytes there, all checked before any is written (Longshot's runs overlap, the later one wins like in its
    own writes). (packed bytes, runs written, runs left) or None when none went in."""
    todo, left = [], 0
    for off, b in runs:
        at = where(off, len(b))
        if at is None or bytes(data[at:at + len(b)]) != orig(off, len(b)):
            left += 1
        else:
            todo.append((at, b))
    for at, b in todo:
        data[at:at + len(b)] = b
    if not todo:
        return None
    return zs.compress(bytes(data), zs.dict_id(raw), level=LEVEL), len(todo), left


class Longshot:
    """What Longshot's build folder says about the button icons: the pad, the bindings, its prompts files."""

    def __init__(self, romfs):
        self.build = os.path.dirname(os.path.abspath(romfs))
        self.romfs = romfs
        self.prompts = os.path.join(self.build, "prompts")
        self.problem = None
        self.pad = self.bind = None
        import longshot_game
        if longshot_game.of_romfs(romfs):  # 4.0's are read by Longshot4, from its game folder
            self.problem = "Longshot 4.0's button icon files are in its game folder"
            return
        try:
            key = json.load(open(os.path.join(self.prompts, ".prompt_key"), encoding="utf-8"))
            made = key["inputs"]["game assets"]
        except (OSError, ValueError, KeyError, TypeError):
            self.problem = "no prompts folder from Longshot 3.2 or later"
            return
        for rel in (BNTX, BLARC):
            p = os.path.join(romfs, rel)
            size, sha = (made.get(rel) or [None, None])[:2]
            if not os.path.exists(p) or os.path.getsize(p) != size or _sha(p) != sha:
                self.problem = f"Longshot's prompts folder isn't made from this game's {os.path.basename(rel)}"
                return
        self.pad = self._pad()
        self.bind = self._bindings()
        if not self.pad:
            self.problem = "no Longshot log names the pad you play with yet"
        elif self.bind is None:
            self.problem = "longshot_options.ini has no button bindings"

    def _pad(self):
        return _logged_pad(glob.glob(os.path.join(self.build, "logs", "*.txt")))

    def _bindings(self):
        try:
            ini = dict(l.strip().split("=", 1) for l in open(os.path.join(self.build, "longshot_options.ini"),
                                                              encoding="utf-8", errors="replace") if "=" in l)
            return {k: int(ini["pad_" + n]) for k, n in enumerate(SLOTS)}
        except (OSError, KeyError, ValueError):
            return None

    def _original(self, name, zs, rel):
        """A reader over the game's unpacked file: Longshot's copy in prompts, else the RomFS one unpacked."""
        p = os.path.join(self.prompts, name)
        if os.path.exists(p):
            f = open(p, "rb")

            def read(off, n):
                f.seek(off)
                return f.read(n)
            return read
        data = zs.decompress(open(os.path.join(self.romfs, rel), "rb").read())
        return lambda off, n: data[off:off + n]

    def textures(self, raw, zs):
        """(the seed's Common...bntx.zs with the pad's buttons, runs written, runs left) or None when nothing to do."""
        p = os.path.join(self.prompts, self.pad, "textures.bin")
        if not os.path.exists(p):  # the keyboard: Longshot leaves the textures as they are too
            return None
        groups = _groups(open(p, "rb").read(), b"HPTX")
        runs = [r for key, rs in groups for r in rs
                if (key & 0xFF) == ALWAYS or self.bind.get(key & 0xFF) == key >> 8]
        orig = self._original("Common.bntx", zs, BNTX)
        data = bytearray(zs.decompress(raw))
        return _apply(data, runs, _texture_where(orig, data), orig, raw, zs)

    def spots(self):
        """Where A B X Y sit on the pad (the ring's spots), or None when a face button is bound off the four."""
        got = [SPOT.get(self.bind.get(k)) for k in range(4)]
        return got if None not in got and sorted(got) == [0, 1, 2, 3] else None

    def ring(self, raw, zs):
        """(the seed's Common...blarc.zs with the Talk ring moved, runs written, runs left) or None."""
        spots = self.spots()
        if self.pad == "keyboard" or spots in (None, [0, 1, 2, 3]):  # keys, or the Switch's own places
            return None
        groups = _groups(open(os.path.join(self.prompts, "ring.bin"), "rb").read(), b"HPRG")
        runs = [r for key, rs in groups for r in rs if spots[(key >> 8) & 0xFF] == key >> 16]
        read = self._original("Common.blarc", zs, BLARC)
        data = bytearray(zs.decompress(raw))
        return _apply(data, runs, _layout_where(read, data), read, raw, zs)

    def hint_as_is(self):
        """True when the ocarina hint needs no moving for these bindings (every bound button's width is 0)."""
        try:
            raw = open(os.path.join(self.prompts, self.pad, "hint.bin"), "rb").read()
            n = struct.unpack_from("<I", raw, 4)[0]
            widths = struct.unpack_from(f"<{n}f", raw, 8)
        except (OSError, struct.error):
            return True
        if self.pad == "keyboard":
            return all(w == 0 for w in widths)
        return all(widths[v] == 0 for v in self.bind.values() if 0 <= v < n)


def _logged_pad(logs):
    """The pad the newest of these Longshot logs says the game drew icons for, else None."""
    for p in sorted(logs, key=os.path.getmtime, reverse=True):
        try:
            found = PAD_LINE.findall(open(p, encoding="utf-8", errors="replace").read())
        except OSError:
            continue
        if found:
            return found[-1]
    return None


def _atoi(text):
    """(the number text starts with, whether it starts with digits), like Longshot reads its lines."""
    m = re.match(r"\s*([+-]?)(\d*)", text)
    return (-1 if m.group(1) == "-" else 1) * int(m.group(2) or 0), bool(m.group(2))


def _choice_name(label):
    """A choice's label as Longshot 4.0's settings file names it: lower case, each run of other characters one -."""
    out = ""
    for c in label:
        if c.isalnum():
            out += c.lower()
        elif out and not out.endswith("-"):
            out += "-"
    return out.rstrip("-")


def _settings(profile):
    """A Longshot 4.0 profile's settings, {name: value}, and whether they're from settings.toml (else an older
    settings.ini, all text). In settings.toml the mods' tables come before [lines]."""
    toml = os.path.join(profile, "settings", "settings.toml")
    if os.path.exists(toml):
        import tomllib
        try:
            with open(toml, "rb") as f:
                doc = tomllib.load(f)
        except (OSError, ValueError):
            doc = {}
        flat = {}
        for name, table in sorted(doc.items(), key=lambda kv: kv[0] == "lines"):
            if isinstance(table, dict):
                for k, v in table.items():
                    flat.setdefault(k, v)
        return flat, True
    for p in (os.path.join(profile, "settings", "settings.ini"), os.path.join(profile, "settings.ini")):
        try:
            return dict(l.strip().split("=", 1) for l in open(p, encoding="utf-8", errors="replace") if "=" in l), False
        except OSError:
            continue
    return {}, False


def _choice(value, labels, toml):
    """A choice setting's index, 0 (its default) when it has none: settings.toml names it, settings.ini numbers it."""
    if value is None:
        return 0
    if toml:
        names = [_choice_name(l) for l in labels]
        return names.index(_choice_name(value)) if isinstance(value, str) and _choice_name(value) in names else 0
    n = _atoi(str(value))[0]
    return n if 0 <= n < len(labels) else 0


def _base(raw):
    """A Longshot 4.0 .base file: (the game's file's size unpacked, [(offset, the game's bytes there)])."""
    if raw[:4] != b"HPBS" or struct.unpack_from("<I", raw, 4)[0] != 1:
        raise ValueError("not a version 1 HPBS")
    size, samples = struct.unpack_from("<QI", raw, 8)
    pos = 20 + 8 * samples
    count = struct.unpack_from("<I", raw, pos)[0]
    pos += 4
    runs = []
    for _ in range(count):
        off, ln = struct.unpack_from("<II", raw, pos)
        runs.append((off, raw[pos + 8:pos + 8 + ln]))
        pos += 8 + ln
    if pos != len(raw):
        raise ValueError(f"HPBS: {len(raw) - pos} bytes after the last run")
    return size, runs


def _f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


class NotThisGame(Exception):
    """Longshot's button icon files were made from another game than the one the seed is for."""


class Longshot4:
    """Longshot 4.0's button icons for the profile the seed goes in: the face, the controls, data/prompts."""

    def __init__(self, game, romfs):
        self.romfs = romfs
        self.prompts = os.path.join(game.build, "data", "prompts") if game.build else ""
        self.problem = None
        self.pad = self.bind = self.keys = None
        self.n64 = False
        if not os.path.isfile(os.path.join(self.prompts, "Common.bntx.base")):
            self.problem = "Longshot's game folder has no button icon files"
            return
        lines, toml = _settings(game.profile)
        choice = _choice(lines.get("button_prompts"), BUTTON_PROMPTS, toml)
        if choice:
            self.pad = FACES[choice - 1]
        else:  # Auto: the controller the game found at its last start, in any profile (a new one has no log yet)
            self.pad = _logged_pad(glob.glob(os.path.join(game.home, "versions", "*", "builds", "*", "diagnostics",
                                                          "logs", "longshot_log*.txt")))
        if not self.pad:
            self.problem = "no Longshot log names the pad you play with yet"
            return
        if self.pad not in FACES or not os.path.isdir(os.path.join(self.prompts, self.pad)):
            self.problem = f"Longshot has no button icons for a {self.pad} pad"
            return
        self.bind, self.keys = [], []
        for k, name in enumerate(BUTTONS):
            pad = lines.get("pad_" + name)
            if pad is None:
                self.bind.append(PAD_DEFAULT[k])
            else:
                n, digits = _atoi(str(pad).split(",")[0])
                self.bind.append(n if digits and 0 <= n < PAD_INPUTS else -1)
            key = lines.get("key_" + name)
            if key is None:
                self.keys.append(KEY_DEFAULT[k])
            else:
                first, _, second = str(key).partition(",")
                pair = [n if 0 <= n <= 255 else 0 for n in (_atoi(first)[0], _atoi(second)[0] if second else 0)]
                self.keys.append(pair[0] or pair[1])
        self.n64 = _choice(lines.get("ocarina_controls"), OCARINA_CONTROLS, toml) == 1

    def _game_file(self, rel, name, zs):
        """The game's file unpacked, checked against Longshot's .base of it."""
        path = os.path.join(self.romfs, rel)
        if not os.path.exists(path):
            import longshot_game
            longshot_game.fetch(self.romfs, rel)
        data = zs.decompress(open(path, "rb").read())
        size, runs = _base(open(os.path.join(self.prompts, name + ".base"), "rb").read())
        if size != len(data) or any(data[off:off + len(b)] != b for off, b in runs):
            raise NotThisGame(f"Longshot's button icon files aren't made from this game's {name}")
        return data

    def texture_runs(self, raw):
        """The runs of a face's textures.bin these controls and the Ocarina controls row choose, in the file's order."""
        keyboard = self.pad == "keyboard"
        bind = self.keys if keyboard else self.bind
        runs = []
        for key, rs in _groups(raw, b"HPTX"):
            sw, got, flags = key & 0xFF, (key >> 8) & 0xFF, key >> 16
            row = (not self.n64) if flags & NOTE_SWITCH2 else self.n64 if flags & NOTE_N64 else True
            if row and (sw == ALWAYS or (sw < len(BUTTONS) and bind[sw] == got)):
                runs += rs
        return runs

    def textures(self, raw, zs):
        p = os.path.join(self.prompts, self.pad, "textures.bin")
        if not os.path.exists(p):  # a build that only made the keyboard's font: the game's textures
            return None
        runs = self.texture_runs(open(p, "rb").read())
        game = self._game_file(BNTX, "Common.bntx", zs)
        orig = lambda off, n: game[off:off + n]  # noqa: E731
        data = bytearray(zs.decompress(raw))
        return _apply(data, runs, _texture_where(orig, data), orig, raw, zs)

    def places(self):
        """Where A B X Y go on the Talk ring (0 east, 1 south, 2 north, 3 west)."""
        place, taken = [-1] * 4, set()
        for s in range(4):
            p = -1 if self.pad == "keyboard" else OF_PAD.get(self.bind[s], -1)
            if p >= 0 and p not in taken:
                place[s] = p
                taken.add(p)
        for s in range(4):
            if place[s] < 0:
                p = s if s not in taken else min(set(range(4)) - taken)
                place[s] = p
                taken.add(p)
        return place

    def hint_runs(self):
        """The ocarina hint's panes moved for wide icons: [(offset, the f32 x)], [] when it stays as it is."""
        try:
            raw = open(os.path.join(self.prompts, self.pad, "hint.bin"), "rb").read()
            n = struct.unpack_from("<I", raw, 4)[0]
            widths = struct.unpack_from(f"<{n}f", raw, 8)
            count = struct.unpack_from("<I", raw, 8 + 4 * n)[0]
        except (OSError, struct.error):
            return []
        if raw[:4] != b"HPHN" or len(raw) < 12 + 4 * n + 12 * count:
            return []
        bind = self.keys if self.pad == "keyboard" else self.bind
        extra = [widths[bind[b]] if 0 <= bind[b] < n else 0.0 for b in HINT_NOTES]
        shift = [0.0] * 6
        for i in range(3, -1, -1):
            shift[i] = _f32(shift[i + 1] - extra[i])
        shift[5] = shift[0]
        if shift[0] == 0:
            return []
        at = 8 + 4 * n
        runs = []
        for k in range(count):
            off, slot = struct.unpack_from("<IB", raw, at + 4 + 12 * k)
            x = struct.unpack_from("<f", raw, at + 4 + 12 * k + 8)[0]
            runs.append((off, struct.pack("<f", _f32(x + shift[slot if slot < 6 else 5]))))
        return runs

    def layouts(self, raw, zs):
        """(the seed's Common...blarc.zs with the Talk ring and the ocarina hint for this pad, runs written, runs left)
        or None. hint: whether the hint moved."""
        place = self.places()
        runs = []
        if place != [0, 1, 2, 3]:
            for key, rs in _groups(open(os.path.join(self.prompts, "ring.bin"), "rb").read(), b"HPRG"):
                placed, spot = (key >> 8) & 0xFF, (key >> 16) & 0xFF
                if placed < 4 and place[placed] == spot:
                    runs += rs
        hint = self.hint_runs()
        if not runs and not hint:
            return None
        game = self._game_file(BLARC, "Common.blarc", zs)
        orig = lambda off, n: game[off:off + n]  # noqa: E731
        data = bytearray(zs.decompress(raw))
        return _apply(data, runs + hint, _layout_where(orig, data), orig, raw, zs)


def bake(romfs, files, zs, game=None):
    """{rel: new bytes} for the seed's copies of the UI's common files, and the lines to print. files: {rel: bytes}
    holding BNTX and/or BLARC as the mod will get them. game: Longshot 4.0's (tools/longshot_game.py) for its seeds."""
    if BNTX not in files and BLARC not in files:
        return {}, [], None
    if game is None:
        import longshot_game
        game = longshot_game.of_romfs(romfs)
    if game:
        return _bake4(Longshot4(game, romfs), files, zs)
    ls = Longshot(romfs)
    if ls.problem:
        return {}, [f"  button icons: the Switch's ({ls.problem}; Longshot only draws your pad's on the game's own "
                    f"copies of the UI files this seed changes)"], None
    out, lines, info = {}, [], {"pad": ls.pad, "bindings": ls.bind}
    if BNTX in files:
        got = ls.textures(files[BNTX], zs)
        if got:
            out[BNTX], info["texture_runs"], left = got
            if left:
                info["texture_runs_left"] = left
    if BLARC in files:
        got = ls.ring(files[BLARC], zs)
        if got:
            out[BLARC], info["ring_runs"], left = got
            if left:
                info["ring_runs_left"] = left
    lines.append(f"  button icons: your {ls.pad} pad's, with your Longshot buttons, as Longshot would draw them "
                 f"(set now: after you change controller or buttons, make the seed again with Load settings)")
    if BLARC in files and not ls.hint_as_is():
        lines.append("  the ocarina hint keeps the game's spacing between its buttons (Longshot widens it for some "
                     "of your buttons, which the seed's copy of the layouts can't follow)")
    if info.get("texture_runs_left") or info.get("ring_runs_left"):
        lines.append(f"  {info.get('texture_runs_left', 0) + info.get('ring_runs_left', 0)} of Longshot's button "
                     f"bits fall on things the seed changed, so those stay as the seed has them")
    return out, lines, info


def _bake4(ls, files, zs):
    if ls.problem:
        return {}, [f"  button icons: the Switch's ({ls.problem}; Longshot only draws your pad's on the game's own "
                    f"copies of the UI files this seed changes)"], None
    what = "keys" if ls.pad == "keyboard" else f"{ls.pad} pad's buttons"
    out, info = {}, {"pad": ls.pad, "bindings": ls.keys if ls.pad == "keyboard" else ls.bind, "longshot": 4}
    if ls.n64:
        info["ocarina"] = "n64"
    try:
        if BNTX in files:
            got = ls.textures(files[BNTX], zs)
            if got:
                out[BNTX], info["texture_runs"], left = got
                if left:
                    info["texture_runs_left"] = left
        if BLARC in files:
            got = ls.layouts(files[BLARC], zs)
            if got:
                out[BLARC], info["layout_runs"], left = got
                if left:
                    info["layout_runs_left"] = left
    except NotThisGame as e:
        return {}, [f"  button icons: the Switch's ({e}; play the game once in Longshot so it makes them again)"], None
    lines = [f"  button icons: your {what}, with your Longshot controls, as Longshot would draw them (set now: after "
             f"you change controller or controls, make the seed again with Load settings)"]
    if info.get("texture_runs_left") or info.get("layout_runs_left"):
        lines.append(f"  {info.get('texture_runs_left', 0) + info.get('layout_runs_left', 0)} of Longshot's button "
                     f"bits fall on things the seed changed, so those stay as the seed has them")
    return out, lines, info

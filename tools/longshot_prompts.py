"""Longshot's button icons in a seed that brings its own copy of the UI's common files.

Longshot (3.2.0) shows the buttons of the pad you play with: it rewrites bits of the UI's common textures (the
ocarina buttons, the A B X Y letters, the controller guide) and moves the Talk ring's A B X Y to where those buttons
sit on your pad. It does that in memory, from files it builds in its prompts folder. But it leaves a file alone when
a mod brings its own copy, and the in-game map tracker and the HUD colours bring their own
UI/Layout2Archive/Common...bntx and .blarc. So with those on, the game showed the Switch's buttons. Here the install
does to the seed's copies what Longshot does to the game's, for the pad and bindings you last played with.

What Longshot's files hold (read from them, and checked: this rebuilds Longshot's own patched texture file, which it
keeps in cache/prompts, byte for byte, with the 2488 runs its log names):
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
  don't redo the other case: the hint keeps the game's spacing there, and the install says so.
Longshot's prompts folder has to be made from this game's files (its .prompt_key lists their sizes and hashes),
and prompts/Common.bntx and Common.blarc are its unpacked copies of the game's, which we read the original bytes from.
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
        if longshot_game.of_romfs(romfs):  # its textures.bin keys have a new part we don't know the meaning of
            self.problem = "Longshot 4.0's button icon files are in a new form the randomizer can't read yet"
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
        logs = sorted(glob.glob(os.path.join(self.build, "logs", "*.txt")), key=os.path.getmtime, reverse=True)
        for p in logs:
            try:
                found = PAD_LINE.findall(open(p, encoding="utf-8", errors="replace").read())
            except OSError:
                continue
            if found:
                return found[-1]
        return None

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
        vt = sorted((off, off + size, name) for name, (off, size) in _textures(orig).items())
        starts = [t[0] for t in vt]
        data = bytearray(zs.decompress(raw))
        ours = _textures(lambda off, n: bytes(data[off:off + n]))

        def where(off, n):
            k = bisect.bisect_right(starts, off) - 1
            if k < 0 or off + n > vt[k][1] or vt[k][2] not in ours or ours[vt[k][2]][1] != vt[k][1] - vt[k][0]:
                return None
            return ours[vt[k][2]][0] + off - vt[k][0]
        return _apply(data, runs, where, orig, raw, zs)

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
        head = read(0, 0x20)
        data_off = struct.unpack_from("<I", head, 0x0C)[0]
        vn = _sarc_nodes(read(0, data_off))
        data = bytearray(zs.decompress(raw))
        on = _sarc_nodes(bytes(data[:struct.unpack_from("<I", data, 0x0C)[0]]))
        starts = [s for _h, s, _e in vn]

        def where(off, n):
            k = bisect.bisect_right(starts, off) - 1
            if k < 0 or k >= len(on) or off + n > vn[k][2] or on[k][0] != vn[k][0]                     or on[k][2] - on[k][1] < off + n - vn[k][1]:
                return None
            return on[k][1] + off - vn[k][1]
        return _apply(data, runs, where, read, raw, zs)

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


def bake(romfs, files, zs):
    """{rel: new bytes} for the seed's copies of the UI's common files, and the lines to print. files: {rel: bytes}
    holding BNTX and/or BLARC as the mod will get them."""
    if BNTX not in files and BLARC not in files:
        return {}, [], None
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

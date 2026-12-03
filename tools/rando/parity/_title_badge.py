"""The title screen's badge: "Rando of Time", our version and the seed, under the game's logo. So you can tell a
randomized game from the title screen, and which seed it is.

How (Longshot v3.2.0's game files):
- The title screen's layout (Title_00 in UI/Layout2Archive/Title...blarc.zs) shows Logo_USEU_00 from the title
  archive's own texture file (Title...bntx.zs, 4.9 MB): 1664 x 1280, ASTC 4x4, sRGB, block-linear. Under "OCARINA
  OF TIME" there's a strip with nothing in it (REGION), and the badge goes there. The other languages' logos have
  their subtitle in that strip, so they stay as they are.
- The text uses the game's own fonts (Font2/Scalable): the Zelda display font for the name and the menu font for the
  line under it. A .bfotf is an OpenType font with every 32-bit word XORed with one key, and the header's second
  word is the font's size XORed with the same key, so the key falls out of it.
- Colours are the logo's: the gold runs from the light to the dark end of "OCARINA OF TIME"'s gold, with a dark
  edge and a soft shadow like the logo's own.
- Only the blocks the badge touches are encoded again (parity/_astc_encode.py) and written where the block-linear
  layout keeps them, so the file keeps its size. Every block in the strip has to be empty first, or the build stops.
- The common archive has the same logo for the opening's title card (OpeningTitle_00, in the Kokiri Forest opening),
  but that texture file is 244 MB, so it stays as it is."""
import io
import os
import struct
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))
if os.path.dirname(os.path.abspath(__file__)) not in sys.path:  # last, so it never hides a tools module
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))

BNTX = "UI/Layout2Archive/Title.Product.100.Nin_Ounce_NVN2.bntx.zs"
LOGO = "Logo_USEU_00"
REGION = (680, 1016, 984, 264)  # x, y, width, height in texels (multiples of 4): the strip under the subtitle
CENTRE = 1128 - REGION[0]  # under the middle of "OCARINA OF TIME"
NAME_FONT = "Font2/Scalable/Nin-ZeldaGlyphs-v3-Deco.Nin_Ounce_NVN2.bfotf.zs"
INFO_FONT = "Font2/Scalable/ClarimoUDPE-DemiBold.Nin_Ounce_NVN2.bfotf.zs"
NAME_SIZE, INFO_SIZES = 96, (50, 44, 38, 32, 28)
GOLD = ((244, 210, 113), (199, 155, 54))  # top and bottom: "OCARINA OF TIME"'s 90th and 10th percentile
EDGE, SHADOW = (74, 46, 14), (12, 18, 35)
MARGIN = 28  # the shadow's room inside the strip


def lines(seed):
    """The badge's text: the name, then the version and the seed."""
    from rando_version import VERSION
    return ["Rando of Time", f"{VERSION} · Seed {seed}"]


def font_bytes(data):
    """The OpenType font inside a .bfotf/.bfttf."""
    import numpy as np
    key = struct.unpack_from(">I", data, 4)[0] ^ (len(data) - 8)
    n = (len(data) - 8) // 4 * 4
    words = np.frombuffer(data, ">u4", n // 4, 8) ^ np.uint32(key)
    out = words.astype(">u4").tobytes() + data[8 + n:]
    if out[:4] not in (b"OTTO", b"\0\1\0\0"):
        raise ValueError("not a font the way the game wraps them")
    return out


def _font(fs, rel, size):
    from PIL import ImageFont
    return ImageFont.truetype(io.BytesIO(font_bytes(fs.read(rel))), size)


def _wrap(text, font, width):
    """`text` in as few lines as fit `width`, broken between words when it can and inside one when it must."""
    out, cur = [], ""
    for word in text.split(" "):
        trial = f"{cur} {word}" if cur else word
        if font.getlength(trial) <= width:
            cur = trial
            continue
        if cur:
            out.append(cur)
        cur = ""
        for ch in word:  # a word longer than the line (a long seed)
            if cur and font.getlength(cur + ch) > width:
                out.append(cur)
                cur = ""
            cur += ch
    return out + ([cur] if cur else [])


def render(fs, text):
    """The badge as a REGION-sized RGBA picture (PIL)."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    w, h = REGION[2], REGION[3]
    room = w - 2 * MARGIN
    name = _font(fs, NAME_FONT, NAME_SIZE)
    rows = [(text[0], name)]
    for size in INFO_SIZES:  # the second line as big as fits, on more lines only at the smallest size
        info = _font(fs, INFO_FONT, size)
        parts = [text[1]] if info.getlength(text[1]) <= room else (
            _wrap(text[1], info, room) if size == INFO_SIZES[-1] else None)
        if parts:
            break
    rows += [(p, info) for p in parts]
    mask = Image.new("L", (w, h), 0)
    fill = Image.new("RGB", (w, h), GOLD[1])
    d = ImageDraw.Draw(mask)
    y = MARGIN
    for i, (s, f) in enumerate(rows):
        x0, y0, x1, y1 = d.textbbox((0, 0), s, font=f)
        x = max(MARGIN, min(CENTRE - (x1 - x0) // 2, w - MARGIN - (x1 - x0))) - x0
        top = y - y0
        d.text((x, top), s, font=f, fill=255)
        for yy in range(y, min(h, y + y1 - y0)):  # each line's own gold run, light at the top
            t = (yy - y) / max(1, y1 - y0 - 1)
            ImageDraw.Draw(fill).line([(0, yy), (w, yy)],
                                      fill=tuple(round(a + (b - a) * t) for a, b in zip(*GOLD)))
        y += (y1 - y0) + (14 if i == 0 else 8)
    if y - 8 > h - MARGIN:
        raise ValueError(f"the badge's text doesn't fit the strip ({len(rows)} lines)")
    edge = mask.filter(ImageFilter.MaxFilter(5))
    glow = edge.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(6))
    out = Image.new("RGBA", (w, h), SHADOW + (0,))
    out.putalpha(glow.point(lambda v: v * 150 // 255 if v > 4 else 0))
    rim = Image.new("RGBA", (w, h), EDGE + (255,))
    rim.putalpha(edge)
    out.alpha_composite(rim)
    face = fill.convert("RGBA")
    face.putalpha(mask)
    out.alpha_composite(face)
    if ImageChops.multiply(out.getchannel("A"), _border(w, h)).getbbox():
        raise ValueError("the badge reaches the strip's edge")
    return out


def _border(w, h):
    from PIL import Image, ImageDraw
    b = Image.new("L", (w, h), 255)
    ImageDraw.Draw(b).rectangle([1, 1, w - 2, h - 2], fill=0)
    return b


def _texture(data):
    import _cosmetics_tex as T
    t = next((t for t in T.bntx_textures(data) if t["name"] == LOGO), None)
    if t is None or t["fmt"] != 0x2D or (t["w"], t["h"]) != (1664, 1280) or t["mips"] != 1:
        raise ValueError(f"{BNTX}: {LOGO} isn't the 1664 x 1280 ASTC 4x4 texture expected")
    return t


def _address(t, bx, by):
    import _cosmetics_tex as T
    nx = -(-t["w"] // 4)
    wig = -(-nx * 16 // 64)
    return t["start"] + T.gob_address(bx, by, wig, 16, t["block_height"])


def region_blocks(t):
    """[(bx, by)] of every block in REGION."""
    x, y, w, h = REGION
    return [(bx, by) for by in range(y // 4, (y + h) // 4) for bx in range(x // 4, (x + w) // 4)]


def paint(data, picture):
    """The title archive's textures with the badge in the logo's strip (same size)."""
    import _astc as A
    import _astc_encode as E
    t = _texture(data)
    out = bytearray(data)
    px = picture.tobytes()
    w = REGION[2]
    shows, done = {}, {}  # the strip's 16,000 blocks are ~600 different ones, and the badge repeats some of its own
    for bx, by in region_blocks(t):
        a = _address(t, bx, by)
        old = data[a:a + 16]
        if old not in shows:
            shows[old] = any(p[3] for p in A.decode_block(old, 4, 4))
        if shows[old]:
            raise ValueError(f"{LOGO}: the strip under the subtitle isn't empty anymore")
        lx, ly = bx * 4 - REGION[0], by * 4 - REGION[1]
        texels = [tuple(px[4 * ((ly + ty) * w + lx + tx):4 * ((ly + ty) * w + lx + tx) + 4])
                  for ty in range(4) for tx in range(4)]
        if any(p[3] for p in texels):
            out[a:a + 16] = E.encode_block(texels, done)[0]
    return bytes(out)


def build(fs, spec, files=None):
    """{BNTX: new bytes} for the badge's text (spec: {"lines": [name, info]})."""
    data = (files or {}).get(BNTX) or fs.read(BNTX)
    return {BNTX: paint(data, render(fs, spec["lines"]))}


def verify(patch, romfs):
    """[problem] reading the badge back: the title archive changed only inside the strip, and the badge is there."""
    import _astc as A
    from romtools import Romfs
    fs = Romfs(romfs, os.path.join(HERE, "original"), [patch])
    if not os.path.exists(os.path.join(patch, BNTX)):
        return [f"{BNTX}: not in the patch (the title badge)"]
    new = fs.read(BNTX)
    old = Romfs(romfs, os.path.join(HERE, "original")).read(BNTX)
    if len(new) != len(old):
        return [f"{BNTX}: changed size"]
    t = _texture(new)
    inside = set()
    shown, shows = 0, {}
    for bx, by in region_blocks(t):
        a = _address(t, bx, by)
        inside.update(range(a, a + 16))
        blk = new[a:a + 16]
        if blk not in shows:
            shows[blk] = any(p[3] for p in A.decode_block(blk, 4, 4))
        shown += shows[blk]
    import numpy as np
    diff = np.flatnonzero(np.frombuffer(new, np.uint8) != np.frombuffer(old, np.uint8))
    bad = []
    if any(int(i) not in inside for i in diff):
        bad.append(f"{BNTX}: bytes outside the badge's strip changed")
    if shown < 100:
        bad.append(f"{BNTX}: the badge isn't in {LOGO} ({shown} blocks show anything)")
    return bad

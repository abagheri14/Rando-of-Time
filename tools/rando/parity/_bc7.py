"""BC7 blocks: read their end colours and recolour them in place, like _astc.py does for ASTC.

Adult Link's hair (Mt_Hairs_Player_Adult_Alb) is the one BC7 texture we recolour. A BC7 block is 16 bytes: a mode
(how many leading zero bits), then per mode a partition, maybe a rotation and an index-set bit, then every subset's
two end colours (all reds, then greens, blues and alphas), their p-bits (a shared low bit) and the pixel indices. A
pixel is a blend of its subset's two end colours, so a colour map applied to the end colours reaches every pixel
without decoding the image or the Switch's swizzle. The indices, partition and p-bits stay, and each new end colour
is the nearest one the mode can store with its old p-bit. I wrote it from the BC7 format description (Direct3D 11 /
the Khronos Data Format Specification) and checked it on the game's hair: reading and writing a block back without a
colour change gives the same bytes.

block_endpoints(block) -> [(e0, e1)] RGB 0..255 per subset; recolour_block(block, fn) -> (new 16 bytes, how);
recolour_region(data, start, size, fn) for a whole texture. fn maps an (r, g, b) end colour to its new colour.
"""

# mode: (subsets, partition bits, rotation bits, index-set bits, colour bits, alpha bits, p-bit per end colour,
# p-bit per subset)
MODES = {0: (3, 4, 0, 0, 4, 0, 1, 0), 1: (2, 6, 0, 0, 6, 0, 0, 1), 2: (3, 6, 0, 0, 5, 0, 0, 0),
         3: (2, 6, 0, 0, 7, 0, 1, 0), 4: (1, 0, 2, 1, 5, 6, 0, 0), 5: (1, 0, 2, 0, 7, 8, 0, 0),
         6: (1, 0, 0, 0, 7, 7, 1, 0), 7: (2, 6, 0, 0, 5, 5, 1, 0)}


def _bits(v, at, n):
    return (v >> at) & ((1 << n) - 1)


def _expand(u, n):
    """n-bit value -> 0..255 (the top bits repeated into the low ones)."""
    u <<= 8 - n
    return u | (u >> n)


def _layout(v):
    """(mode, fields) of a block as an int, or (None, None) for the reserved mode."""
    if v & 0xFF == 0:
        return None, None
    mode = (v & -v).bit_length() - 1
    ns, pb, rb, isb, cb, ab, epb, spb = MODES[mode]
    at = mode + 1 + pb
    rot = _bits(v, at, rb)
    at += rb + isb
    colour = at
    alpha = colour + 3 * 2 * ns * cb
    pbits = alpha + 2 * ns * ab
    return mode, {"ns": ns, "cb": cb, "ab": ab, "epb": epb, "spb": spb, "rot": rot, "colour": colour,
                  "alpha": alpha, "pbits": pbits}


def _slots(f):
    """[(subset, end, [(bit offset, bits, p-bit offset or None) for R, G, B, A])]."""
    out = []
    for s in range(f["ns"]):
        for e in range(2):
            p = (f["pbits"] + 2 * s + e if f["epb"] else f["pbits"] + s if f["spb"] else None)
            chans = [(f["colour"] + ((c * f["ns"] + s) * 2 + e) * f["cb"], f["cb"], p) for c in range(3)]
            chans.append((f["alpha"] + (s * 2 + e) * f["ab"], f["ab"], p) if f["ab"] else None)
            out.append((s, e, chans))
    return out


def _read(v, slot):
    at, n, p = slot
    u = _bits(v, at, n)
    if p is not None:
        return _expand((u << 1) | ((v >> p) & 1), n + 1)
    return _expand(u, n)


def _nearest(t, n, p):
    """The n stored bits (with p-bit p, or None) whose 0..255 value is nearest t."""
    t = max(0.0, min(255.0, float(t)))
    top = (1 << n) - 1
    if p is None:
        guess = int(round(t * top / 255))
        cands = [k for k in (guess - 1, guess, guess + 1) if 0 <= k <= top]
        return min(cands, key=lambda k: abs(_expand(k, n) - t))
    guess = int(round((t * ((1 << (n + 1)) - 1) / 255 - p) / 2))
    cands = [k for k in (guess - 1, guess, guess + 1) if 0 <= k <= top]
    return min(cands, key=lambda k: abs(_expand((k << 1) | p, n + 1) - t))


def _rgb_slots(f, chans):
    """The three slots that hold the end colour's R, G, B (with a rotation, one of them is in the alpha bits)."""
    rgb = list(chans[:3])
    if f["rot"]:
        rgb[f["rot"] - 1] = chans[3]
    return rgb


def block_endpoints(block):
    """[(e0, e1)] per subset, each an (r, g, b) 0..255. [] for a reserved-mode block."""
    v = int.from_bytes(block, "little")
    mode, f = _layout(v)
    if mode is None:
        return []
    ends = {}
    for s, e, chans in _slots(f):
        ends[(s, e)] = tuple(_read(v, sl) for sl in _rgb_slots(f, chans))
    return [(ends[(s, 0)], ends[(s, 1)]) for s in range(f["ns"])]


def recolour_block(block, fn):
    """(new 16 bytes, how): every end colour mapped by fn and stored again as the mode allows."""
    v = int.from_bytes(block, "little")
    mode, f = _layout(v)
    if mode is None:
        return bytes(block), "reserved"
    new = v
    for _s, _e, chans in _slots(f):
        slots = _rgb_slots(f, chans)
        old = tuple(_read(v, sl) for sl in slots)
        m = fn(old)
        for (at, n, p), t in zip(slots, m):
            k = _nearest(t, n, None if p is None else (v >> p) & 1)
            new = (new & ~(((1 << n) - 1) << at)) | (k << at)
    out = new.to_bytes(16, "little")
    return out, ("same" if out == bytes(block) else "mapped")


def recolour_region(data, start, size, fn):
    """(new bytes, {how: count}) with every block of data[start:start + size] recoloured (identical blocks once)."""
    out = bytearray(data)
    counts, cache = {}, {}
    for o in range(start, start + size - 15, 16):
        blk = bytes(data[o:o + 16])
        hit = cache.get(blk)
        if hit is None:
            hit = cache[blk] = recolour_block(blk, fn)
        out[o:o + 16] = hit[0]
        counts[hit[1]] = counts.get(hit[1], 0) + 1
    return bytes(out), counts

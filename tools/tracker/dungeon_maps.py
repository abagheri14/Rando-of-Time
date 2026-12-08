"""Dungeon floors for the map trackers: which floor of a dungeon's map a spot shows on, where that floor is drawn and
which room each part of the drawing is, all read from the game's own files.

How the game splits a dungeon's map:
- MapParam Floor[] holds the floors, lowest first. MinFloor numbers them (B2 is -2, 1F is 0), and TransY sits a bit
  below each floor's ground.
- MapParam Room[] lists the floors each room is drawn on (Floor, by number) and a point just inside each of its
  doorways (Entrance). A placement says its room in DefaultDungeonRoomIndex (most pots and grass don't). The boss room
  (BossRoomId) and the rooms with IsInvisibleMiniMap aren't drawn at all.
- A floor's drawing is UI/CustomTex/Map/Dungeon/<dungeon>_<floor>_Main, or _StateNN_Main for a floor whose drawing
  changes (a web burnt, water drained): 2000 x 1440, see-through off the drawing. Its _Alpha texture (half size) says
  which room each patch belongs to: red is 255 less the room's number, alpha a second room where two meet (0 none).
- The map code shows a chest, a door or a heart only on its own floor: its record keeps MinFloor + the floor's index,
  checked against the floor on screen. Facility icons never had that test, so the map tracker's code patch adds it
  (rando/parity/_native_tracker_code.py).
Gerudo Training Ground and Ganon's Castle have floors in MapParam but no drawing, menu entry or capture camera. Their
pause map opens the field map they're in, Gerudo Fortress's and Ganon's Castle's, so their checks go there, at the
field map's own marker for their door (way_in), the way a grotto's checks show at its hole.
So a spot's floor is the one the game's own records give it (a chest's, a skull's or a heart's list), else it comes
from its room (the room's floors, then the one its height is on), or for a spot with no room, from the floors whose
drawing is under it. The game's lists win: the Water Temple's central pillar room is drawn on 1F and 2F, but the
Skulltula on top of the pillar is on 3F's list. A spot in a room the map doesn't draw goes to the doorway of the drawn room
you enter it from, the way the map research does it (tracker/research/build_checks.py _doorway).

The masks are made from the game's files the first time and kept in cache/map_masks (named by the files' bytes).

  python tools/tracker/dungeon_maps.py              every dungeon's floors, rooms and drawings, in short
"""
import hashlib
import math
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _p in (os.path.join(HERE, "tools"), os.path.join(HERE, "tracker", "research")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

MAPPARAM = "Banc/BancBasedResource/MapParam.byml.zs"
TEX_DIR = "UI/CustomTex/Map/Dungeon"
TEX_W, TEX_H = 2000, 1440
CELL = 8          # map pixels a mask cell (the 1000 x 720 room textures: 4)
DRAWN_ALPHA = 200  # the drawing itself; its soft edge is less (rando/native_tracker.MASK_ALPHA)
FLOOR_RISE = 1.0  # a spot this far below a floor's TransY is still on it (mapinfo.floor_of)
NEAR_PX = 32      # a spot with no room counts as on a floor when that floor is drawn this close to it
GAME_LISTS = ("TBox", "CollectSign", "CollectHeart")  # a floor's own lists of what its map shows (research too)
CACHE = os.path.join(HERE, "cache", "map_masks")
VERSION = 1       # bump when the cache's contents change

_fs = None
_param = None
_dungeons = {}


def _romfs():
    import romtools
    return os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()


def fs():
    global _fs
    if _fs is None:
        import romtools
        _fs = romtools.Romfs(_romfs(), os.path.join(HERE, "original"))
    return _fs


def map_param():
    global _param
    if _param is None:
        import romtools
        _param = romtools.byml_load(fs().read(MAPPARAM), allow_big=True)[0]
    return _param


def _textures():
    """The dungeon map textures' names (no extension)."""
    import romtools  # noqa: F401
    root = os.path.join(_romfs(), *TEX_DIR.split("/"))
    names = os.listdir(root) if os.path.isdir(root) else []
    return sorted(n.split(".")[0] for n in names if n.endswith(".bntx.zs"))


def _decode(name):
    import bntx
    raw = fs().zs.decompress(fs().raw(f"{TEX_DIR}/{name}.bntx.zs"))
    return bntx.decode(bntx.textures(raw)[0])


def floor_name(param, i):
    """"B2", "B1", "1F", "2F"... of Floor[i]."""
    n = param.get("MinFloor", 0) + i
    return f"B{-n}" if n < 0 else f"{n + 1}F"


class Dungeon:
    """One dungeon's floors, rooms and drawings."""

    def __init__(self, level):
        import mapinfo
        self.level = level
        self.param = map_param().get(level) or {}
        self.floors = self.param.get("Floor") or []
        self.min = int(self.param.get("MinFloor", 0))
        self.rooms = self.param.get("Room") or []
        self.boss = self.param.get("BossRoomId", -1)
        area = mapinfo.areas().get(level)
        self.cap = area["capture"] if area and area["capture"].get("IsDungeon") else None
        self.names = [floor_name(self.param, i) for i in range(len(self.floors))]
        self._masks = {}
        self._room_of = None
        self._game_floor = None

    # the map
    def has_art(self, i=None):
        """True if the game draws this dungeon's map (floor i's, with i)."""
        if self.cap is None:
            return False
        return any(self._floor_textures(j)[0] for j in ([i] if i is not None else range(len(self.floors))))

    def project(self, pos):
        import mapinfo
        return mapinfo.project(self.cap, pos[0], pos[2])

    def unproject(self, px, py):
        """World (x, z) of a map pixel."""
        h = self.cap["Height"]
        cx, cz = self.cap.get("CameraPos", {}).get("X", 0.0), self.cap.get("CameraPos", {}).get("Z", 0.0)
        s = TEX_W / h
        return cx + (px - TEX_W / 2) / s, cz + (py - TEX_H / 2) / s

    def _floor_textures(self, i):
        prefix = f"{self.level}_{self.names[i]}_"
        names = [n for n in _textures() if n.startswith(prefix)]
        return [n for n in names if n.endswith("_Main")], [n for n in names if n.endswith("_Alpha")]

    def masks(self, i):
        """(drawn in every state, drawn in any state, rooms layer 1, rooms layer 2) of floor i as [row][column] arrays of
        CELL-pixel cells (room + 1, 0 for none), or None without a drawing."""
        if i in self._masks:
            return self._masks[i]
        import numpy as np
        mains, alphas = self._floor_textures(i)
        if not mains or self.cap is None:
            self._masks[i] = None
            return None
        h = hashlib.sha1(str(VERSION).encode())
        for n in mains + alphas:
            h.update(n.encode())
            h.update(fs().raw(f"{TEX_DIR}/{n}.bntx.zs"))
        path = os.path.join(CACHE, f"{self.level}_{self.names[i]}-{h.hexdigest()[:16]}.npz")
        if os.path.exists(path):
            z = np.load(path)
            self._masks[i] = (z["every"], z["any"], z["room1"], z["room2"])
            return self._masks[i]
        gh, gw = TEX_H // CELL, TEX_W // CELL
        every, any_ = np.ones((gh, gw), bool), np.zeros((gh, gw), bool)
        for n in mains:
            a = _decode(n)[..., 3]
            a = a[:gh * CELL, :gw * CELL].reshape(gh, CELL, gw, CELL).max(axis=(1, 3)) >= DRAWN_ALPHA
            every &= a
            any_ |= a
        room1, room2 = np.zeros((gh, gw), np.uint8), np.zeros((gh, gw), np.uint8)
        for n in alphas:
            t = _decode(n)
            step = TEX_W // t.shape[1]  # (a half-size texture: 2 map pixels a texel)
            ys = (np.arange(gh) * CELL + CELL // 2) // step
            xs = (np.arange(gw) * CELL + CELL // 2) // step
            cells = t[ys][:, xs]
            for ch, out in ((0, room1), (3, room2)):
                v = cells[..., ch].astype(np.int16)
                r = np.where(v > 0, 256 - v, 0).astype(np.uint8)  # room + 1
                out[:] = np.where(out == 0, r, out)
        os.makedirs(CACHE, exist_ok=True)
        np.savez_compressed(path, every=every, any=any_, room1=room1, room2=room2)
        self._masks[i] = (every, any_, room1, room2)
        return self._masks[i]

    def drawn(self, i, px, py, reach=0, every=True):
        """True if floor i's drawing covers (px, py), or comes within `reach` map pixels of it."""
        m = self.masks(i)
        if m is None:
            return False
        grid = m[0] if every else m[1]
        cx, cy, r = int(px // CELL), int(py // CELL), int(math.ceil(reach / CELL))
        y0, y1, x0, x1 = max(cy - r, 0), min(cy + r + 1, grid.shape[0]), max(cx - r, 0), min(cx + r + 1, grid.shape[1])
        return y0 < y1 and x0 < x1 and bool(grid[y0:y1, x0:x1].any())

    def rooms_at(self, i, px, py):
        """The rooms of floor i whose part of the drawing (px, py) is in (the _Alpha texture)."""
        m = self.masks(i)
        cx, cy = int(px // CELL), int(py // CELL)
        if m is None or not (0 <= cy < m[2].shape[0] and 0 <= cx < m[2].shape[1]):
            return set()
        out = {int(m[k][cy, cx]) - 1 for k in (2, 3) if m[k][cy, cx]}
        return {r for r in out if i in self.room_floors(r)}

    def room_area(self, i, r):
        """[row][column] cells of floor i that are room r's part of the drawing, or None if the room has none there."""
        m = self.masks(i)
        if m is None or r is None:
            return None
        area = (m[2] == r + 1) | (m[3] == r + 1)
        return area if area.any() else None

    # rooms and floors
    def room_floors(self, r):
        """Floor[] indices room r is drawn on ([] for a room the map doesn't draw, or one MapParam gives no floors:
        a spot there goes by the drawing under it)."""
        if r is None or not 0 <= r < len(self.rooms) or self.undrawn(r):
            return []
        n = len(self.floors)
        return sorted({f - self.min for f in self.rooms[r].get("Floor") or [] if 0 <= f - self.min < n})

    def undrawn(self, r):
        """True for the boss room and the rooms the map hides (IsInvisibleMiniMap)."""
        return 0 <= r < len(self.rooms) and (r == self.boss or bool(self.rooms[r].get("IsInvisibleMiniMap")))

    def game_floor(self, hash_):
        """The Floor[] index the game's own map records put a placement on (a chest's TBox, a skull's CollectSign, a
        heart's CollectHeart: what its own icon shows on), or None."""
        if self._game_floor is None:
            self._game_floor = {}
            for i, fl in enumerate(self.floors):
                for key in GAME_LISTS:
                    for x in fl.get(key) or []:
                        if x.get("InstanceID"):
                            self._game_floor.setdefault(int(x["InstanceID"]), i)
        try:
            return self._game_floor.get(int(hash_))
        except (TypeError, ValueError):
            return None

    def room_of(self, hash_):
        """A placement's DefaultDungeonRoomIndex (either of the level's files), or None."""
        if self._room_of is None:
            import romtools
            self._room_of = {}
            for part in ("Static", "Dynamic"):
                try:
                    root = romtools.byml_load(fs().read(f"Banc/{self.level}/{self.level}_{part}.bcett.byml.zs"))[0]
                except (OSError, KeyError, ValueError):
                    continue
                for a in root.get("Actors") or []:
                    r = (a.get("Dynamic") or {}).get("DefaultDungeonRoomIndex")
                    if r is not None and a.get("Hash") is not None:
                        self._room_of[int(a["Hash"])] = int(r)
        try:
            return self._room_of.get(int(hash_))
        except (TypeError, ValueError):
            return None

    def by_height(self, cands, y):
        """Of floor indices `cands`, the one height y is on: the highest whose TransY is at most y + FLOOR_RISE, else
        the lowest."""
        below = [i for i in cands if float(self.floors[i].get("TransY", -1e9)) <= y + FLOOR_RISE]
        return max(below) if below else min(cands)

    def doorway(self, r):
        """(drawn room, the Entrance point you go into room r from) for a room the map doesn't draw, or None."""
        import build_checks
        return build_checks._doorway(self.param, r)

    def place(self, pos, room=None, floor=None):
        """(Floor[] index, position, room) a spot shows at, or None if this dungeon's map isn't drawn. `room`: the
        placement's room; `floor`: a floor the game's own records give the spot (a chest's TBox list, a boss door).
        A spot in a room the map doesn't draw goes to the doorway it's entered from, on that room's floor."""
        if not self.has_art():
            return None
        pos = [float(v) for v in pos]
        if room is not None and self.undrawn(room):
            found = self.doorway(room)
            if found:
                room, q = found
                pos, floor = [float(v) for v in q], None
        drawn = [i for i in range(len(self.floors)) if self.has_art(i)]
        if floor is not None and floor in drawn:
            return floor, pos, room
        cands = [i for i in self.room_floors(room) if i in drawn]
        if not cands:
            px, py = self.project(pos)
            cands = [i for i in drawn if self.drawn(i, px, py, NEAR_PX)] or drawn
        return self.by_height(cands, pos[1]), pos, room


_ways = {}


def way_in(level):
    """[(field map level, [x, y, z])]: where the field maps mark the way into a place the game draws no map of
    (Gerudo Training Ground, Ganon's Castle). The place's GameBancParam has the field's WorldMapLocationType, so its
    pause map opens that field's map, and the field's level has a MapIconEntranceAnchor whose Location is the place:
    the map's own marker for its door."""
    if level in _ways:
        return _ways[level]
    import mapinfo
    import romtools
    out = []
    try:
        bp = romtools.byml_load(fs().raw(f"Banc/GameBancParam/{level}.game__banc__GameBancParam.bgyml"))[0]
    except (OSError, KeyError, ValueError):
        bp = {}
    kind = bp.get("WorldMapLocationType")
    fields = []
    for area in mapinfo.areas().values():
        menu = area.get("menu") or {}
        if kind is not None and menu.get("WorldMapLocationType") == kind:
            fields += [b for b in menu.get("BancName") or [] if b and b not in fields and b in map_param()]
    for f in fields:
        for part in ("Static", "Dynamic"):
            try:
                root = romtools.byml_load(fs().read(f"Banc/{f.split('_')[0]}/{f}_{part}.bcett.byml.zs"))[0]
            except (OSError, KeyError, ValueError):
                continue
            out += [(f, [float(v) for v in a["Translate"]]) for a in root.get("Actors") or []
                    if a.get("Gyaml") == "MapIconEntranceAnchor" and (a.get("Dynamic") or {}).get("Location") == level
                    and a.get("Translate")]
    _ways[level] = out
    return out


def dungeon(level):
    """The Dungeon of a level with floors, else None."""
    if level not in _dungeons:
        _dungeons[level] = Dungeon(level) if (map_param().get(level) or {}).get("Floor") else None
    return _dungeons[level]


def main():
    for level, p in sorted(map_param().items()):
        if not p.get("Floor"):
            continue
        d = dungeon(level)
        art = [d.names[i] for i in range(len(d.floors)) if d.has_art(i)]
        undrawn = [r for r in range(len(d.rooms)) if d.undrawn(r)]
        print(f"{level}: floors {d.names} (drawn: {art or 'none'}), {len(d.rooms)} rooms, not drawn: {undrawn}"
              + ("" if art else f", shown at its door on {[f for f, _ in way_in(level)]}"))


if __name__ == "__main__":
    main()

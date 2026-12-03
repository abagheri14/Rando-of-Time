"""Build data/rando/chaos_enemies.json: where remake_more_enemies puts each enemy's copy (parity/_chaos.py).

usage: python tools/rando/parity/_chaos_build.py ROMFS

For every level file, each plain enemy of a kind in _chaos.MORE_GROUND / MORE_FLY (no links of its own, nothing
linking to it, in no logic group, no rail) gets a spot for its copy 1.2 m away, in a direction from its hash. A
walking kind's spot has to be floor within half a metre of its own floor (the level's collision, _test_start._snap),
tried in eight directions; a flier keeps its height. Enemies with no such spot get no copy. Done once here because
reading collision for some 400 enemies takes minutes, too slow for every seed."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, os.path.join(HERE, "tools", "rando"))
from romtools import Romfs, byml_load  # noqa: E402
from parity import _chaos as C  # noqa: E402
from parity import _test_start as T  # noqa: E402

OUT = os.path.join(HERE, "data", "rando", "chaos_enemies.json")
STEP = 1.2


def level_of(rel):
    """The level name of a placement file: Banc/X/<level>_Static.bcett.byml.zs -> <level>."""
    base = rel.rsplit("/", 1)[-1].split(".")[0]
    return base.rsplit("_", 1)[0]


def main(romfs):
    fs = Romfs(romfs, os.path.join(HERE, "original"))
    out, skipped = {}, 0
    for lvl in sorted(os.listdir(os.path.join(romfs, "Banc"))):
        folder = os.path.join(romfs, "Banc", lvl)
        if not os.path.isdir(folder) or lvl == "BancBasedResource":
            continue
        for f in sorted(os.listdir(folder)):
            if not f.endswith(".bcett.byml.zs"):
                continue
            rel = f"Banc/{lvl}/{f}"
            y = byml_load(fs.read(rel))[0]
            acts = y.get("Actors", [])
            linked = {str(ln.get("Dst")) for a in acts for ln in a.get("Links") or []}
            grouped = {str(r.get("Reference")) for g in y.get("AiGroups") or [] for r in g.get("References") or []}
            level = level_of(rel)
            age = "adult" if "_Adult" in level else "child"
            rows = []
            for a in acts:
                kind = a.get("Gyaml", "")
                if kind not in C.MORE_GROUND and kind not in C.MORE_FLY:
                    continue
                h = str(a["Hash"])
                if a.get("Links") or h in linked or h in grouped or a.get("Rails"):
                    continue
                p = a["Translate"]
                turn = (int(h) % 360) * math.pi / 180.0
                spot = None
                if kind in C.MORE_FLY:
                    spot = [round(p[0] + STEP * math.sin(turn), 3), round(p[1], 3), round(p[2] + STEP * math.cos(turn), 3)]
                else:
                    w = T._world(fs, level, age, list(p), radius=6.0)
                    for k in range(8) if w is not None else ():
                        t = turn + k * math.pi / 4
                        q = [p[0] + STEP * math.sin(t), p[1] + 1.0, p[2] + STEP * math.cos(t)]
                        f_ = T._snap(w, q, age)
                        if f_ is not None and abs(f_[1] - p[1]) <= 0.5:
                            spot = [round(v, 3) for v in f_]
                            break
                if spot is None:
                    skipped += 1
                    continue
                rows.append([h, kind, spot])
            if rows:
                out[rel] = rows
    data = {"_about": "Built by tools/rando/parity/_chaos_build.py from the game files: each plain enemy's copy spot for "
                      "remake_more_enemies (parity/_chaos.py).", "files": out}
    json.dump(data, open(OUT, "w", encoding="utf-8"), indent=1)
    print(f"{sum(len(v) for v in out.values())} enemies in {len(out)} files -> {os.path.relpath(OUT, HERE)} "
          f"({skipped} without room for a copy)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])

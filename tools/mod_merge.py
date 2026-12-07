"""Make the seed's mod play along with the other mods you have on in Longshot.

Longshot lays every mod that's on over the game, and when two mods have the same file, the one lower in its Mods
list wins the whole file. A seed changes a lot of shared files (actor packs, the text, the actor tables), so another
mod that changes one of those either loses its change (it's above the seed) or breaks the seed there (it's below).

So when the seed is installed, every file it shares with another mod that's on gets that mod's changes put into the
seed's copy, as far as they don't touch what the seed changed:
- An archive (an actor pack, a language's text): file by file inside it. A text file both changed gets merged
  message by message.
- A table of rows (RSDB): row by row.
- Anything else: the seed's copy, and the install says which mod's change it can't keep.
Where the seed and a mod change the same thing, the seed's version stays (it has to, or the seed breaks). Where two
other mods change the same thing, the one lower in the list wins, like Longshot does. Other mods' files are only
read, never changed. Mods that are off, and other seeds (ours under another folder, or another randomizer's), are
left out, and so are the seed's own code mods on Longshot 4.0 (they're part of the seed). Longshot already merges every mod's size table with the game's and raises the entries mod files outgrow,
and the seed's table gets the merged files' entries raised as well.

Longshot's order: its Mods tab keeps the list in mods.json ({"mods": [{"id": folder, "enabled": ...}]}), in the
launcher folder's user folder for the builds the launcher starts, else in the game folder. With no list every mod is
on, in the order of the folders' names. A folder whose name starts with "_" or "." is off. A mod the list doesn't
name yet comes after the ones it names. Newer Longshot builds name a mod by its id: the one in its mod.toml, else
"local/" and its folder's name in lower case (mod_id), so the list is read by either.
Longshot 4.0 keeps mods in its profile (profiles/<id>/mods) and the list in the profile's profile.json
({"mods": [{"id", "path", "on"}]}), and loads only the mods that list names. Given our game files folder for it
(tools/longshot_game.py), that's the list read here.

usage: python tools/mod_merge.py ROMFS_DIR      (what the install would merge, nothing written)
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from romtools import Romfs, byml_dump, byml_load, sarc_files, sarc_write  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGINAL = os.environ.get("REMAKE_ORIGINAL") or os.path.join(HERE, "original")
TABLE = "System/Resource/ResourceSizeTable.Product.111.Nin_Ounce_NVN2.rsizetable.zs"
OFF_PREFIX = ("_", ".")
# a folder holding one of these is a seed (ours under another name, or another randomizer's)
SEED_MARKS = ("rando-of-time.json", "randomizer_files.txt", "remake-rando.json", "Spoiler.txt", "Seed.ootrr")
LISTED = 12  # conflict lines shown before "and N more"


def game_dir(romfs):
    return os.path.dirname(os.path.normpath(romfs))


def _profile_game(romfs):
    """Longshot 4.0's game when romfs is our game files folder for it, else None."""
    import longshot_game
    return longshot_game.of_romfs(romfs)


def mods_list_file(romfs):
    """The mods.json Longshot reads for this game folder (Longshot 4.0: the profile's profile.json), or None."""
    game = _profile_game(romfs)
    if game:
        path = os.path.join(game.profile, "profile.json")
        return path if os.path.isfile(path) else None
    g = game_dir(romfs)
    parts = os.path.normpath(g).split(os.sep)
    home = os.sep.join(parts[:-3]) if len(parts) > 3 and parts[-3].lower() == "builds" else None
    for f in ([os.path.join(home, "user", "mods.json")] if home else []) + [os.path.join(g, "mods.json")]:
        if os.path.isfile(f):
            return f
    return None


def _read_list(path):
    """[(id, enabled)] from a mods.json, or None when it isn't a list of mods (Longshot then turns every mod on)."""
    try:
        top = json.load(open(path, encoding="utf-8"))
        out = []
        for m in top["mods"]:
            if not isinstance(m.get("id"), str):
                return None
            out.append((m["id"], m.get("enabled", True) is not False))
        return out
    except Exception:
        return None


def mod_id(folder):
    """The id newer Longshot builds give a mod folder with no mod.toml of its own: "local/" and the name in lower
    case, with anything but letters, digits, "." "_" and "-" made a "-" and runs of those squeezed to one."""
    out = ""
    for c in folder:
        c = c.lower() if c.isascii() and (c.isalnum() or c in "._-") else "-"
        if c in "._-" and out[-1:] in (".", "_", "-"):
            continue
        out += c
    out = out.strip("._-")[:64].rstrip("._-")
    return "local/" + (out or "seed")


def toml_value(d, key):
    """A key's string from the folder's mod.toml (the plain `key = "..."` lines Longshot's own files use), or None."""
    try:
        for line in open(os.path.join(d, "mod.toml"), encoding="utf-8"):
            k, _, v = line.partition("=")
            if k.strip() == key and v.strip().startswith('"'):
                return json.loads(v.strip())
    except Exception:
        pass
    return None


def ids_of(d):
    """Every name Longshot's mods list may use for folder `d`: the folder's name, its mod.toml id and the id made
    from its name."""
    return {os.path.basename(d), toml_value(d, "id") or mod_id(os.path.basename(d)), mod_id(os.path.basename(d))}


def is_code_mod(d):
    """One of our seed's own code mods on Longshot 4.0 (install.CODE_MODS: the D-pad wheels, unequip, the file-select
    card). It's part of the seed, not another seed or a mod to merge, so it's left out like the seed's own folder.
    Its record names its code patch; a seed's record doesn't."""
    try:
        return "code" in json.load(open(os.path.join(d, "rando-of-time.json"), encoding="utf-8"))
    except Exception:
        return False


def is_seed(d):
    if any(os.path.isfile(os.path.join(d, m)) for m in SEED_MARKS):
        return True
    about = toml_value(d, "description") or ""
    if "randomizer seed" in about.lower() or about.startswith("Rando of Time seed"):
        return True  # another randomizer's seed, or ours under another name
    try:
        return "seed" in json.load(open(os.path.join(d, "mod.json"), encoding="utf-8"))
    except Exception:
        return False


def mods_in_order(romfs, own=None):
    """{"order": [folder names Longshot loads, top of the list first], "off": [...], "list": the mods.json or None}.
    Later in "order" wins a shared file. `own` counts as a mod even before its files are written."""
    game = _profile_game(romfs)
    if game:
        return _profile_order(game, own)
    root = os.path.join(game_dir(romfs), "mods")
    names = sorted((n for n in os.listdir(root) if os.path.isdir(os.path.join(root, n))
                    and not os.path.islink(os.path.join(root, n))), key=str.lower) if os.path.isdir(root) else []
    off = [n for n in names if n.startswith(OFF_PREFIX)]
    names = [n for n in names if not n.startswith(OFF_PREFIX)
             and (n == own or any(os.path.isdir(os.path.join(root, n, s)) for s in ("romfs", "exefs", "cheats")))]
    if own is not None and own not in names:
        names = sorted(names + [own], key=str.lower)
    lst = mods_list_file(romfs)
    listed = _read_list(lst) if lst else None
    if listed is None:
        return {"order": names, "off": off, "list": None, "root": root}
    order, seen = [], set()
    by_id = {}  # newer Longshot lists mods by id ("local/<name>", or a mod.toml's own), older ones by folder name
    for n in names:
        for i in ids_of(os.path.join(root, n)):
            by_id.setdefault(i, n)
    for i, on in listed:
        n = by_id.get(i)
        if n is not None and n not in seen:
            seen.add(n)
            (order if on else off).append(n)
    order += [n for n in names if n not in seen]
    return {"order": order, "off": off, "list": lst, "root": root}


def _profile_order(game, own):
    """mods_in_order for Longshot 4.0: the profile's list, where a folder it doesn't name isn't loaded at all. Our
    line keeps its place (the install only points it at our folder), and with none yet we go at the bottom."""
    import longshot_game
    root = game.mods
    own_id = "local/" + own if own else None
    order, off, seen = [], [], set()
    for m in longshot_game.mod_list(game):
        n = own if own_id and m.get("id") == own_id else os.path.basename(os.path.normpath(str(m.get("path") or "")))
        if not n or n in seen or (n != own and not os.path.isdir(os.path.join(root, n))):
            continue
        seen.add(n)
        (order if m.get("on", True) is not False else off).append(n)
    if own and own not in seen:
        order.append(own)
    return {"order": order, "off": off, "list": os.path.join(game.profile, "profile.json"), "root": root}


def others(romfs, own):
    """(mods [(name, romfs dir, "above"|"below")], seeds [name], off [name]) besides our folder `own`."""
    o = mods_in_order(romfs, own)
    if own not in o["order"]:  # switched off in the list: the seed loads nowhere, so nothing to merge against
        return [], [], o["off"]
    at = o["order"].index(own)
    mods, seeds = [], []
    for k, n in enumerate(o["order"]):
        d = os.path.join(o["root"], n)
        if n == own or is_code_mod(d):
            continue
        if is_seed(d):
            seeds.append(n)
        elif os.path.isdir(os.path.join(d, "romfs")):
            mods.append((n, os.path.join(d, "romfs"), "above" if k < at else "below"))
    return mods, seeds, o["off"]


def files_of(d):
    out = set()
    for dp, _, fns in os.walk(d):
        for fn in fns:
            out.add(os.path.relpath(os.path.join(dp, fn), d).replace(os.sep, "/"))
    return out


# Merging one file. Each merge starts from the seed's copy and takes the other mods' changes (over the game's copy)
# that the seed didn't make itself, in the list's order.
def _msbt_merge(base, ours, theirs):
    """(merged msbt bytes, labels both changed) taking theirs' changed and new messages where ours kept the game's."""
    import msbt
    b = msbt.Msbt(base) if base is not None else None
    o, t = msbt.Msbt(ours), msbt.Msbt(theirs)
    both = []
    for label in t.labels:
        tv = t.get(label)
        bv = b.get(label) if b is not None and label in b else None
        if tv == bv:
            continue
        if label in o:
            ov = o.get(label)
            if ov == tv:
                continue
            if ov != bv:
                both.append(label)
                continue
            o.set(label, tv)
        else:
            o.add(label, tv)
    return o.dump(), both


def _rows(raw):
    try:
        root, version = byml_load(raw)
    except Exception:
        return None
    if isinstance(root, list) and root and all(isinstance(r, dict) and isinstance(r.get("__RowId"), str)
                                               for r in root):
        return root, version
    return None


def merge_one(rel, base, ours, layers, log):
    """The merged (uncompressed) file. base: the game's copy or None, ours: the seed's, layers: [(mod, theirs)] in
    the list's order. log gets a line for each part the seed or a later mod kept from an earlier one."""
    if ours[:4] == b"SARC":
        out = dict(sarc_files(ours))
        game = sarc_files(base) if base is not None and base[:4] == b"SARC" else {}
        seed = dict(out)
        owner = {}
        for who, theirs in layers:
            if theirs[:4] != b"SARC":
                log.append(f"{rel}: {who}'s copy isn't an archive, so the seed's is used")
                continue
            for name, data in sarc_files(theirs).items():
                was = game.get(name)
                if data == was or out.get(name) == data:
                    continue
                cur = out.get(name)
                taken_by = "the seed" if seed.get(name) != was else owner.get(name)
                if taken_by is None:
                    out[name] = data
                    owner[name] = who
                    continue
                if name.endswith(".msbt") and cur is not None:
                    # the seed keeps its messages; between two mods the later one's win (Longshot's order)
                    keep = "the seed" if taken_by == "the seed" else who
                    try:
                        merged, both = _msbt_merge(was, cur, data) if keep == "the seed" else _msbt_merge(was, data, cur)
                    except Exception:
                        merged, both = None, None
                    if merged is not None:
                        out[name] = merged
                        owner.setdefault(name, who)
                        if both:
                            log.append(f"{rel}: {name}, messages {who} and {taken_by} both changed: {keep}'s kept "
                                       f"({', '.join(both[:4])}{', ...' if len(both) > 4 else ''})")
                        continue
                if taken_by == "the seed":
                    log.append(f"{rel}: {name} is changed by the seed and {who}: the seed's is used")
                else:
                    out[name] = data
                    log.append(f"{rel}: {name} is changed by {taken_by} and {who}: {who}'s is used (lower in the list)")
                    owner[name] = who
        return sarc_write(out)
    seed_rows = _rows(ours)
    if seed_rows is not None:
        rows, version = seed_rows
        game = {r["__RowId"]: r for r in (_rows(base) or ([], 0))[0]} if base is not None else {}
        seed = {r["__RowId"]: r for r in rows}
        index = {r["__RowId"]: k for k, r in enumerate(rows)}
        was_sorted = [r["__RowId"] for r in rows] == sorted(r["__RowId"] for r in rows)
        owner = {}
        for who, theirs in layers:
            t = _rows(theirs)
            if t is None:
                log.append(f"{rel}: {who}'s copy isn't a table of rows, so the seed's is used")
                continue
            for r in t[0]:
                rid = r["__RowId"]
                if game.get(rid) == r or (rid in index and rows[index[rid]] == r):
                    continue
                if rid in seed and seed[rid] != game.get(rid):
                    log.append(f"{rel}: row {rid} is changed by the seed and {who}: the seed's is used")
                    continue
                if rid in owner:
                    log.append(f"{rel}: row {rid} is changed by {owner[rid]} and {who}: {who}'s is used "
                               f"(lower in the list)")
                owner[rid] = who
                if rid in index:
                    rows[index[rid]] = r
                else:
                    index[rid] = len(rows)
                    rows.append(r)
        if was_sorted:
            rows.sort(key=lambda r: r["__RowId"])
        return byml_dump(rows, version)
    changed = [who for who, theirs in layers if theirs != base and theirs != ours]
    if changed:
        log.append(f"{rel}: can't be merged, so the seed's copy is used and {', '.join(changed)}'s change to it isn't")
    return ours


def merge(romfs, own, seed_files, read_seed):
    """Merges the other mods' changes into the seed's files. seed_files: the seed's romfs paths ("/"), read_seed(rel)
    -> its compressed or plain bytes. Returns (report, {rel: new bytes}, {rel: (old entry or None, new entry)})."""
    mods, seeds, off = others(romfs, own)
    report = {"mods": [], "seeds": seeds, "off": off, "below": [], "merged": {}, "log": []}
    if not mods:
        return report, {}, {}
    fs = Romfs(romfs, ORIGINAL)
    holders = {}
    for name, d, side in mods:
        files = files_of(d)
        shared = sorted(f for f in files & set(seed_files) if f != TABLE)
        report["mods"].append({"name": name, "side": side, "files": len(files), "shared": len(shared)})
        if side == "below" and shared:
            report["below"].append(name)
        for f in shared:
            holders.setdefault(f, []).append((name, d))
    writes, sizes = {}, {}
    for rel in sorted(holders):
        raw = read_seed(rel)
        packed = rel.endswith(".zs")
        ours = fs.zs.decompress(raw) if packed else raw
        try:
            base = fs.read(rel) if packed else fs.raw(rel)
        except Exception:
            base = None
        layers = []
        for name, d in holders[rel]:
            t = open(os.path.join(d, *rel.split("/")), "rb").read()
            try:
                layers.append((name, fs.zs.decompress(t) if packed else t))
            except Exception:
                report["log"].append(f"{rel}: {name}'s copy can't be read, so it isn't merged")
        new = merge_one(rel, base, ours, layers, report["log"])
        report["merged"][rel] = [n for n, _ in holders[rel]]
        if new == ours:
            continue
        writes[rel] = fs.zs.compress(new, fs.zs.dict_id(raw)) if packed else new
        sizes[rel] = (base, ours, new)
    return report, writes, sizes


def raise_table(table_raw, fs, sizes):
    """The seed's size table (compressed) with each merged file's entry raised to what it needs now."""
    import make_patch
    from romtools import Restbl
    t = Restbl(fs.zs.decompress(table_raw))
    vanilla = Restbl(fs.read(TABLE))
    raised = 0
    for rel, (base, ours, new) in sizes.items():
        key = rel[:-3] if rel.endswith(".zs") else rel
        need = make_patch.entry_for(key, vanilla.get(key), base, new)
        if need is not None and (t.get(key) or 0) < need:
            t.set(key, need)
            raised += 1
    return fs.zs.compress(t.dump(), fs.zs.dict_id(table_raw)), raised


def lines(report):
    """What the install prints about the merge."""
    out = []
    if report["seeds"]:
        out.append(f"  WARNING  other seeds are on and weren't merged: {', '.join(report['seeds'])}. Turn them off "
                   f"(Longshot's Mods tab), or the game mixes two seeds")
    shared = [m for m in report["mods"] if m["shared"]]
    if not report["mods"]:
        return out
    out.append(f"  other mods on: {len(report['mods'])}" + (f", {len(shared)} share files with the seed" if shared
                                                              else ", none shares a file with the seed"))
    for m in shared:
        out.append(f"  merged    {m['shared']} of {m['name']}'s files into the seed's copies")
    if report["log"]:
        out.append(f"  {len(report['log'])} parts are changed by more than one side:")
        out += [f"    {x}" for x in report["log"][:LISTED]]
        if len(report["log"]) > LISTED:
            out.append(f"    and {len(report['log']) - LISTED} more (rando-of-time.json, \"merge\")")
    if report["below"]:
        out.append(f"  WARNING  {', '.join(report['below'])} comes after Rando of Time in Longshot's Mods list, so its "
                   f"copies of the shared files win and the seed breaks there. Move Rando of Time to the bottom of "
                   f"the list (the Mods tab)")
    out.append("  If you add, take off, update or turn off a mod, make the seed again so the merge follows")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    import install
    rec = install.mod_record(sys.argv[1])
    own = os.path.basename(install.installed_mod_dir(sys.argv[1]))
    mods, seeds, off = others(sys.argv[1], own)
    print(f"order file: {mods_list_file(sys.argv[1]) or 'none (folder names)'}")
    for name, d, side in mods:
        shared = sorted(files_of(d) & set((rec or {}).get("files") or ())) if rec else []
        print(f"  {name}: {side} {own}, {len(shared)} files shared with the installed seed")
    print(f"  seeds: {seeds or 'none'}; off: {off or 'none'}")

"""Install a built patch into Longshot's romfs, switch patches, or put the original files back.

usage:
  python tools/install.py status  ROMFS_DIR
  python tools/install.py install ROMFS_DIR PATCH_DIR
  python tools/install.py restore ROMFS_DIR
  python tools/install.py mod-install ROMFS_DIR PATCH_DIR [--no-merge] [--take-out-old]   (Longshot 3.1.0 and later)
  python tools/install.py mod-remove  ROMFS_DIR
  python tools/install.py mod-remove-old ROMFS_DIR   (Longshot 4.0: only the seeds in your other profiles)
  python tools/install.py mod-status  ROMFS_DIR

On Longshot 4.0 and later ROMFS_DIR is our game files folder (tools/longshot_game.py export) and the mod goes into
the profile instead (see "Longshot 4.0" below).

As a mod (Longshot 3.1.0, see its docs/user/using-mods.md)
The patch goes to <game folder>/mods/Rando of Time/romfs/, with the app's mod folder name and
randomizer_files.txt list like on its other targets. Longshot lays it over the untouched RomFS at each start.
It merges the mods' size tables with the game's (the larger entry wins) and raises any mod file's entry it
outgrows, so nothing of Longshot's gets edited and no originals are kept. Its PC wording
(data/longshot_pc_text.json, the microphone help line) is applied to the patch's text files there, because a
mod's text file wins over Longshot's rewording. mod-install first takes off a patch installed the old way
(restore), so the RomFS under the mod is the original. The mod folder holds a record of what was written
(rando-of-time.json), and mod-remove only deletes a folder that has one. It also gets the mod.toml newer Longshot
builds read (id, name, version, what the seed is). Longshot finds mods when it starts, so the game has to be closed
(longshot.exe, or longshot-game.exe in newer builds). A seed's code patches go in the mod's exefs folder, and the
map tracker's switches (a cheats file) in its cheats folder, where Longshot lists each one in the Insert menu's
Mods tab.
Other mods that are on and share files with the seed get their changes merged into the seed's copies
(tools/mod_merge.py; mod-install --no-merge skips that). Their own folders are only read.
Longshot only draws your pad's button icons on the game's own UI files, so when the seed brings its copy of them
(the in-game map tracker, the HUD colours) the install draws them in, for your pad and buttons as they are now
(tools/longshot_prompts.py).

Longshot 4.0
Mods live in the launcher's profiles (profiles/<id>/mods), and a profile's profile.json lists them in order with a
switch each; a folder it doesn't list isn't loaded. Seeds go into our own "Rando of Time" profile, which the first
install makes (tools/longshot_game.py make_profile), so your Default profile keeps playing the game as it is and
needs no restore: you pick the profile in the launcher. The seed goes to <that profile>/mods/rando-of-time and gets
its line in the list: the line it had stays where it was (and on or off as you left it), a new one goes at the
bottom. A seed an older version put in your Default profile stays there (you can finish it there) until mod-remove,
which takes the seeds out of every profile and leaves the profiles themselves, saves and all, or mod-remove-old,
which takes out just those older ones. The app asks about them at each new seed while one is there, and
mod-install --take-out-old takes them out once the new seed is in.
The folder gets a mod.toml of its own (main_mod_toml): id local/rando-of-time, the id the launcher gave our 3.x mod
when it brought it over, so the copy it made of that (mods/local~rando-of-time) is ours and the install takes it out;
order = "last", so the seed's files win over every other mod's; and the map tracker's switches as the mod's settings,
in the launcher's Mods list and the in-game Mods tab. Longshot doesn't run the cheats of a mod with a mod.toml, so
there the switches aren't a cheats file: the mod's script (main.js, main_mod_js) writes the table the map's code
reads when the game starts and whenever a switch changes, so the mod asks for memory.write too. A seed with code
patches needs your yes in Longshot once for that code (it asks when you press Play, and leaves the whole seed out
until you say yes). The yes stays for later seeds with the same code and switches. Play builds the game when it has
to, so there's no separate build step. Longshot keeps your switches in the profile under the mod's id, so they stay
as you set them from seed to seed.
The D-pad wheels, unequipping and the file-select card get mods of their own (CODE_MODS), each a switch in Longshot's
Mods list. The card comes with every seed and its code never changes, so a yes for it once does for every seed after,
and a no only leaves the card out, not the seed. Longshot builds a code mod's patch in whether it's on or off and
sets its switch when the game starts, so switching one takes effect at the next start, with no new build. Their
lines keep your switch from seed to seed, just under the seed's.
The wheels' mod also carries the D-pad graphs that open them (make_patch's "switched" folder, switched_of), and the
seed keeps the plain hold graph, so with the wheels off holding the D-pad switches your gear straight away. A seed
made before that keeps its wheels in its own mod.

Originals come from ./original (SHA256SUMS.txt). The installed patch is recorded in
./installed.json. Installing a new patch first puts back the files of the old one. A file only
gets overwritten when it's exactly the original or exactly what we installed, so if a Longshot
rebuild changed the game files we catch it instead of overwriting it.

Longshot serves its own copy of the game's resource size table instead of the one in RomFS. That's
<game folder>/prompts/rsizetable.zs, the game's table with its button-icon files raised. A file bigger than
its entry there fails to load, which is what the grown small-chest scene file did, and no small chest opened.
So every entry the patch raises gets raised in Longshot's copy too. The original copy is kept in
./original/_longshot and put back on restore. Longshot 3.1.0 dropped that copy (its #2092, it serves the
game's table with the font's entry raised), so where prompts/rsizetable.zs is gone, the patch's RomFS table
is the one served and install and restore leave the prompts folder alone.

Longshot also serves its own copy of every language's text (<game folder>/texts/), built from the RomFS text
as it was when Longshot was last built, plus a few PC changes of its own (data/longshot_pc_text.json). So
install writes those copies from the patch's text (restore writes them from the original text) with
Longshot's changes applied. It also makes every text entry in Longshot's size table fit its copy, because
entries too small for the copies crashed the game at boot. Longshot's own copies are kept once in
./original/_longshot/texts.
"""
import hashlib
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from romtools import Romfs, Restbl  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGINAL = os.environ.get("REMAKE_ORIGINAL") or os.path.join(HERE, "original")  # the app: next to the game
STATE = os.path.join(os.path.dirname(os.path.abspath(ORIGINAL)), "installed.json")
OUT = os.path.join(HERE, "out")


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest() if os.path.exists(path) else None


def original_sums():
    sums = {}
    for line in open(os.path.join(ORIGINAL, "SHA256SUMS.txt"), encoding="utf-8"):
        if line.strip():
            h, name = line.strip().split(" *", 1)
            sums[os.path.normpath(name)] = h
    return sums


def patch_files(patch_dir):
    out = {}
    for dp, _, fns in os.walk(patch_dir):
        for fn in fns:
            if fn != "patch_report.json":  # every game file the patch contains, compressed or not
                full = os.path.join(dp, fn)
                out[os.path.normpath(os.path.relpath(full, patch_dir))] = full
    return out


def exefs_files(patch_dir):
    """{name: path} of the build's code patches: the exefs folder make_patch writes beside the patch folder."""
    d = os.path.join(os.path.dirname(os.path.abspath(patch_dir)), "exefs")
    if not os.path.isdir(d):
        return {}
    return {fn: os.path.join(d, fn) for fn in sorted(os.listdir(d))
            if fn.startswith("rando_of_time") and fn.endswith(".pchtxt")}


def cheats_files(patch_dir):
    """{name: path} of the build's cheats files (the map switches): the cheats folder make_patch writes beside the
    patch folder. Longshot shows each cheat in it as a switch in the Insert menu's Mods tab."""
    import re
    d = os.path.join(os.path.dirname(os.path.abspath(patch_dir)), "cheats")
    if not os.path.isdir(d):
        return {}
    return {fn: os.path.join(d, fn) for fn in sorted(os.listdir(d)) if re.fullmatch(r"[0-9A-F]{16}[.]txt", fn)}


def switched_of(patch_dir):
    """make_patch's "switched" folder beside the patch folder: {code patch: {"files": [rel], "off": {rel: path}}}, the
    files a code patch's own mod carries on Longshot 4.0 (the patch's version) and the version the seed keeps of each
    for when that mod is off (one not in "off": the game's own)."""
    root = os.path.join(os.path.dirname(os.path.abspath(patch_dir)), "switched")
    out = {}
    for name in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        try:
            with open(os.path.join(root, name, "switched.json"), encoding="utf-8") as f:
                info = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(info, dict) and info.get("code"):
            out[info["code"]] = {"files": [os.path.normpath(r) for r in info.get("files") or []],
                                 "off": {os.path.normpath(r): os.path.join(root, name, "off", *r.split("/"))
                                         for r in info.get("off") or []}}
    return out


def seed_files(patch_dir, game):
    """({rel: path} of the seed's mod, {code patch: {rel: path}} of the files that go in its CODE_MODS mod instead).
    On Longshot 4.0 a code patch with "switched" files takes the patch's version of them to its own mod, and the seed
    gets each one's off version, or leaves it out. Elsewhere the patch is the seed, as it is."""
    files = patch_files(patch_dir)
    moved = {}
    if game:
        code = exefs_files(patch_dir)
        for name, sw in switched_of(patch_dir).items():
            if name not in CODE_MODS or name not in code or not all(rel in files for rel in sw["files"]):
                continue
            moved[name] = {rel: files[rel] for rel in sw["files"]}
            for rel in sw["files"]:
                if os.path.isfile(sw["off"].get(rel) or ""):
                    files[rel] = sw["off"][rel]
                else:
                    del files[rel]
    return files, moved


MAIN_IN_IMAGE = 0x20000  # Longshot's image.bin: the game's code from 0x80000000, main at 0x80020000


def code_built(romfs, pchtxt):
    """Is this code patch in the game Longshot built last (image.bin beside the romfs, or in the game folder's data
    on Longshot 4.0)? None when there's no image. A .pchtxt line is "OFFSET BYTES", OFFSET into main (offset_shift
    cancels the NSO header)."""
    import re
    game = game_of(romfs)
    img = game.image if game else os.path.join(os.path.dirname(os.path.normpath(romfs)), "image.bin")
    if not img:
        return None
    if not os.path.exists(img):
        return None
    with open(img, "rb") as f:
        data = f.read()
    for line in open(pchtxt, encoding="utf-8"):
        m = re.fullmatch(r"([0-9A-Fa-f]{8}) ([0-9A-Fa-f]+)", line.strip())
        if m:
            at, want = int(m.group(1), 16) + MAIN_IN_IMAGE, bytes.fromhex(m.group(2))
            if data[at:at + len(want)] != want:
                return False
    return True


def new_files_of(patch_dir, files):
    """The patch's files the game doesn't have. That's make_patch's "new_files", meaning patch_report "new" and
    not inside a pack."""
    report = os.path.join(patch_dir, "patch_report.json")
    made = {os.path.normpath(w["file"]) for w in (json.load(open(report, encoding="utf-8")).get("files", [])
                                                  if os.path.exists(report) else [])
            if w.get("new") and not w.get("inside_pack")}  # new files inside a pack travel with their pack
    return {rel for rel in files if rel in made}


def record_of(romfs, patch_dir, files=None):
    """The install record a patch makes. That's its game files and new files with their installed hashes, plus
    Longshot's size table the way install raises it (None when the patch raises nothing there)."""
    files = files or patch_files(patch_dir)
    made = new_files_of(patch_dir, files)
    state = {"patch": os.path.abspath(patch_dir),
             "files": {rel: sha(src) for rel, src in files.items() if rel not in made},
             "new_files": {rel: sha(src) for rel, src in files.items() if rel in made}}
    table = longshot_table(romfs)
    if RSTB in files and os.path.exists(table) and os.path.exists(LONGSHOT_ORIGINAL):
        new_table, n = raise_longshot_table(romfs, files[RSTB])
        if n:
            fs = Romfs(romfs, ORIGINAL)
            state["longshot_table"] = {"path": table, "sha": hashlib.sha256(new_table).hexdigest(),
                                       "content_sha": hashlib.sha256(fs.zs.decompress(new_table)).hexdigest()}
    return state


def load_state(romfs):
    if os.path.exists(STATE):
        return json.load(open(STATE, encoding="utf-8"))
    # No record, so see whether a built patch (out/<seed>/patch, or an older flat out/<seed>) is fully there in the
    # romfs, installed before we kept records. If it is, we rebuild its record, new files and Longshot's table included.
    if os.path.isdir(OUT):
        for name in sorted(os.listdir(OUT)):
            for cand in (os.path.join(OUT, name, "patch"), os.path.join(OUT, name)):
                files = patch_files(cand) if os.path.isdir(cand) else {}
                files = {r: s for r, s in files.items() if not r.split(os.sep)[0] in ("patch",)}
                if files and all(sha(os.path.join(romfs, rel)) == sha(src) for rel, src in files.items()):
                    state = record_of(romfs, cand, files)
                    lt = state.get("longshot_table")
                    if lt and sha(lt["path"]) != lt["sha"] and table_content_sha(romfs, lt["path"]) != lt["content_sha"]:
                        del state["longshot_table"]  # the live table isn't what this patch makes, so it's not ours
                    return state
    return None


def save_state(state):
    if state is None:
        if os.path.exists(STATE):
            os.remove(STATE)
    else:
        with open(STATE, "w", encoding="utf-8") as f:
            f.write(json.dumps(state, indent=1))


RSTB = os.path.normpath("System/Resource/ResourceSizeTable.Product.111.Nin_Ounce_NVN2.rsizetable.zs")
LONGSHOT_ORIGINAL = os.path.join(ORIGINAL, "_longshot", "prompts", "rsizetable.zs")


def longshot_table(romfs):
    return os.path.join(os.path.dirname(os.path.normpath(romfs)), "prompts", "rsizetable.zs")


def table_content_sha(romfs, path):
    """SHA256 of Longshot's size table, decompressed. A Longshot update can rewrite the file with the same entries
    but different compression, so we go by the content to tell whether it's still what we installed."""
    fs = Romfs(romfs, ORIGINAL)
    return hashlib.sha256(fs.zs.decompress(open(path, "rb").read())).hexdigest()


def raise_longshot_table(romfs, patch_rstb):
    """Longshot's size table with every entry the patch raised (over the game's table) raised to match.
    Returns (bytes to write, number of entries raised)."""
    fs = Romfs(romfs, ORIGINAL)
    if not os.path.exists(LONGSHOT_ORIGINAL):
        os.makedirs(os.path.dirname(LONGSHOT_ORIGINAL), exist_ok=True)
        shutil.copyfile(longshot_table(romfs), LONGSHOT_ORIGINAL)
    raw = open(LONGSHOT_ORIGINAL, "rb").read()
    ls = Restbl(fs.zs.decompress(raw))
    game = Restbl(fs.zs.decompress(open(os.path.join(ORIGINAL, RSTB), "rb").read()))
    ours = Restbl(fs.zs.decompress(open(patch_rstb, "rb").read()))
    n = 0
    for table in ("crc", "names"):
        mine, base, theirs = getattr(ours, table), getattr(game, table), getattr(ls, table)
        for key, size in mine.items():
            if size > base.get(key, 0) and size > theirs.get(key, 0):
                theirs[key] = size
                n += 1
    n += fit_longshot_served(romfs, fs, ls, game)
    return fs.zs.compress(ls.dump(), fs.zs.dict_id(raw)), n


def fit_table_to_texts(romfs):
    """For when there's no patch table to merge. Raises Longshot's live table where its text copies don't fit, and
    the saved base copy the same way (it only gains room), so the next install still recognises the live table as
    the original."""
    table = longshot_table(romfs)
    if not os.path.exists(table):
        return
    fs = Romfs(romfs, ORIGINAL)
    game = Restbl(fs.zs.decompress(open(os.path.join(ORIGINAL, RSTB), "rb").read()))
    same = os.path.exists(LONGSHOT_ORIGINAL) and sha(table) == sha(LONGSHOT_ORIGINAL)
    for path in [table] + ([LONGSHOT_ORIGINAL] if same else []):
        raw = open(path, "rb").read()
        ls = Restbl(fs.zs.decompress(raw))
        if fit_longshot_served(romfs, fs, ls, game):
            open(path, "wb").write(fs.zs.compress(ls.dump(), fs.zs.dict_id(raw)))
            if path == table:
                print(f"  raised    Longshot's text entries in {table}")


def fit_longshot_served(romfs, fs, ls, game):
    """Raises Longshot's entries for the files Longshot serves from its own folders instead of RomFS, so each fits
    its file plus the game's margin for that file. Those files are its texts,
    <game folder>/texts/<lang>.product.110.sarc.zs for Mals/<Lang>.Product.110.sarc. A Longshot update rebuilt its
    texts bigger, so a table rebuilt from an older saved copy had every text entry short and the game crashed at
    boot making its message heap."""
    import glob
    n = 0
    texts = os.path.join(os.path.dirname(os.path.normpath(romfs)), "texts")
    for path in sorted(glob.glob(os.path.join(texts, "*.product.110.sarc.zs"))):
        lang = os.path.basename(path).split(".")[0]
        key = f"Mals/{lang[:2].upper()}{lang[2:]}.Product.110.sarc"
        try:
            vanilla = len(fs.read(key + ".zs"))
        except OSError:
            continue
        margin = max((game.get(key) or vanilla) - vanilla, 0)
        need = (len(fs.zs.decompress(open(path, "rb").read())) + margin + 31) & ~31
        if (ls.get(key) or 0) < need:
            ls.set(key, need)
            n += 1
    return n


PC_TEXT = os.path.join(HERE, "data", "longshot_pc_text.json")
LONGSHOT_TEXTS_ORIGINAL = os.path.join(ORIGINAL, "_longshot", "texts")


def longshot_texts(romfs):
    game = game_of(romfs)
    if game:
        return game.texts or ""
    return os.path.join(os.path.dirname(os.path.normpath(romfs)), "texts")


def derive_pc_text(romfs):
    """Works out Longshot's PC wording on the player's machine, since the release ships no game text and so no
    data/longshot_pc_text.json. It's every message of the on-screen UI text (LayoutMsg/, where Longshot's changes
    are, the microphone help line) that differs between Longshot's copy and the game's text. Longshot's copy is
    the one we first saw, kept in ./original/_longshot/texts. Only LayoutMsg, because a seed never edits it, so
    an old seed's text can't be mistaken for Longshot's."""
    import glob
    import msbt
    from romtools import sarc_files
    fs = Romfs(romfs, ORIGINAL)
    out = {}
    for path in sorted(glob.glob(os.path.join(longshot_texts(romfs), "*.product.110.sarc.zs"))):
        name = os.path.basename(path)
        # Longshot 4.0 keeps its copies in the game folder, where we never write: they're its own as they are
        keep = path if game_of(romfs) else os.path.join(LONGSHOT_TEXTS_ORIGINAL, name)
        lang = name.split(".")[0]
        lang = f"{lang[:2].upper()}{lang[2:]}"
        try:
            theirs = sarc_files(fs.zs.decompress(open(keep if os.path.exists(keep) else path, "rb").read()))
            ours = sarc_files(fs.read(f"Mals/{lang}.Product.110.sarc.zs"))
        except Exception:  # noqa: BLE001 - a language Longshot has and the game hasn't: nothing to carry over
            continue
        for f, data in theirs.items():
            if not f.startswith("LayoutMsg/") or f not in ours or ours[f] == data:
                continue
            a, b = msbt.Msbt(data), msbt.Msbt(ours[f])
            for label in a.labels:
                if label in b and a.markup(label) != b.markup(label):
                    out.setdefault(lang, {}).setdefault(f, {})[label] = a.markup(label)
    return out


def write_longshot_texts(romfs, files=None):
    """Longshot serves its own copy of every language's text (<game folder>/texts/<lang>.product.110.sarc.zs) instead
    of RomFS Mals/<Lang>.Product.110.sarc.zs. Its copies are the RomFS text as it was when Longshot was last built,
    plus a few PC changes of its own (data/longshot_pc_text.json, the microphone help line). That means they can
    show an older seed's hints. So we write each language's copy here from the patch's text with those changes
    applied.
    `files` is the patch's {rel: path}, and with None or no Mals in it we use the original text.
    Longshot's own copies are kept once in ./original/_longshot/texts. Returns the number of files written."""
    import glob
    import msbt
    from romtools import sarc_files, sarc_write
    fs = Romfs(romfs, ORIGINAL)
    # Longshot's own copies, kept once. A copy that's neither the kept one nor what we last wrote was rewritten by a
    # Longshot update (one rebuilt its texts), so the kept one gets refreshed before anything uses it
    written_path = os.path.join(LONGSHOT_TEXTS_ORIGINAL, "written.json")
    written = json.load(open(written_path, encoding="utf-8")) if os.path.exists(written_path) else {}
    for path in sorted(glob.glob(os.path.join(longshot_texts(romfs), "*.product.110.sarc.zs"))):
        name = os.path.basename(path)
        keep = os.path.join(LONGSHOT_TEXTS_ORIGINAL, name)
        # Only once a write of ours is on record. An install from before the record existed left a seed's text
        # there, and that mustn't be taken for Longshot's own.
        stale = name in written and sha(path) not in (sha(keep), written[name])
        if not os.path.exists(keep) or stale:
            if stale:
                print(f"  note      {path} changed outside the randomizer (a Longshot update?): kept as Longshot's own")
            os.makedirs(LONGSHOT_TEXTS_ORIGINAL, exist_ok=True)
            shutil.copyfile(path, keep)
    pc = json.load(open(PC_TEXT, encoding="utf-8"))["messages"] if os.path.exists(PC_TEXT) else derive_pc_text(romfs)
    n = 0
    for path in sorted(glob.glob(os.path.join(longshot_texts(romfs), "*.product.110.sarc.zs"))):
        name = os.path.basename(path)
        keep = os.path.join(LONGSHOT_TEXTS_ORIGINAL, name)
        lang = name.split(".")[0]
        rel = os.path.normpath(f"Mals/{lang[:2].upper()}{lang[2:]}.Product.110.sarc.zs")
        src = (files or {}).get(rel)
        data = fs.zs.decompress(open(src, "rb").read()) if src else fs.read(rel.replace(os.sep, "/"))
        members = sarc_files(data)
        for msg_file, labels in pc.get(f"{lang[:2].upper()}{lang[2:]}", {}).items():
            m = msbt.Msbt(members[msg_file])
            for label, markup in labels.items():
                m.set_markup(label, markup)
            members[msg_file] = m.dump()
        raw = open(keep, "rb").read()
        new = fs.zs.compress(sarc_write(members), fs.zs.dict_id(raw))
        if not os.path.exists(path) or open(path, "rb").read() != new:
            open(path, "wb").write(new)
            n += 1
        written[name] = hashlib.sha256(new).hexdigest()
    if written:
        with open(written_path, "w", encoding="utf-8") as f:
            f.write(json.dumps(written, indent=1, sort_keys=True))
    return n


def restore_problems(romfs, state, sums):
    """Why restoring `state` would leave a mixed game folder. [] means every recorded file is the original or what
    the record installed. An interrupted install leaves some of each, and both are fine."""
    out = []
    for rel, h in (state or {}).get("new_files", {}).items():
        cur = sha(os.path.join(romfs, rel))
        if cur is not None and cur != h:
            out.append(f"{rel} is not what was installed")
    for rel, h in (state or {}).get("files", {}).items():
        cur = sha(os.path.join(romfs, rel))
        if cur != sums.get(rel) and cur != h:
            out.append(f"{rel} is neither the original nor what was installed")
        if cur != sums.get(rel) and not os.path.exists(os.path.join(ORIGINAL, rel)):
            out.append(f"{rel}: no original copy in {ORIGINAL}")
    return out


def longshot_table_state(romfs, state):
    """'original', 'installed' (what `state` raised it to) or 'other' (a Longshot update's own table)."""
    lt = (state or {}).get("longshot_table")
    path = (lt or {}).get("path") or longshot_table(romfs)
    if not os.path.exists(path) or not os.path.exists(LONGSHOT_ORIGINAL) or sha(path) == sha(LONGSHOT_ORIGINAL):
        return "original"
    if lt and (sha(path) == lt["sha"] or (lt.get("content_sha") and lt["content_sha"] == table_content_sha(romfs, path))):
        return "installed"
    return "other"


def adopt_longshot_table(romfs):
    """A Longshot update rewrote its size table, so keep the new one as Longshot's original (the old saved copy
    would take its new entries away). That way install and restore carry on instead of stopping for good."""
    table = longshot_table(romfs)
    shutil.copyfile(table, LONGSHOT_ORIGINAL)
    print(f"  note      {table} changed outside the randomizer (a Longshot update?): kept as Longshot's original")


def restore(romfs, state, sums):
    """Puts back the files `state` installed. Everything gets checked first, so either the whole folder goes back
    or nothing is touched."""
    if not state:
        return
    problems = restore_problems(romfs, state, sums)
    if problems:
        sys.exit("Stopped, nothing changed: " + "; ".join(problems[:5]) + " (was Longshot rebuilt? Reinstall "
                 "Longshot's game files, then delete " + STATE + ")")
    lt = state.get("longshot_table")
    ts = longshot_table_state(romfs, state)
    if ts == "installed":
        shutil.copyfile(LONGSHOT_ORIGINAL, lt["path"])
        print(f"  restored  {lt['path']}")
    elif ts == "other":
        adopt_longshot_table(romfs)
    for rel, h in state.get("new_files", {}).items():  # files the game doesn't have get removed
        dst = os.path.join(romfs, rel)
        if os.path.exists(dst):
            os.remove(dst)
            print(f"  removed   {rel}")
    for rel, h in state["files"].items():
        dst = os.path.join(romfs, rel)
        if sha(dst) == sums.get(rel):
            continue
        shutil.copyfile(os.path.join(ORIGINAL, rel), dst)
        print(f"  restored  {rel}")


MOD_NAME = "Rando of Time"  # the app's ModName, one folder name on every target
MOD_RECORD = "rando-of-time.json"  # the patch and each file's hash (status, the seed the app names)
MOD_LIST = "randomizer_files.txt"  # the app's list of the files it wrote (ReplaceMod / RemoveMod)
MOD_TOML = "mod.toml"  # Longshot's own mod details (mod_toml)
# The names from before the rename to Rando of Time. A seed installed under them is still found by mod-status,
# and mod-install / mod-remove take it out, so the old folder never stays behind as a second mod.
OLD_MOD_NAMES = ("OoT Remake Randomizer",)
OLD_MOD_RECORDS = ("remake-rando.json",)


# Longshot 4.0: the code patches that get a mod of their own, {patch file: (folder, name, what it does, whether it
# needs its "switched" files)}. Its id is local/<folder>. Its mod.toml never changes with the seed, since Longshot
# asks again about a mod whose mod.toml changed (CODE_MOD_VERSION only moves with these texts). One that needs its
# files stays in the seed's mod when the seed has none (one made before they were split off).
CODE_MODS = {
    "rando_of_time_gear_wheel.pchtxt": (
        "rando-of-time-wheels", "Rando of Time: D-pad wheels",
        "The gear wheels holding the D-pad opens in your Rando of Time seed. Switch it off and holding the D-pad "
        "switches your gear straight away instead. Takes effect the next time the game starts.", True),
    "rando_of_time_unequip.pchtxt": (
        "rando-of-time-unequip", "Rando of Time: unequip",
        "In your Rando of Time seed, picking the sword or shield you have on in the Equipment menu takes it off. "
        "Switch it off and the menu works the game's way. Takes effect the next time the game starts.", False),
    "rando_of_time_file_card.pchtxt": (
        "rando-of-time-file-card", "Rando of Time: file-select card",
        "In your Rando of Time seed, the save card on the file-select screen shows the Medallions' background as soon "
        "as you have one, whatever order you got them in. Switch it off and the card goes by how many stones and "
        "Medallions you have, the game's way. Takes effect the next time the game starts.", False),
}
CODE_MOD_VERSION = "1.0.0"


def code_mod_toml(name):
    """The mod.toml of CODE_MODS[name]'s mod. order = "last": it loads after the seed, so its files win over the
    seed's."""
    folder, title, about, _ = CODE_MODS[name]

    def q(v):
        return json.dumps(v, ensure_ascii=False)
    return (f"id = {q('local/' + folder)}\nname = {q(title)}\nversion = {q(CODE_MOD_VERSION)}\n"
            f"description = {q(about)}\nlicense = \"MIT\"\norder = \"last\"\npermissions = [\"exefs\"]\n")


def code_mod_dirs(game):
    """Longshot 4.0: {patch file: its mod's folder} in the profile, there or not."""
    return {name: os.path.join(game.mods, folder) for name, (folder, _, _, _) in CODE_MODS.items()}


def foreign_code_mods(game):
    """CODE_MODS folders in the profile that we didn't make (no record of ours in them): left alone, and the install
    stops rather than write over them."""
    return [d for d in code_mod_dirs(game).values()
            if os.path.lexists(d) and not os.path.isfile(os.path.join(d, MOD_RECORD))]


def own_code(game, code, moved):
    """The seed's code patches that go in CODE_MODS mods ({name: path}): on Longshot 4.0, the ones that need no files
    and the ones the seed has its files for (seed_files)."""
    return {n: p for n, p in code.items() if game and n in CODE_MODS and (not CODE_MODS[n][3] or n in moved)}


def place_code_mods(game, own, moved):
    """Longshot 4.0: puts each code patch of `own` in its mod (exefs/<name>, its files of `moved` in romfs, the
    mod.toml and our record), and takes out the CODE_MODS mods the seed doesn't have, lines and all. Their lines are
    list_code_mods'. Returns {name: {"id", "folder", "sha", "files"}} of the ones placed."""
    import longshot_game
    placed = {}
    for name, d in code_mod_dirs(game).items():
        folder = os.path.basename(d)
        mid = "local/" + folder
        if os.path.isdir(d):
            shutil.rmtree(d)
        if name not in own:
            if longshot_game.drop_mod(game, mid):
                print(f"  removed   {CODE_MODS[name][1]} (this seed doesn't have it), and its line in the Mods list")
            continue
        raw = open(own[name], "rb").read()
        os.makedirs(os.path.join(d, "exefs"))
        with open(os.path.join(d, "exefs", name), "wb") as f:
            f.write(raw)
        info = {"id": mid, "folder": folder, "sha": hashlib.sha256(raw).hexdigest(), "files": {}}
        for rel, src in sorted((moved.get(name) or {}).items()):
            data = open(src, "rb").read()
            dst = os.path.join(d, "romfs", rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as f:
                f.write(data)
            info["files"][rel.replace(os.sep, "/")] = hashlib.sha256(data).hexdigest()
        with open(os.path.join(d, MOD_TOML), "w", encoding="utf-8", newline="\n") as f:
            f.write(code_mod_toml(name))
        with open(os.path.join(d, MOD_RECORD), "w", encoding="utf-8") as f:
            f.write(json.dumps(dict(info, code=name), indent=1))
        placed[name] = info
    return placed


def list_code_mods(game, placed):
    """Their lines in the Mods list, just under the seed's (where they were, switched as you left them; a new one on).
    """
    import longshot_game
    for info in placed.values():
        longshot_game.set_mod(game, info["id"], info["folder"], after=longshot_game.MOD_ID)


def remove_code_mods(game):
    """Longshot 4.0: takes out the CODE_MODS mods we put in the profile, lines and all. True when one was there."""
    import longshot_game
    removed = False
    for name, d in code_mod_dirs(game).items():
        if os.path.isdir(d) and os.path.isfile(os.path.join(d, MOD_RECORD)):
            shutil.rmtree(d)
            print(f"  removed   {d}")
            removed = True
        if not os.path.lexists(d) and longshot_game.drop_mod(game, "local/" + os.path.basename(d)):
            print(f"  removed   the line of {CODE_MODS[name][1]} in Longshot's Mods list")
            removed = True
    return removed


# Longshot 4.0: the seed's mod.toml and script. Like the code mods' ones, they don't change from seed to seed (only
# with the map switches an app version has), so your yes in Longshot for a seed's code carries over to the next seed
# with the same code.
MAIN_MOD_VERSION = "1.0.0"
MAIN_JS = "main.js"
MAP_SWITCH = "[Map: hide "


def map_switches(name, text, code):
    """The map tracker's switches in a cheats file make_patch wrote (`name` its file name, the first 16 digits of the
    game build's id; `code` the seed's code patches, {name: path}):
    {"build" (the whole id, from the @nsobid line of a code patch for that build: Longshot wants all of it in a
    mod.toml), "table" (its guest address), "size", "groups": [(setting id, name, [IconType])]}, or None when the
    text isn't that or no code patch is for that build. Each [Map: hide <name>] cheat writes 1 at HIDE_PENDING + its
    IconTypes, and the always-on cheat at the end copies HIDE_PENDING (the addresses it loads) into HIDE_TABLE (the
    ones it stores at), 8 bytes a step. Cheat addresses count from main, which is at MAIN_IN_IMAGE in the code image
    (from 0x80000000)."""
    import re
    build = None
    for src in (code or {}).values():
        with open(src, encoding="utf-8", errors="replace") as f:
            m = re.match(r"@nsobid-([0-9a-fA-F]{16,64})\s*$", f.readline())
        if m and m.group(1).lower().startswith(os.path.splitext(name)[0].lower()):
            build = m.group(1).lower()
    if not build:
        return None
    groups, loads, stores, cur = [], [], [], None
    for line in text.splitlines():
        s = line.strip()
        if s.startswith(MAP_SWITCH) and s.endswith("]"):
            cur = [s[len(MAP_SWITCH):-1], []]
            groups.append(cur)
        elif s and s[0] in "[{":
            cur = None if s[0] == "[" else "copy"
        else:
            w = s.split()
            if cur == "copy" and len(w) == 2 and w[0] in ("58010000", "A8100400"):
                (loads if w[0] == "58010000" else stores).append(int(w[1], 16))
            elif isinstance(cur, list) and len(w) == 3 and w[0] == "01000000" and w[2] == "00000001":
                cur[1].append(int(w[1], 16))
    def steps(addrs):  # 8 bytes apart, one after another
        return sorted(addrs) == list(range(min(addrs), min(addrs) + 8 * len(addrs), 8))
    if not groups or not loads or len(loads) != len(stores) or not steps(loads) or not steps(stores):
        return None
    size, out, seen = 8 * len(loads), [], set()
    for title, addrs in groups:
        types = sorted({a - min(loads) for a in addrs})
        sid = "hide_" + re.sub(r"[^a-z0-9]+", "_", re.sub(r"\(.*?\)", "", title.lower())).strip("_")
        if not types or not 0 <= types[0] <= types[-1] < size or sid in seen or len(sid) > 64:
            return None
        seen.add(sid)
        out.append((sid, title, types))
    return {"build": build, "table": 0x80000000 + MAIN_IN_IMAGE + min(stores),
            "size": size, "groups": out}


def main_mod_js(switches):
    """The seed's script: the map tracker's switches (the mod's settings) into the table its code reads."""
    groups = "\n".join(f"  [{json.dumps(sid)}, {json.dumps(types)}]," for sid, _, types in switches["groups"])
    return f"""// Rando of Time: the map tracker's switches. Each of this mod's settings hides a group of icons on
// the game's map and minimap: the seed's map code hides an icon whose type has its byte set in a table of
// {switches["size"]} bytes, and this writes that table when the game starts and whenever a switch changes.
import settings from "longshot/settings";
import memory from "longshot/memory";

const TABLE = 0x{switches["table"]:x};
const GROUPS = [
{groups}
];

function apply() {{
  const table = new Uint8Array({switches["size"]});
  for (const [id, types] of GROUPS) {{
    if (settings.get(id)) for (const t of types) table[t] = 1;
  }}
  memory.write(TABLE, table);
}}

apply();
settings.changed.on(apply);
"""


def main_mod_toml(has_code, switches):
    """Longshot 4.0's mod.toml for the seed's folder (see "Longshot 4.0" above). switches: map_switches' or None."""
    import longshot_game

    def q(v):
        return json.dumps(v, ensure_ascii=False)  # a TOML basic string is a JSON string for everything we write
    about = "Your Rando of Time seed." + (" Its settings hide groups of icons on the game's map and minimap: the map "
                                          "tracker's switches." if switches else "")
    perms = (["exefs"] if has_code else []) + (["memory.write"] if switches else [])
    out = (f"id = {q(longshot_game.MOD_ID)}\nname = {q(MOD_NAME)}\nversion = {q(MAIN_MOD_VERSION)}\n"
           f"description = {q(about)}\nlicense = \"MIT\"\norder = \"last\"\n")
    if switches:
        out += f"api = \"0.1\"\nruntime = \"js\"\nentry = {q(MAIN_JS)}\n"
    if perms:
        out += f"permissions = [{', '.join(q(p) for p in perms)}]\n"
    if switches:
        out += f"\n[game]\nbuilds = [{q(switches['build'])}]\n"
    for sid, title, _ in (switches or {}).get("groups") or []:
        out += (f"\n[[settings]]\nid = {q(sid)}\ntype = \"toggle\"\nlabel = {q('Map: hide ' + title)}\n"
                f"default = false\nhelp = {q('Hides the icons of ' + title + ' on the map and the minimap.')}\n")
    return out


def game_of(romfs):
    """Longshot 4.0's game (tools/longshot_game.py) when romfs is our game files folder for it, else None."""
    import longshot_game
    return longshot_game.of_romfs(romfs)


def mod_dir(romfs):
    """<game folder>/mods/Rando of Time (the game folder holds romfs, bin and mods), or on Longshot 4.0
    <profile>/mods/rando-of-time."""
    game = game_of(romfs)
    if game:
        import longshot_game
        return os.path.join(game.mods, longshot_game.MOD_FOLDER)
    return os.path.join(os.path.dirname(os.path.normpath(romfs)), "mods", MOD_NAME)


# what the launcher's copy of our 3.x mod holds (it copies these and writes its own mod.toml and mod.json)
IMPORTED_PARTS = {"romfs", "exefs", "cheats", "mod.toml", "mod.json", MOD_RECORD, MOD_LIST, "seed.txt"}


def imported_copies(game):
    """Longshot 4.0: the profile's mod folders other than ours that are the launcher's copy of a seed we installed
    on 3.x: its mod.toml gives our id and name, and it holds nothing but a mod's parts and our files."""
    import longshot_game
    import mod_merge
    out = []
    try:
        names = sorted(os.listdir(game.mods))
    except OSError:
        return out
    for n in names:
        d = os.path.join(game.mods, n)
        if n == longshot_game.MOD_FOLDER or not os.path.isdir(d) or os.path.islink(d):
            continue
        if longshot_game.manifest_id(d) == longshot_game.MOD_ID and mod_merge.toml_value(d, "name") == MOD_NAME \
                and set(os.listdir(d)) <= IMPORTED_PARTS:
            out.append(d)
    return out


def mod_dirs(romfs):
    """The mod folder, then the ones under the old names (on Longshot 4.0, the launcher's copies of a 3.x seed)."""
    game = game_of(romfs)
    if game:
        return [mod_dir(romfs)] + imported_copies(game)
    mods = os.path.dirname(mod_dir(romfs))
    return [mod_dir(romfs)] + [os.path.join(mods, name) for name in OLD_MOD_NAMES]


def old_seeds(game):
    """Longshot 4.0: seeds in the player's other profiles, put there before we had our own (mods/rando-of-time with
    our record, or the launcher's copy of a 3.x seed), as [(that profile's Game, the folder)]."""
    import longshot_game
    out = []
    for p in longshot_game.profiles_of(game.home):
        if os.path.normcase(os.path.abspath(p)) == os.path.normcase(game.profile):
            continue
        g = longshot_game.Game(game.home, p)
        d = os.path.join(g.mods, longshot_game.MOD_FOLDER)
        if os.path.isdir(d) and not os.path.islink(d) and (record_path(d) or os.path.exists(os.path.join(d, MOD_LIST))):
            out.append((g, d))
        out += [(g, c) for c in imported_copies(g)]
    return out


def old_seed_on(game):
    """Is our seed switched on in that profile's Mods list (so the profile plays it, not the game as it is)?"""
    import longshot_game
    prof = longshot_game._json(os.path.join(game.profile, "profile.json"))
    return longshot_game.MOD_ID in longshot_game._on_ids(prof if isinstance(prof, dict) else {})


def remove_old_seeds(game):
    """Longshot 4.0: takes out the seeds in the player's other profiles (old_seeds), with their lines in those
    profiles' Mods lists. The profiles stay, saves and all. True when there was one."""
    import longshot_game
    removed = False
    for g, d in old_seeds(game):
        shutil.rmtree(d)
        print(f"  removed   {d}")
        if longshot_game.drop_mod(g, longshot_game.MOD_ID):
            print(f"  removed   its line in the Mods list of your {profile_name(g)} profile")
        removed = True
    return removed


def profile_name(game):
    """The profile's name in the launcher."""
    import longshot_game
    prof = longshot_game._json(os.path.join(game.profile, "profile.json"))
    return prof.get("name") if isinstance(prof, dict) and prof.get("name") else os.path.basename(game.profile)


def record_path(d):
    """The install record in mod folder `d` (under its old name too), or None."""
    for name in (MOD_RECORD,) + OLD_MOD_RECORDS:
        if os.path.exists(os.path.join(d, name)):
            return os.path.join(d, name)
    return None


def installed_mod_dir(romfs):
    """The folder holding the installed seed: the mod folder, else one under an old name, else the mod folder."""
    for d in mod_dirs(romfs):
        if record_path(d) or os.path.exists(os.path.join(d, MOD_LIST)):
            return d
    return mod_dir(romfs)


# The game's program: longshot.exe, and longshot-game.exe in the builds Longshot's newer builder makes. The launcher
# (LongshotLauncher.exe) isn't the game and can stay open.
GAME_EXES = ("longshot.exe", "longshot-game.exe")


def game_running():
    """True while Longshot's game runs (Windows), since mods are read when it starts and its files may be in use.
    REMAKE_IGNORE_RUNNING=1 is for the app's tests on a scratch copy of a game folder while the real game runs
    (RandoOfTime.exe --ignore-running, --selftest ... --longshot)."""
    if os.name != "nt" or os.environ.get("REMAKE_IGNORE_RUNNING") == "1":
        return False
    import subprocess
    out = subprocess.run(["tasklist", "/NH", "/FO", "CSV"], capture_output=True, text=True).stdout.lower()
    return any(f'"{exe}"' in out for exe in GAME_EXES)


def mod_toml(patch_dir, has_code):
    """Longshot's mod.toml for the seed's folder. Newer Longshot builds read a mod's id, name, version and description
    from it (and a mod with an exefs folder asks for that permission there); the older ones go by the folder alone and
    don't mind the file. The id is the one Longshot makes from our folder name, so the two always agree."""
    import mod_merge
    from rando_version import VERSION
    seed = None
    try:
        seed = json.load(open(os.path.join(os.path.dirname(os.path.abspath(patch_dir)), "seed.json"),
                              encoding="utf-8")).get("seed")
    except Exception:
        pass
    about = (f"Rando of Time seed{f' {seed}' if seed else ''}, built with Rando of Time {VERSION}. Keep it at the "
             f"bottom of the Mods list so its files win over your other mods.")

    def q(v):
        return json.dumps(v, ensure_ascii=False)  # a TOML basic string is a JSON string for everything we write
    out = (f"id = {q(mod_merge.mod_id(MOD_NAME))}\nname = {q(MOD_NAME)}\nversion = {q(VERSION)}\n"
           f"description = {q(about)}\n")
    return out + ('permissions = ["exefs"]\n' if has_code else "")


def pc_worded(fs, rel, raw, pc):
    """A patch text file (Mals/<Lang>.Product.110.sarc.zs, compressed) with Longshot's PC wording applied and
    compressed again with the same dictionary. `pc` is data/longshot_pc_text.json's "messages". You get `raw`
    back unchanged when the language has no PC change."""
    import msbt
    from romtools import sarc_files, sarc_write
    lang = os.path.basename(rel).split(".")[0]
    changes = pc.get(lang) or {}
    if not changes:
        return raw
    members = sarc_files(fs.zs.decompress(raw))
    for msg_file, labels in changes.items():
        if msg_file not in members:
            continue
        m = msbt.Msbt(members[msg_file])
        for label, markup in labels.items():
            if label in m.labels:
                m.set_markup(label, markup)
        members[msg_file] = m.dump()
    return fs.zs.compress(sarc_write(members), fs.zs.dict_id(raw))


def mod_record(romfs):
    path = record_path(installed_mod_dir(romfs))
    return json.load(open(path, encoding="utf-8")) if path else None


def mod_remove(romfs, everywhere=False):
    """Deletes the randomizer's mod folder and one left under an old name, but only folders holding our record (or,
    on Longshot 4.0, the launcher's copy of our 3.x seed). everywhere: on Longshot 4.0 the seeds in the player's other
    profiles too (old_seeds), with their lines in those profiles' Mods lists."""
    removed = False
    game = game_of(romfs)
    copies = imported_copies(game) if game else []
    for d in mod_dirs(romfs):
        if not os.path.isdir(d):
            continue
        if record_path(d) is None and not os.path.exists(os.path.join(d, MOD_LIST)) and d not in copies:
            if d == mod_dir(romfs):
                sys.exit(f"Stopped, nothing changed: {d} has no {MOD_RECORD} or {MOD_LIST}: not a folder the "
                         f"randomizer wrote")
            continue  # a folder with an old name that isn't ours: leave it alone
        shutil.rmtree(d)
        print(f"  removed   {d}")
        removed = True
    if game and everywhere:  # (an install keeps them: their lines hold your switches)
        removed = remove_code_mods(game) or removed
        removed = remove_old_seeds(game) or removed
    return removed


MAX_PATH = 260  # Windows' classic path limit in UTF-16 units, the end of string included


def long_paths(d, files):
    """(how many, the longest) of the mod's files whose full path in `d` would be MAX_PATH units or more, else None."""
    full = [os.path.abspath(os.path.join(d, "romfs", rel)) for rel in files]
    bad = [p for p in full if len(p.encode("utf-16-le")) // 2 >= MAX_PATH]
    return (len(bad), max(bad, key=len)) if bad else None


def mod_install(romfs, patch_dir, sums, merge=True, take_out_old=False):
    """Installs `patch_dir` as Longshot's mod (see "As a mod" in the module docstring). take_out_old: on Longshot 4.0
    the seeds an older version put in the player's other profiles come out once this one is in (old_seeds)."""
    if game_running():
        sys.exit("Stopped, nothing changed: Longshot's game is running (close it first: mods are read at its start)")
    import longshot_game
    four = game_of(romfs)  # Longshot 4.0: the seed goes to our own profile, made below if it isn't there yet
    files, moved = seed_files(patch_dir, four)
    too_long = long_paths(os.path.join(longshot_game.planned_profile(four.home), "mods", longshot_game.MOD_FOLDER)
                          if four else mod_dir(romfs), files)
    if too_long:
        n, longest = too_long
        sys.exit(f"Stopped, nothing changed: {n} of the mod's files would get a path of {MAX_PATH} characters or more "
                 f"(the longest is {len(longest)}: {longest}). Windows and some emulators can't open those, and the "
                 f"game stops when it needs one. Move Longshot's folder closer to the drive root (like E:\\Longshot) "
                 f"and install again.")
    game = game_of(romfs)
    if game and longshot_game.is_ours(game.profile) and foreign_code_mods(game):
        sys.exit(f"Stopped, nothing changed: {foreign_code_mods(game)[0]} is there and has no {MOD_RECORD}: not a "
                 f"folder the randomizer wrote")
    made = None
    if game and not longshot_game.is_ours(game.profile):  # our own profile, made now that nothing stops the install
        made = longshot_game.make_profile(game.home)
        game = game_of(romfs)
    elif game and longshot_game.give_version(game):
        print(f"  the {longshot_game.PROFILE_NAME} profile now plays your Default's Longshot version, so the launcher "
              f"won't build a second copy of Longshot for it")
    state =None if game else load_state(romfs)  # Longshot 4.0 never had a patch in its game files
    if state:  # a patch installed the old way comes off first, so the RomFS under the mod is the original
        problems = restore_problems(romfs, state, sums)
        if problems:
            sys.exit("Stopped, nothing changed: " + "; ".join(problems[:5]))
        restore(romfs, state, sums)
        save_state(None)
        n_texts = write_longshot_texts(romfs)
        if n_texts:
            print(f"  wrote     {n_texts} of Longshot's text files from the original text")
        fit_table_to_texts(romfs)
        print("  restored  the patch installed in the game files (it is a mod from now on)")
    mod_remove(romfs)
    d = mod_dir(romfs)
    fs = Romfs(romfs, ORIGINAL)
    # Longshot's PC wording. We use the project's copy, or work it out from the player's game since the release
    # ships no game text
    pc = json.load(open(PC_TEXT, encoding="utf-8"))["messages"] if os.path.exists(PC_TEXT) else derive_pc_text(romfs)
    record = {"patch": os.path.abspath(patch_dir), "complete": False, "files": {}}
    os.makedirs(d)
    with open(os.path.join(d, MOD_RECORD), "w", encoding="utf-8") as f:
        f.write(json.dumps(record, indent=1))
    merged, merge_lines = {}, []
    if merge:  # other mods' changes to the files the seed shares with them (tools/mod_merge.py)
        import mod_merge
        by_rel = {rel.replace(os.sep, "/"): src for rel, src in files.items()}
        try:
            report, merged, sizes = mod_merge.merge(romfs, os.path.basename(d), set(by_rel),
                                                    lambda r: open(by_rel[r], "rb").read())
            if sizes and mod_merge.TABLE in by_rel:
                merged[mod_merge.TABLE], n_raised = mod_merge.raise_table(open(by_rel[mod_merge.TABLE], "rb").read(),
                                                                          fs, sizes)
                report["raised"] = n_raised
                report["merged"][mod_merge.TABLE] = []  # its entries raised for the merged files
            merge_lines = mod_merge.lines(report)
            if report["mods"] or report["seeds"]:
                record["merge"] = {k: report[k] for k in ("mods", "seeds", "off", "below", "merged", "log")}
        except Exception as e:  # the seed still goes in, just without the other mods' changes
            merged = {}
            merge_lines = [f"  WARNING  merging with your other mods failed ({type(e).__name__}: {e}), so the seed "
                           f"is in without their changes to the files it shares with them"]
    # Longshot draws your pad's buttons on the game's own UI files only, so the seed's copies get them here
    # (tools/longshot_prompts.py)
    import longshot_prompts
    common = {rel.replace(os.sep, "/"): src for rel, src in files.items()
              if rel.replace(os.sep, "/") in (longshot_prompts.BNTX, longshot_prompts.BLARC)}
    buttons, button_lines = {}, []
    if common:
        try:
            buttons, button_lines, info = longshot_prompts.bake(
                romfs, {r: merged.get(r) or open(src, "rb").read() for r, src in common.items()}, fs.zs, game=game)
            if info:
                record["prompts"] = info
        except Exception as e:  # the seed still goes in, with the Switch's buttons on those screens
            buttons, button_lines = {}, [f"  WARNING  setting your pad's button icons failed ({type(e).__name__}: "
                                         f"{e}), so the game shows the Switch's buttons where the seed changed "
                                         f"the UI's files"]
    for rel, src in sorted(files.items()):
        dst = os.path.join(d, "romfs", rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        raw = buttons.get(rel.replace(os.sep, "/")) or merged.get(rel.replace(os.sep, "/")) or open(src, "rb").read()
        if os.path.normpath(rel).startswith("Mals" + os.sep) and rel.endswith(".Product.110.sarc.zs"):
            raw = pc_worded(fs, rel, raw, pc)
        open(dst, "wb").write(raw)
        record["files"][rel.replace(os.sep, "/")] = hashlib.sha256(raw).hexdigest()
    every_code = exefs_files(patch_dir)  # code patches: Longshot's Builder applies them when it builds the game
    own = own_code(game, every_code, moved)  # 4.0: some in mods of their own
    code = {n: p for n, p in every_code.items() if n not in own}
    if game:
        record["code_mods"] = place_code_mods(game, own, moved)
    if code:
        record["exefs"] = {}
        os.makedirs(os.path.join(d, "exefs"))
        for name, src in code.items():
            raw = open(src, "rb").read()
            open(os.path.join(d, "exefs", name), "wb").write(raw)
            record["exefs"][name] = hashlib.sha256(raw).hexdigest()
    switches = cheats_files(patch_dir)  # the map switches: no game build needed, Longshot reads them at its start
    settings = None
    if switches and game:  # Longshot 4.0: the mod's settings and its script (see "Longshot 4.0" above)
        for name, src in switches.items():
            settings = settings or map_switches(name, open(src, encoding="utf-8").read(), every_code)
        if settings:
            with open(os.path.join(d, MAIN_JS), "w", encoding="utf-8", newline="\n") as f:
                f.write(main_mod_js(settings))
            record["settings"] = [sid for sid, _, _ in settings["groups"]]
        else:
            button_lines.append("  WARNING  the seed's map switches aren't ones this version knows, so they're left "
                                "out (make the seed again to get them)")
    elif switches:
        record["cheats"] = {}
        os.makedirs(os.path.join(d, "cheats"))
        for name, src in switches.items():
            raw = open(src, "rb").read()
            open(os.path.join(d, "cheats", name), "wb").write(raw)
            record["cheats"][name] = hashlib.sha256(raw).hexdigest()
    with open(os.path.join(d, MOD_TOML), "w", encoding="utf-8", newline="\n") as f:
        f.write(main_mod_toml(bool(code), settings) if game else mod_toml(patch_dir, bool(code)))
    record["complete"] = True
    with open(os.path.join(d, MOD_RECORD), "w", encoding="utf-8") as f:
        f.write(json.dumps(record, indent=1))
    with open(os.path.join(d, MOD_LIST), "w", encoding="utf-8") as f:
        f.write("".join(rel + "\n" for rel in sorted(files)))
    listed = ""
    if game:
        import longshot_game
        listed = longshot_game.set_mod(game, longshot_game.MOD_ID, longshot_game.MOD_FOLDER)
        list_code_mods(game, record["code_mods"])
    print(f"done: {len(files)} files from {patch_dir} as the mod {d}")
    if made:
        print(f"  made the {profile_name(game)} profile in Longshot's launcher for your seeds, with your Default's "
              f"game, upscalers and settings (not its saves or mods)")
    if game:
        if take_out_old:  # the new seed is in, so a problem here only leaves the older one where it is
            try:
                remove_old_seeds(game)
            except OSError as e:
                print(f"  WARNING  the older seed couldn't be taken out ({e}): the new one is in all the same")
        older = old_seeds(game)
        on = sorted({profile_name(g) for g, _ in older if old_seed_on(g)})
        but = (f", except {' and '.join(on)}, which still {'has' if len(on) == 1 else 'have'} an older seed switched on"
               if on else "")
        print(f"  to play it, pick the {profile_name(game)} profile in Longshot's launcher and press Play. Your "
              f"other profiles play the game as it is{but}")
        for g, old in older:
            how = (", switched on, so that one isn't the plain game" if old_seed_on(g)
                   else ", switched off, so that one plays the game as it is")
            print(f"  NOTE: an older seed is still in your {profile_name(g)} profile ({old}){how}. You can finish "
                  f"it there; Restore the original game or tools/install.py mod-remove-old takes it out")
    if listed == "added":
        print("  added to the bottom of Longshot's Mods list, switched on")
    for line in merge_lines + button_lines:
        print(line)
    if game:
        import longshot_game
        entry = next((m for m in longshot_game.mod_list(game) if m.get("id") == longshot_game.MOD_ID), {})
        if entry.get("on") is False:
            print("  WARNING  it's switched off in Longshot's Mods list: switch it on there, or the game is unchanged")
        view = longshot_game.builder_view(game) if every_code else None
        if code:
            raw = {n: open(os.path.join(d, "exefs", n), "rb").read() for n in code}
            asked = longshot_game.code_state(game, longshot_game.MOD_ID, longshot_game.code_hash(raw), view=view,
                                             source=longshot_game.content_from(d))
            if asked == "allowed":
                print(f"  and {len(code)} code patch(es) in its exefs folder, which you allowed in Longshot before: "
                      f"Play builds them in")
            else:
                print(f"  and {len(code)} code patch(es) in its exefs folder: when you press Play, Longshot asks you "
                      f"to allow this seed's code. Say yes, or Longshot leaves the whole seed out of the game")
        for name, info in sorted(record["code_mods"].items()):
            cd = os.path.join(game.mods, info["folder"])
            entry = next((m for m in longshot_game.mod_list(game) if m.get("id") == info["id"]), {})
            hashed = longshot_game.code_hash({name: open(own[name], "rb").read()})
            asked = longshot_game.code_state(game, info["id"], hashed, view=view, source=longshot_game.content_from(cd))
            print(f"  and {CODE_MODS[name][1]}, a mod of its own you can switch off in Longshot's Mods list (from the "
                  f"next start): " + ("switched OFF, as you left it" if entry.get("on") is False else "on") +
                  (", its code allowed before" if asked == "allowed" else
                   ". Longshot asks you to allow its code when you press Play: say yes, or it's left out"))
    elif code:
        print(f"  and {len(code)} code patch(es) in its exefs folder: build the game again in Longshot before "
              f"playing, or they aren't in the game")
    if settings:
        print(f"  and the map switches, {len(settings['groups'])} of them, as the mod's settings: its page in "
              f"Longshot's Mods list, or the Mods tab of the game's Insert menu")
    elif switches:
        print("  and the map switches in its cheats folder: Longshot's Insert menu, the Mods tab")


def mod_status(romfs):
    rec = mod_record(romfs)
    game = game_of(romfs)
    if game:  # Longshot 4.0: seeds an older version put in the player's other profiles
        for g, old in old_seeds(game):
            print(f"  an older seed is in your {profile_name(g)} profile: {old} "
                  f"({'on' if old_seed_on(g) else 'off'} in its Mods list)")
    if rec is None:
        print("installed as a mod: none")
        return
    d = installed_mod_dir(romfs)
    bad = [rel for rel, h in rec["files"].items() if sha(os.path.join(d, "romfs", *rel.split("/"))) != h]
    bad += [f"exefs/{n}" for n, h in (rec.get("exefs") or {}).items() if sha(os.path.join(d, "exefs", n)) != h]
    bad += [f"cheats/{n}" for n, h in (rec.get("cheats") or {}).items() if sha(os.path.join(d, "cheats", n)) != h]
    state = "complete" if rec.get("complete") else "INTERRUPTED"
    changed = f", {len(bad)} CHANGED" if bad else ""
    print(f"installed as a mod: {rec['patch']} ({len(rec['files'])} files, {state}{changed})"
          + (f", code patches: {', '.join(rec['exefs'])}" if rec.get("exefs") else ""))
    if d != mod_dir(romfs):
        print(f"  in {d}, the folder's old name: the next install moves it to {MOD_NAME}")
    if game:  # Longshot 4.0: the profile's list and the player's yes for the code
        import longshot_game
        print(f"  in the {profile_name(game)} profile" + ("" if longshot_game.is_ours(game.profile) else
                                                         " (from an older version: the next install moves it to "
                                                         "a profile of its own)"))
        entry = next((m for m in longshot_game.mod_list(game) if m.get("id") == longshot_game.MOD_ID), None)
        print("  in Longshot's Mods list: " + ("NO (it isn't loaded: install it again)" if entry is None else
                                                "on" if entry.get("on", True) else "OFF (the game is unchanged)"))
        view = longshot_game.builder_view(game) if rec.get("exefs") or rec.get("code_mods") else None
        if rec.get("exefs"):
            raw = {n: open(os.path.join(d, "exefs", n), "rb").read() for n in rec["exefs"]
                   if os.path.exists(os.path.join(d, "exefs", n))}
            asked = longshot_game.code_state(game, longshot_game.MOD_ID, longshot_game.code_hash(raw), view=view,
                                             source=longshot_game.content_from(d))
            print("  its code: " + ("allowed in Longshot" if asked == "allowed" else
                                    "NOT allowed yet: Longshot asks when you press Play, and leaves the seed out "
                                    "until you say yes"))
        if rec.get("settings"):
            print(f"  the map switches: {len(rec['settings'])}, the mod's settings in Longshot's Mods list" +
                  ("" if os.path.isfile(os.path.join(d, MAIN_JS)) else f" (its {MAIN_JS} is GONE: install it again)"))
        ids = [m.get("id") for m in longshot_game.mod_list(game)]
        for name, info in sorted((rec.get("code_mods") or {}).items()):
            cd = os.path.join(game.mods, info["folder"])
            title = CODE_MODS.get(name, (0, name))[1]
            path = os.path.join(cd, "exefs", name)
            entry = next((m for m in longshot_game.mod_list(game) if m.get("id") == info["id"]), None)
            if sha(path) != info.get("sha") or any(sha(os.path.join(cd, "romfs", *rel.split("/"))) != h
                                                   for rel, h in (info.get("files") or {}).items()):
                print(f"  {title}: CHANGED or gone ({cd}): install the seed again")
                continue
            hashed = longshot_game.code_hash({name: open(path, "rb").read()})
            asked = longshot_game.code_state(game, info["id"], hashed, view=view, source=longshot_game.content_from(cd))
            print(f"  {title}, a mod of its own: " +
                  ("NOT in Longshot's Mods list (install the seed again)" if entry is None else
                   "on" if entry.get("on", True) else "switched off (the game starts without it)") +
                  ("; its code allowed" if asked == "allowed" else
                   "; its code NOT allowed yet: Longshot asks when you press Play") +
                  ("; ABOVE the seed in the Mods list, so the seed's files win over its own: install the seed again"
                   if entry is not None and longshot_game.MOD_ID in ids and ids.index(info["id"]) <
                   ids.index(longshot_game.MOD_ID) else ""))
    code_paths = {n: os.path.join(d, "exefs", n) for n in rec.get("exefs") or {}}
    if game:
        code_paths.update({n: os.path.join(game.mods, info["folder"], "exefs", n)
                           for n, info in (rec.get("code_mods") or {}).items()})
    for n, path in sorted(code_paths.items()):  # a code patch only counts once Longshot has built the game with it
        built = code_built(romfs, path)
        if built is not None:
            print(f"  {n}: " + ("in the game Longshot built" if built else
                                "not in the game Longshot built yet: Play builds it in" if game else
                                "NOT in the game Longshot built: build the game again in Longshot before playing"))
    # Check whether the patch was rebuilt after it was installed, otherwise the status says "complete" with 232
    # differences. Mals files are skipped since install applies Longshot's PC wording to them.
    if os.path.isdir(rec["patch"]):
        now = seed_files(rec["patch"], game)[0]
        names = {rel.replace(os.sep, "/"): src for rel, src in now.items()}
        mixed = set((rec.get("merge") or {}).get("merged") or ())  # files with other mods' changes in them
        plain = {rel: h for rel, h in rec["files"].items() if not rel.startswith("Mals/") and rel not in mixed}
        differ = [rel for rel, h in plain.items() if rel not in names or sha(names[rel]) != h]
        extra = [rel for rel in names if rel not in rec["files"]]
        if differ or extra:
            print(f"  NOTE: {rec['patch']} no longer matches the installed mod ({len(differ)} files differ or are gone, "
                  f"{len(extra)} new): it was rebuilt after the install")
        else:
            print(f"  {rec['patch']} still matches the installed mod ({len(plain)} files compared; text files skipped)")
    else:
        print(f"  NOTE: {rec['patch']} is gone")


def main(cmd, romfs, patch_dir=None, *flags):
    if cmd == "mod-status":
        mod_status(romfs)
        return
    if cmd == "mod-remove":
        if game_running():
            sys.exit("Stopped, nothing changed: Longshot's game is running (close it first)")
        removed = mod_remove(romfs, everywhere=True)
        game = game_of(romfs)
        if game:  # Longshot 4.0: its line in the profile's Mods list goes with it
            import longshot_game
            if longshot_game.drop_mod(game, longshot_game.MOD_ID):
                print("  removed   its line in Longshot's Mods list")
                removed = True
        print("done" if removed else "no mod installed")
        return
    if cmd == "mod-remove-old":
        if game_running():
            sys.exit("Stopped, nothing changed: Longshot's game is running (close it first)")
        game = game_of(romfs)
        removed = bool(game) and remove_old_seeds(game)
        print("done: your other profiles play the game as it is" if removed
              else "no older seed in your other profiles")
        return
    if cmd == "mod-install":
        # the originals only matter for a patch installed the old way, which keeps them. None kept means nothing
        # to undo
        has = os.path.exists(os.path.join(ORIGINAL, "SHA256SUMS.txt"))
        mod_install(romfs, patch_dir, original_sums() if has else {}, merge="--no-merge" not in flags,
                    take_out_old="--take-out-old" in flags)
        return
    sums = original_sums()
    state = load_state(romfs)
    if cmd == "status":
        print("installed patch:", state["patch"] if state else "none")
        for rel, h in (state or {}).get("files", {}).items():
            cur = sha(os.path.join(romfs, rel))
            print(f"  {'patched ' if cur == h else 'original' if cur == sums.get(rel) else 'CHANGED '} {rel}")
        lt = (state or {}).get("longshot_table")
        if lt and not os.path.exists(lt["path"]):
            print(f"  gone     {lt['path']} (Longshot 3.1.0 and later serve the game's own size table, which the "
                  f"patch raises)")
        elif lt:
            cur = sha(lt["path"])
            print(f"  {'patched ' if cur == lt['sha'] else 'original' if cur == sha(LONGSHOT_ORIGINAL) else 'CHANGED '} "
                  f"{lt['path']} (Longshot's size table)")
        return
    if cmd == "restore":
        restore(romfs, state, sums)
        save_state(None)
        n_texts = write_longshot_texts(romfs)  # the original text, with Longshot's PC changes
        if n_texts:
            print(f"  wrote     {n_texts} of Longshot's text files from the original text")
        fit_table_to_texts(romfs)
        print("done: original files are back")
        return
    files = patch_files(patch_dir)
    made = new_files_of(patch_dir, files)
    missing = [rel for rel in files if rel not in sums and rel not in made]
    if missing:
        sys.exit(f"Stopped: no original copy saved for {missing[:3]} (build patches with tools/make_patch.py).")
    # Check the whole restore before we touch any file. Every file the new patch writes has to be vanilla
    # already, or go back to vanilla when the old patch comes off.
    problems = restore_problems(romfs, state, sums)
    old = (state or {}).get("files", {})
    old_new = (state or {}).get("new_files", {})
    for rel in files:
        cur = sha(os.path.join(romfs, rel))
        if rel in made:  # a file the game doesn't have (make_patch "new_files"), restore removes it again
            if cur is not None and cur != old_new.get(rel):
                problems.append(f"new file {rel} is already in the game folder (left by something else?)")
        elif cur != sums[rel] and cur != old.get(rel):
            problems.append(f"{rel} in the game folder is not the original")
    if problems:
        sys.exit("Stopped, nothing changed: " + "; ".join(problems[:5]) + " (was Longshot rebuilt?)")
    restore(romfs, state, sums)
    save_state(None)
    table = longshot_table(romfs)
    if os.path.exists(LONGSHOT_ORIGINAL) and os.path.exists(table) and sha(table) != sha(LONGSHOT_ORIGINAL):
        adopt_longshot_table(romfs)  # not ours and no record explains it, so it's a Longshot update's table
    new_table, n_raised = None, 0
    if RSTB in files:
        new_table, n_raised = raise_longshot_table(romfs, files[RSTB])
    # We write the record first so restore can undo a half-done install. If the app closes, a file is locked or
    # the disk fills up, every file still has either its original contents or this patch's version.
    state = {"patch": os.path.abspath(patch_dir),
             "files": {rel: sha(src) for rel, src in files.items() if rel not in made},
             "new_files": {rel: sha(src) for rel, src in files.items() if rel in made}}
    if new_table is not None and n_raised:
        fs_ = Romfs(romfs, ORIGINAL)
        state["longshot_table"] = {"path": table, "sha": hashlib.sha256(new_table).hexdigest(),
                                   "content_sha": hashlib.sha256(fs_.zs.decompress(new_table)).hexdigest()}
    save_state(dict(state, complete=False))
    n_texts = write_longshot_texts(romfs, files)  # Longshot shows its own text copies, so they get the patch's text
    if n_texts:
        print(f"  wrote     {n_texts} of Longshot's text files from the patch's text")
    for rel, src in files.items():
        shutil.copyfile(src, os.path.join(romfs, rel))
        print(f"  installed {rel}")
    if new_table is None:
        fit_table_to_texts(romfs)
    elif n_raised:
        open(table, "wb").write(new_table)
        print(f"  raised    {n_raised} entries in {table} (Longshot's size table)")
    save_state(dict(state, complete=True))
    print(f"done: {len(files)} files from {patch_dir}")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("status", "install", "restore", "mod-install", "mod-remove",
                                                "mod-remove-old", "mod-status") or \
            (sys.argv[1] == "install" and len(sys.argv) != 4) or \
            (sys.argv[1] == "mod-install" and
             (len(sys.argv) < 4 or not set(sys.argv[4:]) <= {"--no-merge", "--take-out-old"})):
        sys.exit(__doc__)
    main(*sys.argv[1:])

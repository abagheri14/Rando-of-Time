"""Longshot 4.0 and later: where its game, mods and saves are, and the game files our tools read.

  python tools/longshot_game.py info PATH      what's there (a launcher folder, a profile, a version or game folder)
  python tools/longshot_game.py export PATH    the game files folder (unpacked first if it isn't yet), its path printed

Longshot 4.0 (with Launcher 2.0) moved everything around:
- The launcher folder has library.json ({"default": a version id}) and versions/<id>/ for each Longshot version: its
  builder (Longshot.exe) and version.json ({"version": "v4.0.0", "build": {"Windows": the build folder's name}}).
  builds.json is from the older launchers, and 4.0 leaves it as it was, so it can still name a 3.x build.
- The game folder is versions/<id>/builds/<name>, with longshot-game.exe, data/ (the code in image.bin, Longshot's
  own text copies in data/texts) and its log in diagnostics/logs/longshot_log.txt. The builder makes a new one with
  a new name whenever the mods' code changes, so nothing of ours lives there.
- Mods, saves and settings are in a profile, profiles/<id>/ ("default" unless you make more): profile.json (its
  Longshot version, and the mod list as {"id", "path", "on"}, where the lower mod wins a file both have), trust.json
  (whose code the player accepted), mods/<folder>, saves/save/<account>/slot_NN. The game folder's mods folder isn't
  read any more.

Seeds go into a profile of our own, "Rando of Time" (make_profile: the install makes it the first time), so your
Default profile stays the plain game and playing it never needs a restore. It's a new profile beside yours, with your
Default's game, Longshot version, language, upscalers and settings folder, and nothing else of it: no mods but ours, no
saves, no trust.
You pick it in the launcher like any profile. Its profile.json has our key PROFILE_KEY holding its own id, which is
how we find it again (every writer of profile.json keeps keys it doesn't know, and a copy the launcher makes of it
gets another id, so it isn't ours).
- The game files aren't unpacked any more. The game reads them straight from the .nup you gave the launcher, through
  data/longshot_romfs.idx: "LSRI", u32 version 1, u64 file count, the .nup's size and SHA-256, the lengths of the
  .nup's path and of the name table, that path, then each file (u64 offset in the .nup, u64 stored size, u64 size,
  u32 name offset, u32 name length), then the names. The .nup keeps each file as the game has it (stored size =
  size), so a file is just a range of the .nup.

Our tools want a folder of game files, so export() unpacks the ones they read into <launcher folder>/rando-of-time/
romfs (about 330 MB of the 24 GB). The big asset folders (SKIPPED: textures, models, terrain, music...) stay in the
.nup: romtools.Romfs unpacks one of their files the first time something asks for it (fetch), and romtools.in_game
and game_listdir answer from the index, so the folder works like the whole game. STAMP in the folder records which
game it was made from, and a new game makes a new folder.

A mod without a mod.toml is an "emulator" mod to Longshot 4.0: its id is local/<folder name>, its cheats run and its
exefs patches go into the game once the player accepts them. A mod with a mod.toml gets its exefs patches only with
the exefs permission, and its cheats folder isn't run at all. The seed's mod has one (tools/install.py
main_mod_toml) giving it the id local/rando-of-time, so the map tracker's switches are its settings, not cheats. The
player's acceptance is per mod id, per where it came from (content_from) and per its code: trust.json keeps
code_hash() of the exefs files they said yes to, and a mod whose code changed is asked about again (and stays out of
the game until then).
"""
import hashlib
import json
import os
import struct
import sys
import threading

STAMP = ".rando-of-time-game.json"  # in an exported game files folder: which game it was made from
SKIPPED = ("TerrainArc/", "Bake/", "Tex/", "Model/", "Event/Movie/", "Sound/Resource/", "Phive/",
           "PreComputedCulling/", "Foliage/", "Effect/", "Voice/")
EXPORT_FORMAT = 1
SIDE = "rando-of-time"  # our folder in the launcher folder: romfs (the game files), original
DEFAULT_PROFILE = "default"
PROFILE_NAME = "Rando of Time"  # our own profile's name in the launcher
PROFILE_KEY = "rando_of_time"  # in our profile's profile.json: its own id
PROFILE_COLOR = "#C9A23F"  # the app's gold
MOD_FOLDER = "rando-of-time"  # the seed's folder in a profile's mods; its mod.toml gives it MOD_ID
MOD_ID = "local/" + MOD_FOLDER
FILES_FROM = "content:sha256:" + hashlib.sha256(b"").hexdigest()  # trust.json's "from" for a mod without mod.toml


def _json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _name(value):
    """version.json's build name: a string, or (from the launcher) a list of its UTF-8 bytes, maybe per platform."""
    if isinstance(value, dict):
        value = value.get("Windows") or next(iter(value.values()), None)
    if isinstance(value, list):
        try:
            value = bytes(value).decode("utf-8")
        except (ValueError, TypeError):
            return None
    return value if isinstance(value, str) and value else None


def _plain(path):
    """A path without Windows' \\\\?\\ prefix, the way the launcher's files often write it."""
    path = str(path or "")
    return path[4:] if path.startswith("\\\\?\\") else path


def _on_ids(prof):
    """The ids of the mods a profile.json has switched on (a "copied" one is one Longshot found and left off)."""
    return {m.get("id") for m in (prof or {}).get("mods") or []
            if isinstance(m, dict) and m.get("on", True) is not False and not m.get("copied")}


def _build_of(builds, prof):
    """The game folder a profile plays. The builder makes one per set of code mods (longshot_build.json lists them),
    and profiles with the same set share it, so it's the one whose code mods are all on in the profile, the most of
    them, then the newest. None when no build folder has a record."""
    want = _on_ids(prof)
    best = None
    try:
        names = os.listdir(builds)
    except OSError:
        return None
    for name in names:
        path = os.path.join(builds, name)
        rec = _json(os.path.join(path, "longshot_build.json"))
        if not isinstance(rec, dict) or not os.path.exists(os.path.join(path, "data", "longshot_romfs.idx")):
            continue
        mods = rec.get("mods") if isinstance(rec.get("mods"), dict) else {}
        ids = {m.get("id") for m in mods.get("mods") or [] if isinstance(m, dict)}
        if ids <= want:
            key = (len(ids), os.path.getmtime(path))
            if best is None or key > best[0]:
                best = (key, path)
    return best[1] if best else None


class Game:
    """One profile of a Longshot 4.0 launcher folder, and the game it plays."""

    def __init__(self, home, profile):
        self.home = os.path.abspath(home)
        self.profile = os.path.abspath(profile)
        prof = _json(os.path.join(self.profile, "profile.json")) or {}
        lib = _json(os.path.join(self.home, "library.json")) or {}
        vid = prof.get("version") if os.path.isdir(os.path.join(self.home, "versions", str(prof.get("version")))) \
            else lib.get("default")
        self.version_dir = os.path.join(self.home, "versions", vid) if vid else None
        info = _json(os.path.join(self.version_dir, "version.json")) if self.version_dir else None
        self.version = (info or {}).get("version") or (info or {}).get("name")
        self.build = None  # the game folder
        if self.version_dir:
            builds = os.path.join(self.version_dir, "builds")
            self.build = _build_of(builds, prof)
            name = _name((info or {}).get("build"))
            if not self.build and name and os.path.isdir(os.path.join(builds, name)):
                self.build = os.path.join(builds, name)
            elif not self.build and os.path.isdir(builds):  # the newest one with game files
                found = [os.path.join(builds, d) for d in os.listdir(builds)
                         if os.path.exists(os.path.join(builds, d, "data", "longshot_romfs.idx"))]
                self.build = max(found, key=os.path.getmtime) if found else None
        self.nup = _plain(prof.get("game") or (info or {}).get("nup"))

    @property
    def index(self):
        return os.path.join(self.build, "data", "longshot_romfs.idx") if self.build else None

    @property
    def mods(self):
        return os.path.join(self.profile, "mods")

    @property
    def texts(self):
        """Longshot's own copy of each language's text, <lang>.product.110.sarc.zs (the PC wording)."""
        return os.path.join(self.build, "data", "texts") if self.build else None

    @property
    def image(self):
        """The game's code as Longshot built it, with the mods' exefs patches in."""
        return os.path.join(self.build, "data", "image.bin") if self.build else None

    @property
    def log(self):
        return os.path.join(self.build, "diagnostics", "logs", "longshot_log.txt") if self.build else None

    @property
    def saves(self):
        """The folder holding <account>/slot_NN/progress.sav."""
        return os.path.join(self.profile, "saves", "save")

    @property
    def builder(self):
        return os.path.join(self.version_dir, "Longshot.exe") if self.version_dir else None

    @property
    def export_dir(self):
        return os.path.join(self.home, SIDE, "romfs")

    def __repr__(self):
        return f"Game(home={self.home!r}, profile={self.profile!r}, version={self.version!r}, build={self.build!r})"


def is_home(path):
    return bool(path) and os.path.isfile(os.path.join(path, "library.json")) and \
        os.path.isdir(os.path.join(path, "versions"))


def is_profile(path):
    return bool(path) and os.path.isfile(os.path.join(path, "profile.json"))


def profiles_of(home):
    """Every profile folder of the launcher folder, sorted by id."""
    root = os.path.join(home, "profiles")
    try:
        return [os.path.join(root, d) for d in sorted(os.listdir(root)) if is_profile(os.path.join(root, d))]
    except OSError:
        return []


def is_ours(profile):
    prof = _json(os.path.join(profile, "profile.json"))
    return isinstance(prof, dict) and prof.get(PROFILE_KEY) == os.path.basename(os.path.normpath(profile))


def our_profile(home):
    """Our own profile's folder, once an install made it, else None."""
    return next((p for p in profiles_of(home) if is_ours(p)), None)


def base_profile(home):
    """The player's own profile ours is made from (and where seeds went before ours): Default, else the first."""
    theirs = [p for p in profiles_of(home) if not is_ours(p)]
    return next((p for p in theirs if os.path.basename(p) == DEFAULT_PROFILE), theirs[0] if theirs else None)


def _profile_of(home):
    return our_profile(home) or base_profile(home)


def planned_profile(home):
    """Our profile's folder: where it is, or where make_profile puts it (p- and 8 hex digits, like the launcher's ids,
    the same on every PC unless a profile there has it already)."""
    have = our_profile(home)
    if have:
        return have
    root = os.path.join(home, "profiles")
    return next(os.path.join(root, f"p-{h}") for h in (hashlib.sha256(f"{SIDE}:{i}".encode()).hexdigest()[:8]
                                                         for i in range(1000))
                if not os.path.lexists(os.path.join(root, f"p-{h}")))


def _version_for(home, base_prof):
    """The Longshot version our profile plays: Default's, else the launcher's default. It has to name one. To the
    launcher a profile without a version hasn't been set up yet, so it offers to build the game for it, and that
    installs a whole second copy of the same Longshot version instead of using the one you have."""
    lib = _json(os.path.join(home, "library.json")) or {}
    for vid in ((base_prof or {}).get("version"), lib.get("default")):
        if isinstance(vid, str) and vid and os.path.isdir(os.path.join(home, "versions", vid)):
            return vid
    return None


def give_version(game):
    """Our profile, made before it got a version of its own and not opened in the launcher since: it gets Default's
    (see _version_for). One that has a version keeps it. True when it got one."""
    prof = _json(os.path.join(game.profile, "profile.json"))
    if not isinstance(prof, dict) or prof.get("version"):
        return False
    base = base_profile(game.home)
    vid = _version_for(game.home, _json(os.path.join(base, "profile.json")) if base else None)
    if not vid:
        return False
    prof["version"] = vid
    _save_profile(game, prof)
    return True


def make_profile(home):
    """Our own profile, made the first time (see the top of this file), and its folder returned. It's put together in
    our folder beside the profiles and moved in whole, so the launcher never sees half of it."""
    have = our_profile(home)
    if have:
        return have
    base = base_profile(home)
    bp = _json(os.path.join(base, "profile.json")) if base else None
    if not isinstance(bp, dict) or bp.get("v", 1) != 1:
        raise ValueError(f"no profile in {home} to make the {PROFILE_NAME} profile from: play the game once in "
                         f"Longshot's launcher first")
    root = os.path.join(home, "profiles")
    pid = os.path.basename(planned_profile(home))
    prof = {"v": 1, "name": PROFILE_NAME, "color": PROFILE_COLOR}
    vid = _version_for(home, bp)
    if vid:
        prof["version"] = vid
    for k in ("game", "language", "upscalers", "prepare_shaders"):  # not its licences: those are the player's to give
        if k in bp:
            prof[k] = bp[k]
    prof["mods"] = []
    prof[PROFILE_KEY] = pid
    import shutil
    tmp = os.path.join(home, SIDE, "profile.part")
    if os.path.lexists(tmp):
        shutil.rmtree(tmp)
    os.makedirs(os.path.join(tmp, "mods"))
    if os.path.isdir(os.path.join(base, "settings")):  # the game's settings (graphics, controls) as in Default
        shutil.copytree(os.path.join(base, "settings"), os.path.join(tmp, "settings"), symlinks=True)
    if os.path.isfile(os.path.join(base, "longshot_env.txt")):  # and the game switches you gave it
        shutil.copyfile(os.path.join(base, "longshot_env.txt"), os.path.join(tmp, "longshot_env.txt"))
    with open(os.path.join(tmp, "profile.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(prof, indent=2, ensure_ascii=False) + "\n")
    os.makedirs(root, exist_ok=True)
    os.replace(tmp, os.path.join(root, pid))
    return os.path.join(root, pid)


def find(path):
    """The Game for a launcher folder, a profile, a version folder, a game (build) folder or our game files folder
    (or anything inside the launcher folder), or None when it isn't Longshot 4.0's. Short of a profile named, it's
    our own profile, else the player's Default."""
    if not path:
        return None
    p = os.path.abspath(_plain(path))
    stamp = _json(os.path.join(p, STAMP))
    if stamp and is_home(stamp.get("home") or ""):
        prof = stamp.get("profile")
        return Game(stamp["home"], our_profile(stamp["home"]) or (prof if is_profile(prof or "") else
                                                                  _profile_of(stamp["home"])))
    d = p
    for _ in range(6):  # up to the launcher folder
        if is_home(d):
            if is_profile(p) and os.path.dirname(os.path.dirname(p)) == d:
                return Game(d, p)
            prof = _profile_of(d)
            return Game(d, prof) if prof else None
        up = os.path.dirname(d)
        if up == d:
            break
        d = up
    return None


def of_romfs(romfs):
    """The Game behind our exported game files folder, else None. Only that folder counts: find() walks up from
    anything inside the launcher folder, a 3.x game folder's romfs included."""
    if romfs and os.path.isfile(os.path.join(romfs, STAMP)):
        return find(romfs)
    return None


def image_of(romfs):
    """The game's code image as Longshot built it: image.bin beside a 3.x game's romfs, or Longshot 4.0's game
    folder's data/image.bin for our game files folder. The code patch checks read it."""
    game = of_romfs(romfs)
    if game:
        return game.image or ""
    return os.path.join(os.path.dirname(os.path.normpath(romfs)), "image.bin")


# The game files index

class Index:
    """data/longshot_romfs.idx: every game file's place in the .nup."""

    def __init__(self, path):
        with open(path, "rb") as f:
            b = f.read()
        magic, version, count = struct.unpack_from("<4sIQ", b, 0)
        if magic != b"LSRI" or version != 1:
            raise ValueError(f"{path}: not a game files index Rando of Time knows ({magic!r} {version})")
        self.nup_size = struct.unpack_from("<Q", b, 0x10)[0]
        self.nup_sha256 = b[0x18:0x38].hex()
        path_len, names_len = struct.unpack_from("<II", b, 0x38)
        self.nup = _plain(b[0x40:0x40 + path_len].decode("utf-8"))
        at = 0x40 + path_len
        names = b[at + count * 32:at + count * 32 + names_len]
        self.files = {}
        for off, stored, size, noff, nlen in struct.iter_unpack("<QQQII", b[at:at + count * 32]):
            self.files[names[noff:noff + nlen].decode("utf-8")] = (off, stored, size)
        self._lower = None
        self._dirs = None

    def entry(self, rel):
        rel = rel.replace("\\", "/").lstrip("/")
        e = self.files.get(rel)
        if e is None:
            if self._lower is None:
                self._lower = {k.lower(): k for k in self.files}
            k = self._lower.get(rel.lower())
            e = self.files.get(k) if k else None
        return e

    def name(self, rel):
        """The game's own spelling of `rel`, or None."""
        rel = rel.replace("\\", "/").lstrip("/")
        if rel in self.files:
            return rel
        if self._lower is None:
            self._lower = {k.lower(): k for k in self.files}
        return self._lower.get(rel.lower())

    def listdir(self, rel):
        """The names right inside folder `rel` (files and folders), like os.listdir, or None when it isn't one."""
        if self._dirs is None:
            dirs = {}
            for n in self.files:
                parts = n.split("/")
                for i in range(len(parts)):
                    dirs.setdefault("/".join(parts[:i]).lower(), set()).add(parts[i])
            self._dirs = dirs
        got = self._dirs.get(rel.replace("\\", "/").strip("/").lower())
        return sorted(got) if got is not None else None

    def read(self, rel, nup=None, limit=None):
        """The file's bytes (its first `limit` bytes when given)."""
        e = self.entry(rel)
        if e is None:
            raise FileNotFoundError(rel)
        off, stored, size = e
        if stored != size:
            raise ValueError(f"{rel}: packed in the .nup ({stored} of {size} bytes), which Rando of Time can't read")
        want = size if limit is None else min(size, limit)
        with open(nup or self.nup, "rb") as f:
            f.seek(off)
            data = f.read(want)
        if len(data) != want:
            raise OSError(f"{rel}: the .nup ends early ({len(data)} of {size} bytes)")
        return data


_sources = {}  # an exported folder's path -> (its Index, the .nup), or None for a plain folder


def source(root):
    """(Index, .nup path) behind an exported game files folder, or None for any other folder (a dumped romfs, a 3.x
    game). Looked up once per folder."""
    key = os.path.normcase(os.path.abspath(root))
    if key not in _sources:
        stamp = _json(os.path.join(root, STAMP))
        got = None
        if stamp:
            index = stamp.get("index") or ""
            if not os.path.exists(index):  # the builder made a new game folder since: find the game's index again
                game = find(root)
                index = game.index if game and game.index else ""
            idx = Index(index) if os.path.exists(index) else None
            nup = stamp.get("nup") or (idx.nup if idx else "")
            if idx and idx.nup_sha256 == stamp.get("nup_sha256") and os.path.exists(nup) and \
                    os.path.getsize(nup) == idx.nup_size:
                got = (idx, nup)
        _sources[key] = got
    return _sources[key]


def fetch(root, rel):
    """Unpacks game file `rel` into exported folder `root` if it isn't there yet. True when it's there now."""
    src = source(root)
    if src is None:
        return False
    idx, nup = src
    name = idx.name(rel)
    if name is None:
        return False
    dst = os.path.join(root, *name.split("/"))
    if os.path.exists(dst):
        return True
    data = idx.read(name, nup)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = f"{dst}.{os.getpid()}.{threading.get_ident()}.part"
    with open(tmp, "wb") as f:
        f.write(data)
    # Several tools at once may unpack the same file, so it goes in whole, and never over one that's there already:
    # Windows refuses to open a file while another process replaces it, so a check running beside another one read
    # "Permission denied" for files it had right there. os.rename won't replace on Windows (elsewhere a reader keeps
    # the file it opened, so os.replace is fine).
    try:
        (os.rename if os.name == "nt" else os.replace)(tmp, dst)
    except FileExistsError:  # another one got there first: theirs is the same file
        os.remove(tmp)
    return True


def exported(game):
    """The game files folder if it's there and made from this game, else None."""
    d = game.export_dir
    stamp = _json(os.path.join(d, STAMP))
    if not stamp or stamp.get("format") != EXPORT_FORMAT or list(stamp.get("skipped") or []) != list(SKIPPED):
        return None
    try:
        idx_sha = Index(game.index).nup_sha256 if game.index and os.path.exists(game.index) else None
    except (OSError, ValueError):
        return None
    if idx_sha != stamp.get("nup_sha256") or not os.path.exists(stamp.get("index") or ""):
        return None
    if os.path.normcase(os.path.abspath(stamp["index"])) != os.path.normcase(os.path.abspath(game.index)):
        _write_stamp(d, dict(stamp, index=game.index))  # the same game through a newer build folder
        _sources.pop(os.path.normcase(os.path.abspath(d)), None)
    return d


def _write_stamp(d, stamp):
    tmp = os.path.join(d, STAMP + ".part")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(stamp, f, indent=1)
    os.replace(tmp, os.path.join(d, STAMP))


def export(game, log=print):
    """Unpacks the game files our tools read (all but SKIPPED) into game.export_dir, unless that's done already.
    Returns the folder."""
    done = exported(game)
    if done:
        return done
    if not game.index or not os.path.exists(game.index):
        raise FileNotFoundError(f"no game files index in Longshot's game folder ({game.build}): build the game in "
                                f"Longshot's launcher first")
    idx = Index(game.index)
    nup = game.nup if game.nup and os.path.exists(game.nup) else idx.nup
    if not os.path.exists(nup):
        raise FileNotFoundError(f"the game file Longshot was built from is gone: {nup}")
    if os.path.getsize(nup) != idx.nup_size:
        raise ValueError(f"{nup} isn't the game Longshot built (its size differs): build the game in Longshot again")
    d = game.export_dir
    if os.path.exists(d):
        if not os.path.exists(os.path.join(d, STAMP)):
            raise FileExistsError(f"{d} is there and isn't a game files folder Rando of Time made: move it away first")
        import shutil
        shutil.rmtree(d)  # made from another game: start over
    os.makedirs(d)
    skip = tuple(s.lower() for s in SKIPPED)
    todo = sorted((off, size, n) for n, (off, stored, size) in idx.files.items() if not n.lower().startswith(skip))
    total = sum(size for _, size, _ in todo)
    log(f"Unpacking {len(todo)} game files ({total / 2**20:.0f} MB) from {nup} to {d}")
    made = set()
    with open(nup, "rb") as f:
        for off, size, n in todo:
            dst = os.path.join(d, *n.split("/"))
            parent = os.path.dirname(dst)
            if parent not in made:
                os.makedirs(parent, exist_ok=True)
                made.add(parent)
            f.seek(off)
            with open(dst, "wb") as out:
                out.write(f.read(size))
    _write_stamp(d, {"format": EXPORT_FORMAT, "home": game.home, "profile": game.profile, "index": game.index,
                     "nup": nup, "nup_size": idx.nup_size, "nup_sha256": idx.nup_sha256, "skipped": list(SKIPPED),
                     "files": len(todo)})
    _sources.pop(os.path.normcase(os.path.abspath(d)), None)
    return d


# Mods, the profile's list and the player's trust

def code_hash(files):
    """Longshot's hash of a mod's code, {name: bytes} of its exefs files: per file by name, "exefs/<name>", a 0 byte,
    its size as a u64 and its bytes, all in one SHA-256. trust.json's "accepted" is this, for the code the player
    said yes to."""
    h = hashlib.sha256()
    for name in sorted(files):
        data = files[name]
        h.update(f"exefs/{name}".encode("utf-8") + b"\0" + struct.pack("<Q", len(data)) + data)
    return "sha256:" + h.hexdigest()


def content_from(folder):
    """trust.json's "from" for the mod in `folder`: for one with a mod.toml its content, a SHA-256 over its mod.toml
    and its entry script (each by name, then a 0 byte, its size as a u64 and its bytes, in name order: nothing else
    of the mod counts), and FILES_FROM for one without."""
    import re
    try:
        with open(os.path.join(folder, "mod.toml"), "rb") as f:
            toml = f.read()
    except OSError:
        return FILES_FROM
    files = {"mod.toml": toml}
    m = re.search(rb'(?m)^\s*entry\s*=\s*"([^"]+)"', toml)
    if m:
        entry = m.group(1).decode("utf-8")
        try:
            with open(os.path.join(folder, *entry.split("/")), "rb") as f:
                files[entry] = f.read()
        except OSError:
            pass
    h = hashlib.sha256()
    for name in sorted(files):
        h.update(name.encode("utf-8") + b"\0" + struct.pack("<Q", len(files[name])) + files[name])
    return "content:sha256:" + h.hexdigest()


def accepted(game, mod_id, code, source=FILES_FROM):
    """Has the player accepted this code (code_hash) for this mod, from this source? The source is what the mod was
    when they said yes: a mod.toml mod's is its mod.toml and script (content_from), and FILES_FROM for one without.
    Ours don't change from seed to seed, so a new seed with the same code needs no new yes."""
    trust = _json(os.path.join(game.profile, "trust.json")) or {}
    return any(isinstance(m, dict) and m.get("id") == mod_id and m.get("accepted") == code and
               m.get("from") == source for m in trust.get("mods") or [])


def builder_view(game):
    """{id: what Longshot itself says about each of the profile's mods} (its builder's `mod installed`: on, trust,
    code_hash, build, content...), or None when it can't say."""
    import subprocess
    if not game.builder or not os.path.isfile(game.builder):
        return None
    try:
        r = subprocess.run([game.builder, "--profile", game.profile, "--output", "json", "mod", "installed"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        top = json.loads(r.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if not isinstance(top, dict) or not top.get("ok"):
        return None
    return {m.get("id"): m for m in (top.get("result") or {}).get("mods") or [] if isinstance(m, dict)}


def code_state(game, mod_id, code, view=False, source=FILES_FROM):
    """For a mod with code patches (code = code_hash of them): "allowed", "asks" (Longshot asks the player at Play,
    and leaves the whole mod out until they say yes) or None when we can't tell. Longshot's own answer when its
    builder gives one (view: a builder_view already asked for), else trust.json, where the mod's source is `source`
    (content_from of its folder)."""
    if view is False:
        view = builder_view(game)
    view = (view or {}).get(mod_id)
    trust = (view or {}).get("trust")
    if isinstance(trust, dict) and (view.get("code_hash") in (None, code)):
        return "allowed" if trust.get("accepted") else "asks"
    if os.path.isfile(os.path.join(game.profile, "trust.json")) or os.path.isfile(os.path.join(game.profile,
                                                                                                "profile.json")):
        return "allowed" if accepted(game, mod_id, code, source) else "asks"
    return None


def mod_list(game):
    """The profile's mod list, [{"id", "path", "on", ...}] in load order."""
    prof = _json(os.path.join(game.profile, "profile.json")) or {}
    return [m for m in prof.get("mods") or [] if isinstance(m, dict)]


def _save_profile(game, prof):
    path = os.path.join(game.profile, "profile.json")
    tmp = path + ".rando-of-time.part"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(prof, indent=2, sort_keys=True, ensure_ascii=False) + "\n")  # as Longshot writes it
    os.replace(tmp, path)


def set_mod(game, mod_id, folder, on=None, after=None):
    """Puts the mod in the profile's list at mods/<folder>, where it was or else at the bottom (the lower mod wins a
    file both have). on=None keeps the player's switch (a new entry is on). Other entries of the same id go. after:
    a mod id it has to come below (moved just under that one's line when it's above it).
    Returns what changed ("added", "updated") or ""."""
    path = os.path.join(game.profile, "profile.json")
    prof = _json(path)
    if not isinstance(prof, dict):
        raise ValueError(f"{path} can't be read")
    mods = [m for m in prof.get("mods") or [] if isinstance(m, dict)]
    want = f"mods/{folder}"
    mine = [i for i, m in enumerate(mods) if m.get("id") == mod_id]
    if mine:
        entry = mods[mine[0]]
        before = dict(entry)
        entry.update(path=want, on=entry.get("on", True) if on is None else on)
        entry.pop("copied", None)
        mods = [m for i, m in enumerate(mods) if i == mine[0] or i not in mine]
        changed = "" if entry == before and len(mine) == 1 else "updated"
    else:
        mods.append({"id": mod_id, "on": True if on is None else on, "path": want})
        changed = "added"
    at = next(i for i, m in enumerate(mods) if m.get("id") == mod_id)
    above = [i for i, m in enumerate(mods) if after and m.get("id") == after]
    if above and at < above[0]:
        entry = mods.pop(at)
        mods.insert(above[0], entry)  # the popped line was above it, so this is just under it
        changed = changed or "updated"
    if changed:
        prof["mods"] = mods
        _save_profile(game, prof)
    return changed


def drop_mod(game, mod_id):
    """Takes the mod out of the profile's list. True when it was there."""
    path = os.path.join(game.profile, "profile.json")
    prof = _json(path)
    if not isinstance(prof, dict):
        return False
    mods = prof.get("mods") or []
    keep = [m for m in mods if not (isinstance(m, dict) and m.get("id") == mod_id)]
    if len(keep) == len(mods):
        return False
    prof["mods"] = keep
    _save_profile(game, prof)
    return True


def manifest_id(folder):
    """The id a mod's mod.toml gives it, else None (a plain id = "..." line is all we need to read)."""
    import re
    try:
        with open(os.path.join(folder, "mod.toml"), encoding="utf-8") as f:
            for line in f:
                m = re.match(r'\s*id\s*=\s*"([^"]*)"', line)
                if m:
                    return m.group(1)
    except OSError:
        pass
    return None


def mod_id(folder):
    """Longshot 4.0's id for a mod folder: its mod.toml's, else local/<folder name>."""
    return manifest_id(folder) or "local/" + os.path.basename(os.path.normpath(folder))


def main(cmd, path):
    game = find(path)
    if game is None:
        sys.exit(f"no Longshot 4.0 launcher folder at or above {path}")
    if cmd == "info":
        for k in ("home", "profile", "version", "version_dir", "build", "nup", "index", "mods", "texts", "log", "saves",
                  "builder", "export_dir"):
            print(f"{k:11} {getattr(game, k)}")
        print(f"{'exported':11} {exported(game) or 'no'}")
        print(f"{'ours':11} {our_profile(game.home) or 'not made yet (the first install makes it)'}")
        for m in mod_list(game):
            print(f"  mod {m.get('id')} ({m.get('path')}) {'on' if m.get('on', True) else 'off'}")
    elif cmd == "export":
        print(export(game, log=lambda s: print(s, file=sys.stderr)))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("info", "export"):
        sys.exit(__doc__)
    main(*sys.argv[1:])

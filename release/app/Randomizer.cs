// Desktop front end for building seeds, installing them in Longshot, exporting LayeredFS mods for Rekarina,
// Switch emulators and Atmosphere, and opening the tracker.
// SettingsView reads the supported settings from data/settings_schema.json (tools/release/export_schema.py).
// Seed generation and patching run through tools/rando/generate.py and tools/make_patch.py using python\python.exe
// or Python on PATH. The shared controls live in common/ui/Ui.cs.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using RemakeUi;

[assembly: System.Runtime.Versioning.TargetFramework(".NETFramework,Version=v4.8")]
[assembly: System.Reflection.AssemblyTitle("Rando of Time")]
[assembly: System.Reflection.AssemblyProduct("Rando of Time")]
[assembly: System.Reflection.AssemblyVersion("0.9.25.0")]
[assembly: System.Reflection.AssemblyFileVersion("0.9.25.0")]
[assembly: System.Reflection.AssemblyInformationalVersion("0.9.25")]

namespace RandoOfTime
{
    class AppConfig
    {
        public string Target = "longshot";   // longshot | rekarina | sdcard | emulator
        // Rekarina's game folder (with Rekarina.exe) the first time, found in the usual places (RekarinaHint). Never a
        // fixed path, since that would be one PC's own folder.
        static string rekarinaHint;
        public static string RekarinaHint()
        {
            if (rekarinaHint != null) return rekarinaHint;
            var roots = new List<string> { Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                           Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),
                                           Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles) };
            try
            {
                foreach (var dr in DriveInfo.GetDrives())
                    if (dr.DriveType == DriveType.Fixed && dr.IsReady)
                    {
                        roots.Add(dr.RootDirectory.FullName);
                        roots.Add(Path.Combine(dr.RootDirectory.FullName, "Games"));
                    }
            }
            catch (Exception) { }
            rekarinaHint = "";
            foreach (var r in roots.Where(r => !string.IsNullOrEmpty(r)))
                foreach (var sub in new[] { Path.Combine("Rekarina", "game"), "Rekarina" })
                {
                    string d = Path.Combine(r, sub);
                    try { if (File.Exists(Path.Combine(d, "Rekarina.exe"))) return rekarinaHint = d; }
                    catch (Exception) { }
                }
            return rekarinaHint;
        }
        public string LongshotDir = "";      // Longshot's launcher folder (builds.json) or one game folder (LongshotGame)
        public string RekarinaDir = "";
        public string ModOut = "";   // older app.json files keep the SD-card folder here, SD falls back to it
        public string SdOut = "";
        public string EmuOut = "";
        public string Romfs = "";
        public string LastSettings;
        // how many seconds each step of making a seed took last time on this PC, which RunProgress uses as the
        // progress bar's weights
        public Dictionary<string, double> StepSeconds = new Dictionary<string, double>();

        static string FilePath { get { return Path.Combine(DataFolder(), "app.json"); } }

        // %APPDATA%\RemakeRandomizer. It keeps the randomizer's first name on purpose: settings saved before the rename
        // stay where they are, and the Microsoft Store Python can't see a folder made in AppData after it was installed.
        public static string DataFolder()
        {
            string d = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "RemakeRandomizer");
            Directory.CreateDirectory(d);
            return d;
        }

        public static AppConfig Load()
        {
            try { return new JavaScriptSerializer().Deserialize<AppConfig>(File.ReadAllText(FilePath)) ?? new AppConfig(); }
            catch (Exception) { return new AppConfig(); }
        }

        public void Save() { try { File.WriteAllText(FilePath, new JavaScriptSerializer().Serialize(this)); } catch (Exception) { } }
    }

    // Where Longshot's game is. Longshot Launcher 1.2.0 keeps each build in its own folder (builds\stable\v3.1.0,
    // older launchers used builds\rc) and lists them in <its folder>\builds.json: {"home", "builds": [{"folder",
    // "version", "channel", "default"}]}. The player picks either that launcher folder, and we use the default build
    // so a new version gets picked up by itself, or one game folder (romfs and bin inside). The launcher can be
    // portable, so there's no fixed place.
    // Longshot 4.0 (Launcher 2.0) has library.json ({"default": a version id}) and versions\<id> in the launcher
    // folder. version.json there names the game folder, versions\<id>\builds\<name>, which the builder makes anew
    // whenever the mods' code changes. Mods, saves and settings are in a profile (profiles\<id>), whose
    // profile.json lists the mods in order. Seeds go into our own "Rando of Time" profile, which tools/install.py
    // makes at the first install (tools/longshot_game.py make_profile), so the player's Default stays the plain game. The game files stay packed in the .nup, so the tools read our unpacked
    // copy of the ones they need, <launcher folder>\rando-of-time\romfs (tools/longshot_game.py export, made before
    // the first seed). A launcher folder with library.json is always Longshot 4.0's: its old 3.x build folders aren't
    // what the launcher plays any more.
    class LongshotGame
    {
        public string Folder = "";  // the game folder (romfs, bin; on 4.0 longshot-game.exe, data), "" when none was found
        public string Home;         // the launcher's folder (builds.json, or library.json on 4.0) above it, when there is one
        public string Version;      // the build's version (builds.json, or version.json on 4.0), when known
        public bool Picked;         // the folder picked is the game folder itself (or its romfs)
        public bool Default;        // the launcher's default build (else its newest stable one)
        public string Profile;      // Longshot 4.0: the profile the seed goes in, else null
        public string ProfileName;  // its name in the launcher (profile.json "name")
        public string Why;          // when there's no game: why, if we know more than "nothing there"
        public bool Four { get { return Profile != null; } }
        public const string Unpacked = "rando-of-time";  // 4.0: <launcher folder>\<this>\romfs, original
        public string Romfs { get { return Folder == "" ? "" : Four ? Path.Combine(Home, Unpacked, "romfs") : Path.Combine(Folder, "romfs"); } }
        public const string ModName = "Rando of Time";  // tools/install.py MOD_NAME: <game>\mods\<this>
        // Longshot 4.0: <profile>\mods\rando-of-time, whose mod.toml gives it the id local/rando-of-time
        // (tools/longshot_game.py MOD_FOLDER, MOD_ID; tools/install.py main_mod_toml)
        public const string ModFolder4 = "rando-of-time", ModId4 = "local/rando-of-time";
        // Longshot 4.0: our own profile's name, and the key in its profile.json holding its own id
        // (tools/longshot_game.py PROFILE_NAME, PROFILE_KEY)
        public const string OurProfileName = "Rando of Time", ProfileKey = "rando_of_time";
        public bool OurProfile;     // Profile is our own one (else the player's, until the first install makes ours)
        public string ModDir { get { return Folder == "" ? "" : Four ? Path.Combine(Profile, "mods", ModFolder4) : Path.Combine(Folder, "mods", ModName); } }
        // 4.0: the launcher's copy of a seed we installed on 3.x (its id with "~" for "/"), which tools/install.py
        // takes out
        public string ImportedCopy { get { return Four ? Path.Combine(Profile, "mods", ModId4.Replace('/', '~')) : null; } }
        // where the game keeps slot_NN\progress.sav (below an account folder on 4.0) and its log
        public string SaveDir
        {
            get
            {
                if (Four) return Path.Combine(Profile, "saves", "save");
                string data = Home ?? Path.GetDirectoryName(Path.GetDirectoryName(Folder));
                string save = data != null ? Path.Combine(data, "user", "save") : "";
                return Directory.Exists(save) ? save : Path.Combine(Folder, "user", "save");  // older Longshot builds
            }
        }
        // 4.0 makes a new game folder when the mods' code changes, so the tracker gets the launcher folder and
        // follows the newest game folder's log itself
        public string LogFile { get { return Four ? Home : Path.Combine(Folder, "logs", "longshot_log.txt"); } }
        // The randomizer's name before the rename (tools/install.py OLD_MOD_NAMES, OLD_MOD_RECORDS). A seed installed
        // under it is still found, and installing or removing a seed takes that folder out too.
        public const string OldModName = "OoT Remake Randomizer", Record = "rando-of-time.json", OldRecord = "remake-rando.json";
        // the folder holding the installed seed: ModDir, else the one under the old name when only that one is there
        public string InstalledModDir
        {
            get
            {
                if (Folder == "" || Four) return ModDir;
                string old = Path.Combine(Folder, "mods", OldModName);
                return !Directory.Exists(ModDir) && Directory.Exists(old) ? old : ModDir;
            }
        }
        // Longshot 4.0: the seed's code patches that get a mod of their own beside it, so each is a switch in the
        // Mods list (tools/install.py CODE_MODS): {patch file, folder, name}
        public static readonly string[][] CodeMods4 =
        {
            new[] { "rando_of_time_gear_wheel.pchtxt", "rando-of-time-wheels", "Rando of Time: D-pad wheels" },
            new[] { "rando_of_time_unequip.pchtxt", "rando-of-time-unequip", "Rando of Time: unequip" },
            new[] { "rando_of_time_file_card.pchtxt", "rando-of-time-file-card", "Rando of Time: file-select card" },
        };
        // those of them in the profile, each holding our record
        public List<string> CodeModDirs()
        {
            if (!Four) return new List<string>();
            return CodeMods4.Select(c => Path.Combine(Profile, "mods", c[1])).Where(d => File.Exists(RecordIn(d))).ToList();
        }
        // Longshot 4.0: seeds an older version put in the player's other profiles, before we had our own: their
        // mods\rando-of-time holding our record, or the launcher's copy of a 3.x seed. tools/install.py mod-remove
        // takes them out too (old_seeds), and install leaves them, so the player can finish one there.
        public List<string> OldSeeds()
        {
            var found = new List<string>();
            if (!Four) return found;
            try
            {
                foreach (var p in Directory.GetDirectories(Path.Combine(Home, "profiles")).OrderBy(d => Path.GetFileName(d), StringComparer.Ordinal))
                {
                    if (string.Equals(Path.GetFullPath(p).TrimEnd('\\'), Profile, StringComparison.OrdinalIgnoreCase) || !File.Exists(Path.Combine(p, "profile.json"))) continue;
                    string d = Path.Combine(p, "mods", ModFolder4), copy = Path.Combine(p, "mods", ModId4.Replace('/', '~'));
                    if (File.Exists(RecordIn(d)) || File.Exists(Path.Combine(d, "randomizer_files.txt"))) found.Add(d);
                    if (Directory.Exists(copy)) found.Add(copy);
                }
            }
            catch (Exception) { }
            return found;
        }

        // Longshot 4.0: a seed an older version put in one of the player's profiles, before we had our own: its
        // folder, that profile's name, the seed (from its record or seed.txt, else null), and whether it's switched on
        // there (so that profile plays it, not the game as it is)
        public class OlderSeed { public string Dir, ProfileName, Seed; public bool On; }

        // The older seeds there are, or will be once the first install makes our profile: until then the seed in the
        // player's own profile counts too (tools/install.py old_seeds, after that install).
        public List<OlderSeed> OlderSeeds()
        {
            var found = new List<OlderSeed>();
            if (!Four) return found;
            var dirs = new List<string>();
            if (!OurProfile)
            {
                if (File.Exists(RecordIn(ModDir)) || File.Exists(Path.Combine(ModDir, "randomizer_files.txt"))) dirs.Add(ModDir);
                if (Directory.Exists(ImportedCopy)) dirs.Add(ImportedCopy);
            }
            dirs.AddRange(OldSeeds());
            foreach (var d in dirs)
            {
                string prof = Path.GetDirectoryName(Path.GetDirectoryName(d));
                var top = Json(Path.Combine(prof, "profile.json"));
                var s = new OlderSeed { Dir = d, ProfileName = (top != null ? Str(top, "name") : null) ?? Path.GetFileName(prof), Seed = SeedIn(d) };
                object mods;
                if (top != null && top.TryGetValue("mods", out mods) && mods is IEnumerable)
                    foreach (var m in ((IEnumerable)mods).OfType<Dictionary<string, object>>())
                    {
                        object on, copied;
                        m.TryGetValue("on", out on);
                        m.TryGetValue("copied", out copied);
                        // as tools/longshot_game.py _on_ids: on unless it says false, and not a copy Longshot found and left off
                        if (Str(m, "id") == ModId4 && !(on is bool && !(bool)on) && (copied == null || (copied is bool && !(bool)copied))) s.On = true;
                    }
                found.Add(s);
            }
            return found;
        }

        // the seed a mod folder holds: its record's patch (out\seed_<seed>\patch), else its seed.txt's first line
        static string SeedIn(string dir)
        {
            try
            {
                var rec = Json(RecordIn(dir));
                string patch = rec != null ? Str(rec, "patch") : null;
                string parent = patch != null ? Path.GetFileName(Path.GetDirectoryName(patch.TrimEnd('\\', '/'))) : null;
                if (parent != null && parent.StartsWith("seed_")) return parent.Substring(5);
                string txt = Path.Combine(dir, "seed.txt");
                string first = File.Exists(txt) ? File.ReadLines(txt).FirstOrDefault() ?? "" : "";
                if (first.StartsWith("Seed ") && first.Length > 5) return first.Substring(5).Trim();
            }
            catch (Exception) { }
            return null;
        }

        public static string RecordIn(string modDir)
        {
            string now = Path.Combine(modDir, Record), old = Path.Combine(modDir, OldRecord);
            return !File.Exists(now) && File.Exists(old) ? old : now;
        }

        public static bool IsGame(string dir)
        {
            try { return !string.IsNullOrEmpty(dir) && Directory.Exists(Path.Combine(dir, "romfs", "Pack")); }
            catch (Exception) { return false; }
        }

        static bool IsHome(string dir)
        {
            try { return !string.IsNullOrEmpty(dir) && (File.Exists(Path.Combine(dir, "builds.json")) || IsHome4(dir)); }
            catch (Exception) { return false; }
        }

        static bool IsHome4(string dir)
        {
            try { return !string.IsNullOrEmpty(dir) && File.Exists(Path.Combine(dir, "library.json")) && Directory.Exists(Path.Combine(dir, "versions")); }
            catch (Exception) { return false; }
        }

        static Dictionary<string, object> Json(string path)
        {
            try { return new JavaScriptSerializer().DeserializeObject(File.ReadAllText(path)) as Dictionary<string, object>; }
            catch (Exception) { return null; }
        }

        // version.json's build name: a string, or the launcher's list of its UTF-8 bytes, maybe per platform
        static string BuildName(object v)
        {
            var d = v as Dictionary<string, object>;
            if (d != null) { object w; v = d.TryGetValue("Windows", out w) ? w : d.Values.FirstOrDefault(); }
            if (v is string) return (string)v;
            var list = v as IEnumerable;
            if (list == null) return null;
            try { return Encoding.UTF8.GetString(list.Cast<object>().Select(x => Convert.ToByte(x)).ToArray()); }
            catch (Exception) { return null; }
        }

        // Longshot 4.0: is this profile folder our own one? Its profile.json's ProfileKey holds its own id (a copy the
        // launcher makes of it gets another id)
        public static bool IsOurProfile(string profile)
        {
            var p = string.IsNullOrEmpty(profile) ? null : Json(Path.Combine(profile, "profile.json"));
            return p != null && Str(p, ProfileKey) == Path.GetFileName(profile.TrimEnd('\\'));
        }

        // Longshot 4.0: our own profile, else the player's Default, else their first (tools/longshot_game.py _profile_of)
        static string ProfileOf(string home)
        {
            var all = new List<string>();
            try
            {
                string profiles = Path.Combine(home, "profiles");
                if (Directory.Exists(profiles))
                    all = Directory.GetDirectories(profiles).Where(d => File.Exists(Path.Combine(d, "profile.json")))
                                   .OrderBy(d => Path.GetFileName(d), StringComparer.Ordinal).ToList();
            }
            catch (Exception) { }
            return all.FirstOrDefault(IsOurProfile) ?? all.FirstOrDefault(d => Path.GetFileName(d) == "default")
                ?? all.FirstOrDefault(d => !IsOurProfile(d));
        }

        // Longshot 4.0: the game folder a profile plays. The builder makes one per set of code mods (longshot_build.json
        // lists them) and profiles with the same set share it, so it's the one whose code mods are all on in the
        // profile, the most of them, then the newest; null when no build has a record (tools/longshot_game.py _build_of)
        static string BuildOf(string builds, Dictionary<string, object> prof)
        {
            var on = new HashSet<string>();
            object mods;
            if (prof.TryGetValue("mods", out mods) && mods is IEnumerable)
                foreach (var o in (IEnumerable)mods)
                {
                    var m = o as Dictionary<string, object>;
                    object v;
                    if (m == null || Str(m, "id") == null) continue;
                    if (m.TryGetValue("on", out v) && v is bool && !(bool)v) continue;
                    if (m.TryGetValue("copied", out v) && v is bool && (bool)v) continue;
                    on.Add(Str(m, "id"));
                }
            string best = null;
            int bestN = -1;
            DateTime bestT = DateTime.MinValue;
            try
            {
                foreach (var d in Directory.GetDirectories(builds))
                {
                    var rec = Json(Path.Combine(d, "longshot_build.json"));
                    if (rec == null || !File.Exists(Path.Combine(d, "data", "longshot_romfs.idx"))) continue;
                    object r, list;
                    var ids = new HashSet<string>();
                    var rm = rec.TryGetValue("mods", out r) ? r as Dictionary<string, object> : null;
                    if (rm != null && rm.TryGetValue("mods", out list) && list is IEnumerable)
                        foreach (var o in (IEnumerable)list)
                        {
                            var m = o as Dictionary<string, object>;
                            if (m != null && Str(m, "id") != null) ids.Add(Str(m, "id"));
                        }
                    if (!ids.IsSubsetOf(on)) continue;
                    var t = Directory.GetLastWriteTimeUtc(d);
                    if (ids.Count > bestN || ids.Count == bestN && t > bestT) { best = d; bestN = ids.Count; bestT = t; }
                }
            }
            catch (Exception) { }
            return best;
        }

        // Longshot 4.0: our own profile's game, else the player's Default's (the same choice as tools/longshot_game.py)
        static LongshotGame FromLibrary(string home)
        {
            var g = new LongshotGame { Home = home };
            string profile = ProfileOf(home);
            if (profile == null)
            {
                g.Why = "Longshot has no profile in " + home + " yet: start the launcher once and press Play";
                return g;
            }
            var prof = Json(Path.Combine(profile, "profile.json")) ?? new Dictionary<string, object>();
            var lib = Json(Path.Combine(home, "library.json")) ?? new Dictionary<string, object>();
            string vid = Str(prof, "version"), def = Str(lib, "default");
            if (string.IsNullOrEmpty(vid) || !Directory.Exists(Path.Combine(home, "versions", vid))) vid = def;
            string vdir = string.IsNullOrEmpty(vid) ? null : Path.Combine(home, "versions", vid);
            var info = vdir != null ? Json(Path.Combine(vdir, "version.json")) : null;
            string builds = vdir != null ? Path.Combine(vdir, "builds") : null, folder = null;
            object b;
            string name = info != null && info.TryGetValue("build", out b) ? BuildName(b) : null;
            Func<string, bool> built = d => File.Exists(Path.Combine(d, "data", "longshot_romfs.idx"));
            try
            {
                if (builds != null && Directory.Exists(builds)) folder = BuildOf(builds, prof);
                if (folder == null && name != null && built(Path.Combine(builds, name))) folder = Path.Combine(builds, name);
                else if (folder == null && builds != null && Directory.Exists(builds))
                    folder = Directory.GetDirectories(builds).Where(built).OrderByDescending(Directory.GetLastWriteTimeUtc).FirstOrDefault();
            }
            catch (Exception) { }
            g.Version = info != null ? Str(info, "name") ?? Str(info, "version") : null;
            g.Default = vid == def;
            if (folder == null)
            {
                g.Why = "Longshot " + (g.Version ?? "") + " hasn't built the game in " + home + " yet: press Play in the launcher once, then close the game";
                return g;
            }
            g.Folder = Path.GetFullPath(folder).TrimEnd('\\');
            g.Profile = Path.GetFullPath(profile).TrimEnd('\\');
            g.ProfileName = Str(prof, "name") ?? Path.GetFileName(g.Profile);
            g.OurProfile = IsOurProfile(g.Profile);
            return g;
        }

        // the launcher folder at or above `path`. A game folder is builds\<channel>\<version> under it, even one
        // that's gone.
        public static string HomeOf(string path)
        {
            try
            {
                string d = string.IsNullOrEmpty(path) ? null : Path.GetFullPath(path);
                for (int up = 0; d != null && up < 6; up++, d = Path.GetDirectoryName(d))  // 4.0's game: versions\<id>\builds\<name>
                    if (IsHome(d)) return d.TrimEnd('\\');
            }
            catch (Exception) { }
            return null;
        }

        static string Str(Dictionary<string, object> d, string k) { object v; return d.TryGetValue(k, out v) ? v as string : null; }

        static System.Version Ver(string v)
        {
            System.Version r;
            v = (v ?? "").TrimStart('v', 'V');
            int cut = v.IndexOfAny(new[] { '-', '+', ' ' });
            return System.Version.TryParse(cut > 0 ? v.Substring(0, cut) : v, out r) ? r : new System.Version(0, 0);
        }

        // builds.json's default build, else its newest stable one, else its newest. If builds.json can't be read, a
        // build folder found under builds\ instead.
        static LongshotGame FromHome(string home)
        {
            if (IsHome4(home)) return FromLibrary(home);
            var found = new List<Tuple<string, string, string, bool, string>>();  // folder, version, channel, default, updated
            try
            {
                var top = new JavaScriptSerializer().DeserializeObject(File.ReadAllText(Path.Combine(home, "builds.json"))) as Dictionary<string, object>;
                object list;
                string was = top != null ? Str(top, "home") : null;
                if (top != null && top.TryGetValue("builds", out list) && list is IEnumerable)
                    foreach (var o in (IEnumerable)list)
                    {
                        var b = o as Dictionary<string, object>;
                        string folder = b != null ? Str(b, "folder") : null;
                        if (string.IsNullOrEmpty(folder)) continue;
                        if (!Path.IsPathRooted(folder)) folder = Path.Combine(home, folder);
                        // a portable launcher folder that was moved, its builds moved with it
                        else if (!IsGame(folder) && !string.IsNullOrEmpty(was) && folder.StartsWith(was.TrimEnd('\\') + "\\", StringComparison.OrdinalIgnoreCase))
                            folder = home + folder.Substring(was.TrimEnd('\\').Length);
                        object def;
                        found.Add(Tuple.Create(folder, Str(b, "version"), Str(b, "channel"), b.TryGetValue("default", out def) && def is bool && (bool)def,
                                               Str(b, "updated") ?? Str(b, "created") ?? ""));
                    }
            }
            catch (Exception) { }
            if (!found.Any(f => IsGame(f.Item1)))
            {
                try
                {
                    string builds = Path.Combine(home, "builds");
                    if (Directory.Exists(builds))
                        foreach (var d in Directory.GetDirectories(builds).Concat(Directory.GetDirectories(builds).SelectMany(Directory.GetDirectories)))
                            if (IsGame(d))
                            {
                                string parent = Path.GetFileName(Path.GetDirectoryName(d));
                                found.Add(Tuple.Create(d, Path.GetFileName(d), parent == "builds" ? "" : parent, false, ""));
                            }
                }
                catch (Exception) { }
            }
            var pick = found.Where(f => IsGame(f.Item1))
                            .OrderByDescending(f => f.Item4)
                            .ThenByDescending(f => string.Equals(f.Item3, "stable", StringComparison.OrdinalIgnoreCase))
                            .ThenByDescending(f => Ver(f.Item2))
                            .ThenByDescending(f => f.Item5, StringComparer.Ordinal).FirstOrDefault();
            var g = new LongshotGame { Home = home };
            if (pick != null)
            {
                g.Folder = Path.GetFullPath(pick.Item1).TrimEnd('\\');
                g.Version = pick.Item2;
                g.Default = pick.Item4;
            }
            return g;
        }

        // the game for what the player picked. A game folder (or its romfs) is used as it is. A launcher folder, or a
        // game folder that's gone from under one (builds\rc after Launcher 1.2.0), goes through builds.json.
        public static LongshotGame Find(string picked)
        {
            string p = (picked ?? "").Trim().Trim('"').TrimEnd('\\', '/');
            if (p == "") return new LongshotGame();
            try { p = Path.GetFullPath(p.Length == 2 && p[1] == ':' ? p + "\\" : p).TrimEnd('\\'); }
            catch (Exception) { return new LongshotGame(); }
            if (string.Equals(Path.GetFileName(p), "romfs", StringComparison.OrdinalIgnoreCase) && IsGame(Path.GetDirectoryName(p)))
                p = Path.GetDirectoryName(p);
            if (IsGame(p))
            {
                string above = HomeOf(p);
                if (!IsHome4(above)) return new LongshotGame { Folder = p, Picked = true, Home = above };
                return FromLibrary(above);  // an old 3.x build folder: the launcher plays its 4.0 game now
            }
            string home = HomeOf(p);  // the launcher folder itself, or one below it (builds, builds\stable, a gone build)
            return home != null ? FromHome(home) : new LongshotGame();
        }

        // For a saved folder that isn't a game any more (Launcher 1.2.0 moved builds\rc away) under a launcher folder
        // that has a game, this returns that launcher folder, used from then on. null means nothing to change.
        public static string Migrated(string saved)
        {
            string p = (saved ?? "").Trim().Trim('"').TrimEnd('\\', '/');
            try
            {
                if (p == "" || IsGame(p) || IsGame(Path.GetDirectoryName(p) ?? "") || IsHome(p)) return null;
                string home = HomeOf(p);
                return home != null && FromHome(home).Folder != "" ? home : null;
            }
            catch (Exception) { return null; }
        }

        // On the first run, a launcher folder in a usual place (its installed folder, or a portable one at a drive's
        // root or in your user folder), or "" and the box asks for one.
        static string hint;
        public static string Hint()
        {
            if (hint != null) return hint;
            var places = new List<string> { Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "LongshotLauncher"),
                                            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "LongshotLauncher-data") };
            try
            {
                foreach (var dr in DriveInfo.GetDrives())
                    if (dr.DriveType == DriveType.Fixed && dr.IsReady) places.Add(Path.Combine(dr.RootDirectory.FullName, "LongshotLauncher-data"));
            }
            catch (Exception) { }
            hint = places.FirstOrDefault(h => IsHome(h) && FromHome(h).Folder != "") ?? "";
            return hint;
        }

        // Longshot's Mods tab keeps its switches in mods.json ({"mods": [{"id": folder, "enabled": ...}]}). It's
        // <launcher folder>\user\mods.json for the builds the launcher starts, and <game folder>\mods.json when the
        // game is started by itself. Returns the list that has the randomizer's mod switched off, or null.
        public string SwitchedOff()
        {
            if (Four)  // the profile's list: {"mods": [{"id", "path", "on"}]}
            {
                string f = Path.Combine(Profile, "profile.json");
                var top = Json(f);
                object mods;
                if (top != null && top.TryGetValue("mods", out mods) && mods is IEnumerable)
                    foreach (var o in (IEnumerable)mods)
                    {
                        var m = o as Dictionary<string, object>;
                        object on;
                        if (m != null && Str(m, "id") == ModId4 && m.TryGetValue("on", out on) && on is bool && !(bool)on) return f;
                    }
                return null;
            }
            var lists = new List<string>();
            if (Home != null) lists.Add(Path.Combine(Home, "user", "mods.json"));
            if (Folder != "") lists.Add(Path.Combine(Folder, "mods.json"));
            foreach (var f in lists)
            {
                try
                {
                    if (!File.Exists(f)) continue;
                    var top = new JavaScriptSerializer().DeserializeObject(File.ReadAllText(f)) as Dictionary<string, object>;
                    object mods;
                    if (top == null || !top.TryGetValue("mods", out mods) || !(mods is IEnumerable)) continue;
                    foreach (var o in (IEnumerable)mods)
                    {
                        var m = o as Dictionary<string, object>;
                        object on;
                        if (m != null && Str(m, "id") == ModName && m.TryGetValue("enabled", out on) && on is bool && !(bool)on) return f;
                    }
                }
                catch (Exception) { }
            }
            return null;
        }

        // the game folder the way the player reads it, relative to the launcher folder when it's under it
        // (builds\stable\v3.1.0)
        public string Short()
        {
            if (Four) return "Longshot " + (Version ?? "4");  // its game folder's name is a hash, no help to anyone
            return Home != null && Folder.StartsWith(Home + "\\", StringComparison.OrdinalIgnoreCase) ? Folder.Substring(Home.Length + 1) : Folder;
        }
    }

    // Parts
    class HeaderBar : UiControl
    {
        public Image Logo;
        public string Title = "Rando of Time", Sub = "The Ocarina of Time remake randomizer. Every setting here is one the remake can make.";

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.Clear(Pal.Bg);
            g.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic;
            int s = Px(36), x = Px(16);
            if (Logo != null) g.DrawImage(Logo, new Rectangle(x, (Height - s) / 2, s, s));
            int tx = x + s + Px(12);
            var tf = F(17f, FontStyle.Bold, Fonts.Serif);
            var tr = new Rectangle(tx, 0, Width - tx, Height);
            Gfx.Text(g, Title, tf, tr, Pal.Gold, Gfx.Left);
            int tw = TextRenderer.MeasureText(g, Title, tf, tr.Size, Gfx.Left).Width;
            if (tx + tw + Px(24) < Width - Px(20))
                Gfx.Text(g, Sub, F(9.5f), new Rectangle(tx + tw + Px(18), Px(3), Width - tx - tw - Px(36), Height), Pal.TextDim, Gfx.Left);
            using (var pen = new Pen(Pal.GoldDim)) g.DrawLine(pen, 0, Height - 1, Width, Height - 1);
        }
    }

    // where the seed goes: four radio rows on the wood column
    class TargetList : UiControl
    {
        public static readonly string[][] Targets =
        {
            new[] { "longshot", "Longshot", "installs as a mod" },
            new[] { "rekarina", "Rekarina", "its mods folder" },
            new[] { "sdcard", "Switch console", "its SD card, Atmosphere" },
            new[] { "emulator", "Switch emulator", "the game's mod folder" },
        };
        public string Value = "longshot";
        public event Action Changed;
        int hover = -1;

        public TargetList() { Cursor = Cursors.Hand; TabStop = true; BackColor = Pal.Panel; }

        Rectangle Row(int i) { int h = Height / 4; return new Rectangle(0, i * h, Width, h); }

        int At(Point p) { for (int i = 0; i < 4; i++) if (Row(i).Contains(p)) return i; return -1; }

        protected override void OnMouseMove(MouseEventArgs e) { int h = At(e.Location); if (h != hover) { hover = h; Invalidate(); } base.OnMouseMove(e); }
        protected override void OnMouseLeave(EventArgs e) { hover = -1; Invalidate(); base.OnMouseLeave(e); }

        protected override void OnMouseDown(MouseEventArgs e)
        {
            Focus();
            int i = At(e.Location);
            if (i >= 0) Pick(Targets[i][0]);
            base.OnMouseDown(e);
        }

        public void Pick(string v)
        {
            if (v == Value) return;
            Value = v;
            Invalidate();
            if (Changed != null) Changed();
        }

        protected override bool IsInputKey(Keys k) { return k == Keys.Up || k == Keys.Down || base.IsInputKey(k); }

        protected override void OnKeyDown(KeyEventArgs e)
        {
            int i = Array.FindIndex(Targets, t => t[0] == Value);
            if (e.KeyCode == Keys.Down)
            {
                Pick(Targets[(i + 1) % 4][0]);
                e.Handled = true;
            }
            if (e.KeyCode == Keys.Up)
            {
                Pick(Targets[(i + 3) % 4][0]);
                e.Handled = true;
            }
            base.OnKeyDown(e);
        }

        protected override void OnGotFocus(EventArgs e) { Invalidate(); base.OnGotFocus(e); }
        protected override void OnLostFocus(EventArgs e) { Invalidate(); base.OnLostFocus(e); }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.Clear(Pal.Panel);
            Gfx.Smooth(g);
            for (int i = 0; i < 4; i++)
            {
                var r = Row(i);
                bool sel = Targets[i][0] == Value;
                if (i == hover) Gfx.Fill(g, new Rectangle(r.X, r.Y + Px(1), r.Width, r.Height - Px(2)), Px(4), Pal.Hover);
                var dot = new RectangleF(r.X + Px(8), r.Y + (r.Height - Px(16)) / 2f, Px(16), Px(16));
                Gfx.Fill(g, dot, Px(8), Pal.Deep);
                Gfx.Stroke(g, dot, Px(8), sel ? Pal.Gold : Pal.GoldDim, Math.Max(1.5f, 1.6f * S));
                if (sel) Gfx.Fill(g, new RectangleF(dot.X + Px(4), dot.Y + Px(4), Px(8), Px(8)), Px(4), Pal.Gold);
                var tf = F(10f, sel ? FontStyle.Bold : FontStyle.Regular);
                var tr = new Rectangle(r.X + Px(32), r.Y, r.Width - Px(36), r.Height);
                Gfx.Text(g, Targets[i][1], tf, tr, sel ? Pal.GoldHi : Pal.Text, Gfx.Left);
                int tw = TextRenderer.MeasureText(g, Targets[i][1], tf, tr.Size, Gfx.Left).Width;
                Gfx.Text(g, "(" + Targets[i][2] + ")", F(9f), new Rectangle(tr.X + tw + Px(4), r.Y, tr.Right - tr.X - tw - Px(4), r.Height), Pal.TextDim, Gfx.Left);
                if (sel && Focused) Gfx.Stroke(g, new Rectangle(r.X, r.Y + Px(1), r.Width, r.Height - Px(2)), Px(4), Pal.GoldDim, 1f);
            }
        }
    }

    // The settings tabs across the top, like the old window had them (gold for the open one), each with its count
    // of changed settings. A name is never cut. The strip tries slightly smaller type and padding first, and if the
    // window is too narrow for one row it wraps the tabs onto a second row, like Windows' classic tab rows do.
    class TabStrip : UiControl
    {
        public readonly List<Page> Pages = new List<Page>();
        public int Selected;
        public Func<Page, int> Changed = p => 0;
        public event Action<int> Picked;
        int hover = -1;
        readonly List<Rectangle> tabs = new List<Rectangle>();
        float fontPt = 10.5f;

        static readonly float[][] Fits = { new[] { 10.5f, 26f }, new[] { 10f, 20f }, new[] { 9.5f, 16f }, new[] { 9f, 12f } };
        const int Gap = 3, RowH = 38;

        public TabStrip() { BackColor = Pal.Bg; Cursor = Cursors.Hand; }

        int TabWidth(Page p, float pt, float pad)
        {
            int w = TextRenderer.MeasureText(p.Title, F(pt, FontStyle.Bold, Fonts.Serif), new Size(4000, 200),
                                             TextFormatFlags.SingleLine | TextFormatFlags.NoPrefix).Width + Px(pad);
            int n = Changed(p);
            if (n > 0) w += TextRenderer.MeasureText(n.ToString(), F(8.5f, FontStyle.Bold)).Width + Px(16);
            return w;
        }

        // lays the tabs out for `width` and returns how many rows it needs
        int Arrange(int width, List<Rectangle> into)
        {
            into.Clear();
            int gap = Px(Gap), rowH = Px(RowH);
            foreach (var fit in Fits)
            {
                var ws = Pages.Select(p => TabWidth(p, fit[0], fit[1])).ToList();
                if (ws.Sum() + gap * Math.Max(0, ws.Count - 1) <= width)
                {
                    fontPt = fit[0];
                    int x = 0;
                    foreach (int w in ws)
                    {
                        into.Add(new Rectangle(x, 0, w, rowH));
                        x += w + gap;
                    }
                    return 1;
                }
            }
            fontPt = Fits[1][0];
            int rows = 1, xx = 0;
            foreach (var p in Pages)
            {
                int w = Math.Min(width, TabWidth(p, Fits[1][0], Fits[1][1]));
                if (xx > 0 && xx + w > width)
                {
                    rows++;
                    xx = 0;
                }
                into.Add(new Rectangle(xx, (rows - 1) * (rowH + gap), w, rowH));
                xx += w + gap;
            }
            return rows;
        }

        public int HeightFor(int width)
        {
            int rows = Arrange(width, new List<Rectangle>());
            return rows * Px(RowH) + (rows - 1) * Px(Gap) + Px(2);
        }

        int At(Point p) { for (int i = 0; i < tabs.Count; i++) if (tabs[i].Contains(p)) return i; return -1; }

        protected override void OnMouseMove(MouseEventArgs e) { int h = At(e.Location); if (h != hover) { hover = h; Invalidate(); } base.OnMouseMove(e); }
        protected override void OnMouseLeave(EventArgs e) { hover = -1; Invalidate(); base.OnMouseLeave(e); }

        protected override void OnMouseDown(MouseEventArgs e)
        {
            int i = At(e.Location);
            if (i >= 0 && Picked != null) Picked(i);
            base.OnMouseDown(e);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.Clear(Pal.Bg);
            Gfx.Smooth(g);
            int rows = Arrange(Width, tabs);
            var f = F(fontPt, FontStyle.Bold, Fonts.Serif);
            int lastRowY = tabs.Count > 0 ? tabs.Max(t => t.Y) : 0;
            for (int i = 0; i < tabs.Count; i++)
            {
                var r = tabs[i];
                bool sel = i == Selected;
                bool bottomRow = r.Y == lastRowY;
                // the bottom row's tabs run into the page (square bottoms), upper rows are whole
                var shape = new RectangleF(r.X, r.Y, r.Width, bottomRow ? r.Height + Px(6) : r.Height);
                Gfx.Fill(g, shape, Px(5), sel ? Pal.Gold : i == hover ? Pal.Hover : Pal.Panel);
                if (!sel) Gfx.Stroke(g, shape, Px(5), Pal.Border, 1f);
                int n = Changed(Pages[i]);
                int right = r.Right - Px(8);
                if (n > 0)
                {
                    var bf = F(8.5f, FontStyle.Bold);
                    string t = n.ToString();
                    int bw = Math.Max(Px(18), TextRenderer.MeasureText(g, t, bf).Width + Px(6));
                    var br = new Rectangle(right - bw, r.Y + (r.Height - Px(18)) / 2, bw, Px(18));
                    Gfx.Fill(g, br, Px(9), sel ? Pal.GoldInk : Pal.GoldDim);
                    Gfx.Text(g, t, bf, br, sel ? Pal.Gold : Pal.GoldInk, Gfx.Center);
                    right = br.Left - Px(4);
                }
                var tr = new Rectangle(r.X, r.Y, right - r.X + (n > 0 ? 0 : Px(8)), r.Height);
                if (n > 0) tr = new Rectangle(r.X + Px(4), r.Y, right - r.X - Px(4), r.Height);
                Gfx.Text(g, Pages[i].Title, f, tr, sel ? Pal.GoldInk : Pal.Text, n > 0 ? Gfx.Center : Gfx.Center);
            }
            using (var b = new SolidBrush(Pal.Gold)) g.FillRectangle(b, 0, Height - Px(2), Width, Px(2));
        }
    }

    // the left column: where the seed goes, the game files, the preset and settings files, the seed, and the two big
    // buttons
    class LeftPanel : UiControl
    {
        public readonly TargetList Targets = new TargetList();
        public readonly TextField PathBox = new TextField { Cue = "Pick a folder", FontPt = 9.5f };
        public readonly TextField RomfsBox = new TextField { Cue = "Empty: Longshot's copy", FontPt = 9.5f };
        public readonly FlatButton Browse = new FlatButton { Text = "Browse...", FontPt = 9.5f };
        public readonly FlatButton Browse2 = new FlatButton { Text = "Browse...", FontPt = 9.5f };
        // undoes the seed where it went, so Longshot's original files come back or the seed's mod files go
        // (MainWindow.Restore)
        public readonly FlatButton Restore = new FlatButton { Text = "Restore the original game", FontPt = 9.5f };
        public readonly TextField Seed = new TextField { FontPt = 12f, Cue = "Seed", FontFamily = Fonts.Serif, FontStyle = FontStyle.Bold };
        public readonly FlatButton Dice = new FlatButton { Text = "New", FontPt = 9.5f };
        public readonly FlatButton Load = new FlatButton { Text = "Load settings", FontPt = 9.5f };
        public readonly FlatButton Save = new FlatButton { Text = "Save settings", FontPt = 9.5f };
        public readonly FlatButton Preset = new FlatButton { Text = "Preset: Default", FontPt = 10f, Drop = true };
        public string PresetAbout = "";  // what the preset does, under its name
        public readonly FlatButton Tracker = new FlatButton { Text = "Open the tracker" };
        public readonly ProgressButton Make = new ProgressButton { Text = "Make the seed", Kind = ButtonKind.Primary, FontPt = 12f };
        public string PathTitle = "", RomfsTitle = "";
        public bool ShowRomfs = true;  // Longshot has its own game files, so there's no box to fill
        public const string Note = "Point at a setting for its explanation; right-click it to set it back. Begin a NEW file for each seed.";
        int yHead1, yPathLabel, yRomfsLabel, yHead2, yAbout, aboutH, yHead3, yNote, noteBottom;
        // The two big buttons sit on their own footer. When a short window can't hold everything above them (a long
        // folder path wraps over several lines), that part scrolls under the footer instead of running into the
        // buttons. You scroll with the mouse wheel or by tabbing to a field, and a thin bar at the right shows where
        // you are.
        readonly UiControl footer = new UiControl { BackColor = Pal.Panel };
        int scroll, maxScroll;

        public LeftPanel()
        {
            BackColor = Pal.Panel;
            var above = new Control[] { Targets, PathBox, Browse, RomfsBox, Browse2, Restore, Preset, Load, Save, Seed, Dice };
            foreach (Control c in above)
            {
                Controls.Add(c);
                c.Enter += (s, e) => Reveal((Control)s);
            }
            footer.Controls.Add(Tracker);
            footer.Controls.Add(Make);
            Controls.Add(footer);
            footer.BringToFront();
            footer.Paint += (s, e) =>  // a hairline on the footer's edge while something is scrolled under it
            {
                if (scroll < maxScroll)
                    using (var pen = new Pen(Pal.GoldDim)) e.Graphics.DrawLine(pen, Px(14), 0, footer.Width - Px(14), 0);
            };
            foreach (var t in new[] { PathBox, RomfsBox, Seed }) t.BackColor = Pal.Panel;
            foreach (var t in new[] { PathBox, RomfsBox })
            {
                t.WrapLines = true;  // a long folder path wraps, never cut
                t.Box.TextChanged += (s, e) => PerformLayout();
            }
        }

        public void ShowPreset(string name, string about)
        {
            Preset.Text = "Preset: " + name;
            PresetAbout = about ?? "";
            PerformLayout();
            Invalidate();
        }

        protected override void OnMouseWheel(MouseEventArgs e)
        {
            ScrollBy(-e.Delta * Px(48) / 120);
            base.OnMouseWheel(e);
        }

        public void ScrollBy(int px)  // also used by the --scroll left:N test option
        {
            if (maxScroll == 0) return;
            scroll = Math.Max(0, Math.Min(maxScroll, scroll + px));
            PerformLayout();
            Invalidate();
            footer.Invalidate();
        }

        void Reveal(Control c)  // a field reached with Tab is scrolled into sight
        {
            if (maxScroll == 0) return;
            if (c.Bottom > footer.Top) scroll = Math.Min(maxScroll, scroll + c.Bottom - footer.Top + Px(8));
            else if (c.Top < 0) scroll = Math.Max(0, scroll + c.Top - Px(8));
            else return;
            PerformLayout();
            Invalidate();
            footer.Invalidate();
        }

        protected override void OnLayout(LayoutEventArgs e)
        {
            int pad = Px(14), w = Width - 2 * pad, x = pad, gap = Px(6);
            bool tight = Height < Px(560);  // a short window (a small laptop screen)
            // the footer has the buttons at the bottom like before, and its top is where the space above them ended
            int footTop = tight ? Height - pad - Px(44) - Px(8) : Height - pad - Px(46) - Px(8) - Px(34) - Px(8);
            footer.SetBounds(0, footTop, Math.Max(0, Width - 1), Math.Max(0, Height - footTop));
            int fb = footer.Height - pad;
            if (tight)
            {
                int tw = (w - gap) * 2 / 5;
                Tracker.SetBounds(x, fb - Px(44), tw, Px(44));
                Make.SetBounds(x + tw + gap, fb - Px(44), w - tw - gap, Px(44));
            }
            else
            {
                Make.SetBounds(x, fb - Px(46), w, Px(46));
                Tracker.SetBounds(x, Make.Top - Px(8) - Px(34), w, Px(34));
            }
            noteBottom = footTop;
            // everything above, scrolled. However much doesn't fit is how far it can scroll
            maxScroll = Math.Max(0, PlaceAbove(0) - footTop);
            scroll = Math.Min(scroll, maxScroll);
            PlaceAbove(scroll);
            footer.Invalidate();
            base.OnLayout(e);
        }

        // lays out everything above the footer, scrolled up by `off`, and returns where it ends unscrolled
        int PlaceAbove(int off)
        {
            int pad = Px(14), w = Width - 2 * pad, x = pad, y = Px(10) - off;
            int bw = Px(82), fh = Px(30), gap = Px(6);
            bool tight = Height < Px(560);
            yHead1 = y; y += Px(28);
            Targets.SetBounds(x - Px(4), y, w + Px(8), Px(4 * (tight ? 26 : 30))); y = Targets.Bottom + Px(tight ? 6 : 10);
            yPathLabel = y; y += LabelHeight(PathTitle, w);
            int ph = PathBox.HeightFor(w - bw - gap, fh);
            PathBox.SetBounds(x, y, w - bw - gap, ph); Browse.SetBounds(x + w - bw, y, bw, fh); y += ph + Px(10);
            yRomfsLabel = y; y += LabelHeight(RomfsTitle, w);
            RomfsBox.Visible = Browse2.Visible = ShowRomfs;
            if (ShowRomfs)
            {
                int rh = RomfsBox.HeightFor(w - bw - gap, fh);
                RomfsBox.SetBounds(x, y, w - bw - gap, rh); Browse2.SetBounds(x + w - bw, y, bw, fh); y += rh + Px(8);
            }
            else y += Px(2);
            Restore.SetBounds(x, y, w, fh); y += fh + Px(14);
            yHead2 = y; y += Px(28);
            Preset.SetBounds(x, y, w, Px(34)); y += Px(34) + Px(6);
            yAbout = y; aboutH = string.IsNullOrEmpty(PresetAbout) ? 0 : LabelHeight(PresetAbout, w); y += aboutH + Px(4);
            int half = (w - gap) / 2;
            Load.SetBounds(x, y, half, fh); Save.SetBounds(x + half + gap, y, w - half - gap, fh); y += fh + Px(14);
            yHead3 = y; y += Px(28);
            Seed.SetBounds(x, y, w - Px(64) - gap, Px(34)); Dice.SetBounds(x + w - Px(64), y, Px(64), Px(34)); y += Px(34) + Px(10);
            yNote = y;
            return y + off;
        }

        int LabelHeight(string t, int w)
        {
            return TextRenderer.MeasureText(t ?? "", F(9f), new Size(w, 1000), Gfx.Wrap).Height + Px(5);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.Clear(Pal.Panel);
            int pad = Px(14), w = Width - 2 * pad;
            var hf = F(12.5f, FontStyle.Bold, Fonts.Serif);
            Gfx.Text(g, "Where the seed goes", hf, new Rectangle(pad, yHead1, w, Px(28)), Pal.Gold, Gfx.Left);
            Gfx.Text(g, PathTitle, F(9f), new Rectangle(pad, yPathLabel, w, LabelHeight(PathTitle, w)), Pal.Gold, Gfx.Wrap);
            Gfx.Text(g, RomfsTitle, F(9f), new Rectangle(pad, yRomfsLabel, w, LabelHeight(RomfsTitle, w)), Pal.Gold, Gfx.Wrap);
            Gfx.Text(g, "Settings", hf, new Rectangle(pad, yHead2, w, Px(28)), Pal.Gold, Gfx.Left);
            if (aboutH > 0) Gfx.Text(g, PresetAbout, F(9f), new Rectangle(pad, yAbout, w, aboutH), Pal.TextDim, Gfx.Wrap);
            Gfx.Text(g, "Seed", hf, new Rectangle(pad, yHead3, w, Px(28)), Pal.Gold, Gfx.Left);
            if (noteBottom - yNote > Px(40))
                Gfx.Text(g, Note, F(9f), new Rectangle(pad, yNote, w, noteBottom - yNote), Pal.TextDim, Gfx.Wrap);
            if (maxScroll > 0)  // a thin bar along the right, above the footer, shows where the scrolled part is
            {
                int track = noteBottom, thumb = Math.Max(Px(24), track * track / (track + maxScroll));
                int ty = (track - thumb) * scroll / maxScroll;
                using (var b = new SolidBrush(Pal.GoldDim)) g.FillRectangle(b, Width - Px(6), ty, Px(3), thumb);
            }
            using (var pen = new Pen(Pal.GoldDim)) g.DrawLine(pen, Width - 1, 0, Width - 1, Height);
        }
    }

    // the log at the bottom, as a terminal, with the current step and a progress line while a seed is made
    class LogPanel : UiControl
    {
        public readonly TextBox Box = new TextBox
        {
            ReadOnly = true, Multiline = true, ScrollBars = ScrollBars.Vertical, BorderStyle = BorderStyle.None, WordWrap = true,
            BackColor = Pal.Deep, ForeColor = Pal.Text
        };
        public string Status = "Ready";
        public Color StatusColour = Pal.TextDim;
        public bool Busy;
        public double Progress = -1;  // share done while a seed is made (bar under the header), < 0 is a sliding light
        public string Elapsed = "";   // the time since the run began, at the header's right
        int phase;
        readonly System.Windows.Forms.Timer anim = new System.Windows.Forms.Timer { Interval = 33 };

        public LogPanel()
        {
            BackColor = Pal.Bg;
            Controls.Add(Box);
            anim.Tick += (s, e) => { phase = (phase + 1) % 100000; Invalidate(new Rectangle(0, Px(26), Width, Px(4))); };
        }

        protected override void OnHandleCreated(EventArgs e) { base.OnHandleCreated(e); Native.DarkControl(Box); }

        public void SetBusy(bool b)
        {
            Busy = b;
            if (b) anim.Start(); else anim.Stop();
            Invalidate();
        }

        protected override void OnLayout(LayoutEventArgs e)
        {
            Box.Font = Fonts.Get(Dpi, 9.5f, FontStyle.Regular, Fonts.Mono);
            Box.SetBounds(Px(14), Px(36), Width - Px(20), Height - Px(44));
            base.OnLayout(e);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.Clear(Pal.Deep);
            using (var b = new SolidBrush(Pal.Bg)) g.FillRectangle(b, 0, 0, Width, Px(28));
            using (var pen = new Pen(Pal.GoldDim)) g.DrawLine(pen, 0, Px(28), Width, Px(28));
            var hf = F(10.5f, FontStyle.Bold, Fonts.Serif);
            Gfx.Text(g, "Log", hf, new Rectangle(Px(14), 0, Px(60), Px(28)), Pal.Gold, Gfx.Left);
            int ew = 0;
            if (Busy && Elapsed != "")
            {
                var ef = F(9f);
                ew = TextRenderer.MeasureText(Elapsed, ef).Width + Px(4);
                Gfx.Text(g, Elapsed, ef, new Rectangle(Width - Px(14) - ew, 0, ew, Px(28)), Pal.TextFaint, Gfx.Right);
                ew += Px(12);
            }
            Gfx.Text(g, Status, F(9f), new Rectangle(Px(60), 0, Width - Px(74) - ew, Px(28)), StatusColour, Gfx.Left);
            if (Busy && Progress >= 0)  // the share done, with a light running along it
            {
                int fw = (int)(Width * Math.Min(1.0, Progress));
                using (var b = new SolidBrush(Pal.GoldDim)) g.FillRectangle(b, 0, Px(27), Width, Px(3));
                using (var b = new SolidBrush(Pal.Gold)) g.FillRectangle(b, 0, Px(27), fw, Px(3));
                int lw = Math.Max(Px(40), Width / 8);
                int lx = (int)((phase * Px(6)) % (fw + lw)) - lw;
                if (fw > Px(6))
                    using (var b = new SolidBrush(Pal.GoldHi))
                        g.FillRectangle(b, Math.Max(0, lx), Px(27), Math.Min(fw, lx + lw) - Math.Max(0, lx), Px(3));
            }
            else if (Busy)
            {
                int bw = Math.Max(Px(80), Width / 5);
                int x = (int)((phase * Px(8)) % (Width + bw)) - bw;
                using (var b = new SolidBrush(Pal.Gold)) g.FillRectangle(b, Math.Max(0, x), Px(27), Math.Min(Width, x + bw) - Math.Max(0, x), Px(3));
            }
        }
    }

    // The Make button doubles as the progress bar while a seed is made. Gold fills it from the left, a soft light runs
    // along the gold so it never looks stuck, and the label says how far (ink on the gold, light on the wood).
    // Label holds the forms to try, longest first, one per line. The first one that fits is shown, so it's never cut.
    class ProgressButton : FlatButton
    {
        public double Progress = -1;   // 0..1 while a seed is made, < 0 is the plain button
        public bool Indeterminate;     // a step with no share to show (the first run's preparation), a light sweeps it
        public string Label = "";
        int frame;

        public void Show(double progress, bool indeterminate, string label, int animFrame)
        {
            Progress = progress; Indeterminate = indeterminate; Label = label ?? ""; frame = animFrame;
            Cursor = progress >= 0 ? Cursors.Default : Cursors.Hand;
            Invalidate();
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            if (Progress < 0)
            {
                base.OnPaint(e);
                return;
            }
            var g = e.Graphics;
            g.Clear(Parent != null ? Parent.BackColor : Pal.Bg);
            Gfx.Smooth(g);
            var r = new RectangleF(0.5f, 0.5f, Width - 1, Height - 1);
            float rad = Px(4);
            Gfx.Fill(g, r, rad, Pal.Deep);
            var fill = Indeterminate ? RectangleF.Empty : new RectangleF(0, 0, (float)(Width * Math.Min(1.0, Progress)), Height);
            var keep = g.Clip;
            using (var path = Gfx.Round(r, rad))
            {
                g.SetClip(path, CombineMode.Intersect);
                if (fill.Width > 0)
                    using (var b = new SolidBrush(Pal.Gold)) g.FillRectangle(b, fill);
                float span = Indeterminate ? Width : fill.Width, band = Math.Max(Px(40), Width / 5f);
                if (span > Px(6))  // the light makes one pass every 3 s (90 frames)
                {
                    float x = -band + (span + band) * (frame % 90) / 90f;
                    var lr = new RectangleF(x, 0, band, Height);
                    using (var lb = new LinearGradientBrush(lr, Color.Transparent, Color.Transparent, LinearGradientMode.Horizontal))
                    {
                        var glow = Color.FromArgb(Indeterminate ? 120 : 90, 255, 244, 210);
                        lb.InterpolationColors = new ColorBlend
                        {
                            Colors = new[] { Color.FromArgb(0, glow), glow, Color.FromArgb(0, glow) },
                            Positions = new[] { 0f, 0.5f, 1f }
                        };
                        g.SetClip(Indeterminate ? r : fill, CombineMode.Intersect);
                        g.FillRectangle(lb, lr);
                    }
                }
            }
            g.Clip = keep;
            Gfx.Stroke(g, r, rad, Pal.Gold, Math.Max(1f, S));
            var font = F(FontPt + 1f, FontStyle.Bold, Fonts.Serif);
            string[] forms = Label.Split('\n');
            string text = forms.FirstOrDefault(t => TextRenderer.MeasureText(t, font).Width <= Width - Px(16)) ?? forms.Last();
            Gfx.Text(g, text, font, ClientRectangle, Pal.Text, Gfx.Center);
            if (fill.Width > 0)  // the same label in ink where the gold is under it
            {
                g.SetClip(fill);
                Gfx.Text(g, text, font, ClientRectangle, Pal.GoldInk, Gfx.Center);
                g.Clip = keep;
            }
        }
    }

    // Each step is weighted by how long it took last time on this PC (AppConfig.StepSeconds), or by typical timings on
    // the first run. The tool's "@progress F" lines (tools/progress.py) move it, and it eases forward between updates.
    // Before the first report it goes by the clock against the step's usual time up to 80%, then slows down toward 95%
    // until the step ends. Progress never goes backward. Unplanned steps like first-run setup show an indeterminate
    // bar. The worker reports progress and the window reads it on a timer.
    class RunProgress
    {
        static readonly Dictionary<string, double> Typical = new Dictionary<string, double>
        {
            { "generate", 5 }, { "patch", 9 }, { "cosmetics_check", 0.5 }, { "check", 9 },
            { "install", 4 }, { "rekarina", 4 }, { "export", 2 }
        };

        public static string[] Plan(string target)
        {
            var steps = new List<string> { "generate", "patch", "check" };  // the cosmetics check runs beside "check"
            if (target == "longshot") steps.Add("install");
            else
            {
                if (target == "rekarina") steps.Add("rekarina");
                steps.Add("export");
            }
            return steps.ToArray();
        }

        readonly object gate = new object();
        readonly List<string> keys;
        readonly Dictionary<string, double> weight = new Dictionary<string, double>();
        readonly double total;
        int cur = -1;
        string curKey;
        DateTime curStart, reportedAt;
        double reported = -1, curShare, best;
        public readonly DateTime Started = DateTime.Now;
        public readonly Dictionary<string, double> Took = new Dictionary<string, double>();  // seconds, steps that worked
        public bool Indeterminate { get { lock (gate) return cur < 0 && curKey != null; } }

        public RunProgress(string[] plan, Dictionary<string, double> learned)
        {
            keys = plan.ToList();
            foreach (var k in keys)
            {
                double s;
                weight[k] = learned != null && learned.TryGetValue(k, out s) && s > 0.1 ? s : Typical[k];
            }
            total = keys.Sum(k => weight[k]);
        }

        public void Start(string key)
        {
            lock (gate)
            {
                curKey = key; curStart = DateTime.Now; reported = -1; curShare = 0;
                cur = keys.IndexOf(key);
            }
        }

        public void Report(double share)
        {
            lock (gate) { reported = Math.Max(reported, Math.Min(1.0, share)); reportedAt = DateTime.Now; }
        }

        public void End(string key, bool ok)
        {
            lock (gate)
            {
                if (ok) Took[key] = (DateTime.Now - curStart).TotalSeconds;
                if (cur >= 0 && ok) curShare = 1;
                if (cur < 0) curKey = null;
            }
        }

        public double Overall()
        {
            lock (gate)
            {
                if (cur < 0) return best;
                double w = weight[keys[cur]], f = reported;
                if (f >= 0)  // between reports it creeps on with the clock (12% of the step at most, below 98%)
                    f = Math.Min(0.98, f + 0.12 * (1 - Math.Exp(-(DateTime.Now - reportedAt).TotalSeconds / 3)));
                else
                {
                    double x = (DateTime.Now - curStart).TotalSeconds / w;
                    f = x < 0.8 ? x : 0.8 + 0.15 * (1 - Math.Exp(-(x - 0.8) * 3));
                }
                curShare = Math.Max(curShare, Math.Min(1.0, f));
                double before = keys.Take(cur).Sum(k => weight[k]);
                best = Math.Max(best, Math.Min(1.0, (before + w * curShare) / total));
                return best;
            }
        }
    }

    // Window
    class MainWindow : DpiForm
    {
        readonly string root;   // the randomizer's folder (tools\rando\generate.py inside)
        readonly string pyRoot; // the same folder the way Python gets it, its short (8.3) form when it has one
        public int ForceDpi;    // --dpi N for testing, lays it out as at that scaling
        readonly AppConfig cfg = AppConfig.Load();
        readonly List<Setting> settings = new List<Setting>();
        readonly List<string> ootrPresets = new List<string>();  // tournament and community presets, by name (the schema's "presets")
        // our presets (the schema's "app_presets", from config/presets): a name, what it does and the values it sets
        class Preset
        {
            public string Name, About;
            public Dictionary<string, object> Values;
            public Dictionary<string, string> Keys;  // every setting's value as CurrentPreset compares it, made on first use
        }
        readonly List<Preset> presets = new List<Preset>();
        // the schema's "quick_setup" (config/quick_setup.json): rows that each pick values for their own settings
        class QuickChoice
        {
            public string Id, Name, About;
            public Dictionary<string, object> Values;
        }
        class QuickRow
        {
            public string Name;
            public List<string> Owns;
            public List<QuickChoice> Choices = new List<QuickChoice>();
            public Setting St;
        }
        readonly List<QuickRow> quickRows = new List<QuickRow>();
        const string QuickBlurb = "Pick one of each, in any mix: each row only changes its own settings, and the other tabs have "
                                  + "every setting there is. A preset on the left fills these in for you.";
        string presetFrom;  // the preset or file the settings came from, for "changed from" once you change them
        // the schema's "warnings": settings you can pick but should hear about first, asked before a seed is made
        class Warning
        {
            public string Heading, Text, Ok;
            public List<string[]> When;  // [setting, value] pairs that all have to hold
            public List<string[]> Any;   // [setting, value, name]: at least one has to hold, if there are any, and
                                         // the names of the ones that do go where the text says {any}

            // the text for these settings, or null when the warning doesn't apply
            public string For(Func<List<string[]>, bool> holds)
            {
                if (!holds(When)) return null;
                if (Any.Count == 0) return Text;
                var hit = Any.Where(c => holds(new List<string[]> { c })).Select(c => c.Length > 2 ? c[2] : c[0]).ToList();
                return hit.Count == 0 ? null : Text.Replace("{any}", JoinAnd(hit));
            }

            public static string JoinAnd(List<string> names)
            {
                return names.Count < 2 ? string.Join("", names)
                    : string.Join(", ", names.Take(names.Count - 1)) + " and " + names[names.Count - 1];
            }
        }
        readonly List<Warning> warnings = new List<Warning>();
        readonly List<Page> pages = new List<Page>();
        readonly Dictionary<string, object> baseValues = new Dictionary<string, object>();
        readonly Dictionary<string, Setting> byName = new Dictionary<string, Setting>();
        readonly HeaderBar header = new HeaderBar();
        readonly LeftPanel left = new LeftPanel();
        readonly TabStrip tabs = new TabStrip();
        readonly TextField search = new TextField { Cue = "Search all settings", FontPt = 9.5f, BackColor = Paper.Bg, OnPaper = true };
        readonly SettingsView view = new SettingsView();
        readonly LogPanel logPanel = new LogPanel();
        string shownTarget;
        string longshotNote;  // the saved Longshot folder was moved to the launcher folder (MigrateSavedLongshot)
        bool testing;
        internal bool TestTakeOutOlder;  // the self-test's answer to "Still playing your older seed?" (testing asks nothing)
        string lastOut;
        Thread worker;
        RunProgress runProgress;   // the seed being made (null between runs), for the Make button's bar and the log's
        double shownProgress;      // what the bars show, eases toward runProgress.Overall() and never goes back
        int progressFrame, doneFrames;
        bool runFinished, runOk;
        readonly System.Windows.Forms.Timer progressTimer = new System.Windows.Forms.Timer { Interval = 33 };

        public MainWindow()
        {
            root = FindRoot();
            pyRoot = root == null ? null : ShortPath(root);
            Text = "Rando of Time";
            Icon = AppIcon();
            header.Logo = Logo("RemakeUi.logo.png");
            SetLogicalSize(1300, 860, 900, 600);
            StartPosition = FormStartPosition.CenterScreen;
            Controls.Add(header); Controls.Add(left); Controls.Add(tabs); Controls.Add(view); Controls.Add(logPanel);
            view.Controls.Add(search);
            Wire();
            if (root == null)
            {
                Log("Can't find the randomizer's tools next to this program (tools\\rando\\generate.py).");
                left.Make.Enabled = false;
                return;
            }
            LoadBase();
            LoadSchema();
            tabs.Pages.AddRange(pages);
            if (File.Exists(LastSettingsPath)) LoadSettingsFile(LastSettingsPath, false);
            else if (cfg.LastSettings != null && File.Exists(cfg.LastSettings)) LoadSettingsFile(cfg.LastSettings, false);
            left.Seed.Text = NewSeed();
            Log("Ready. Randomizer folder: " + root);
            if (longshotNote != null) Log(longshotNote);
            int deepest = PythonTooDeep();
            if (deepest > 0)
                Log("Note: the randomizer's folder is too deep for Python. Its files would sit " + deepest + " characters deep, and Windows can't load "
                    + "them past 250, even through the folder's short name. Move the randomizer's folder somewhere shorter, such as C:\\Games, "
                    + "and start it from there.");
            SetStatus(deepest > 0 ? "Move the randomizer's folder somewhere shorter (see the log)." : "Ready", deepest > 0 ? Pal.Red : Pal.TextDim);
            ShowTab(0);
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            if (ForceDpi > 0 && ForceDpi != Dpi)
            {
                Dpi = ForceDpi;
                Font = Fonts.Get(Dpi, 10f);
                PerformLayout();
                Invalidate(true);
            }
        }

        static string FindRoot()
        {
            string d = AppDomain.CurrentDomain.BaseDirectory;
            for (int i = 0; i < 5 && d != null; i++, d = Path.GetDirectoryName(d.TrimEnd('\\')))
                if (File.Exists(Path.Combine(d, "tools", "rando", "generate.py"))) return d;
            return null;
        }

        // Layout
        // Same arrangement as the old window, with the seed's setup on the left, the settings tabs on top and the log
        // at the bottom
        protected override void OnLayout(LayoutEventArgs e)
        {
            if (header == null)
            {
                base.OnLayout(e);
                return;
            }
            var c = ClientRectangle;
            int hh = Px(56), lw = Px(336), gap = Px(8), lh = Math.Max(Px(110), Math.Min(Px(176), (c.Height - hh) / 4));
            header.SetBounds(0, 0, c.Width, hh);
            left.SetBounds(0, hh, lw, c.Height - hh);
            int x = lw + gap, w = c.Width - x - gap;
            tabs.SetBounds(x, hh + gap, w, tabs.HeightFor(w));  // every tab name whole, in one row or more
            logPanel.SetBounds(x, c.Height - gap - lh, w, lh);
            int sw = Math.Min(Px(240), Math.Max(Px(160), w / 4));
            view.HeaderReserveRight = sw + Px(20);
            view.SetBounds(x, tabs.Bottom, w, logPanel.Top - gap - tabs.Bottom);
            int colW = Math.Min(w - Px(44), Px(1040)), colX = Math.Max(Px(20), (w - colW) / 2);
            search.SetBounds(colX + colW - sw, Px(14), sw, Px(32));
            base.OnLayout(e);
        }

        void Wire()
        {
            view.IsChanged = st => !st.Off && !Same(Value(st), st.Default);
            view.Shown = ShownValue;
            view.Changed += st => { if (st.Quick) ApplyQuick(st); ApplyDisables(); tabs.Invalidate(); PerformLayout(); };
            view.ResetOne += st => { SetValue(st, st.Default); if (st.Quick) ApplyQuick(st); ApplyDisables(); view.Invalidate(); tabs.Invalidate(); };
            tabs.Changed = p => p.All.Count(st => !st.Off && !Same(Value(st), st.Default));
            tabs.Picked += i => { if (search.Text != "") search.Text = ""; ShowTab(i); };
            search.Box.TextChanged += (s, e) =>
            {
                string q = search.Text.Trim();
                if (q.Length >= 2)
                {
                    view.ShowSearch(q, pages);
                    tabs.Selected = -1;
                    tabs.Invalidate();
                }
                else if (q.Length == 0 && view.Searching) ShowTab(0);
            };
            search.Box.KeyDown += (s, e) => { if (e.KeyCode == Keys.Escape) { search.Text = ""; e.SuppressKeyPress = true; } };
            left.Targets.Changed += TargetChanged;
            left.Browse.Click += (s, e) => PickFolder(left.PathBox);
            left.Browse2.Click += (s, e) => PickFolder(left.RomfsBox);
            left.Dice.Click += (s, e) => left.Seed.Text = NewSeed();
            left.Load.Click += (s, e) => { using (var d = new OpenFileDialog { Filter = "Settings|*.json" }) if (d.ShowDialog(this) == DialogResult.OK) LoadSettingsFile(d.FileName, true); };
            left.Save.Click += (s, e) =>
            {
                using (var d = new SaveFileDialog { Filter = "Settings|*.json", FileName = "my_settings.json" })
                    if (d.ShowDialog(this) == DialogResult.OK)
                    {
                        File.WriteAllText(d.FileName, SettingsJson());
                        cfg.LastSettings = d.FileName;
                        Log("Saved " + d.FileName);
                        SetStatus("Settings saved to " + d.FileName, Pal.TextDim);
                    }
            };
            left.Preset.Click += (s, e) => ShowPresets();
            left.Make.Click += (s, e) => Run();
            progressTimer.Tick += (s, e) => ProgressTick();
            left.Tracker.Click += (s, e) => OpenTracker();
            left.Restore.Click += (s, e) => Restore();
            left.RomfsBox.Text = cfg.Romfs;
            left.PathBox.Box.TextChanged += (s, e) => ShowLongshotGame();
            longshotNote = MigrateSavedLongshot();
            left.Targets.Value = cfg.Target == "rekarina" ? "rekarina" : cfg.Target == "sdcard" || cfg.Target == "layeredfs" ? "sdcard"
                               : cfg.Target == "emulator" ? "emulator" : "longshot";
            TargetChanged();
            FormClosing += (s, e) =>
            {
                StopStep();  // a step still running stops with the window
                if (testing) return;
                SaveTarget(); cfg.Save(); SaveLastSettings();
            };
        }

        void PickFolder(TextField box)
        {
            using (var d = new FolderBrowserDialog { SelectedPath = box.Text }) if (d.ShowDialog(this) == DialogResult.OK) box.Text = d.SelectedPath;
        }

        void ShowTab(int i)
        {
            if (i < 0 || i >= pages.Count) return;
            tabs.Selected = i;
            tabs.Invalidate();
            view.ShowPage(pages[i]);
        }

        void FocusSetup() { left.PathBox.Box.Focus(); }

        void SetStatus(string text, Color c)
        {
            logPanel.Status = text; logPanel.StatusColour = c; logPanel.Invalidate();
        }

        // Target
        string CurrentTarget() { return left.Targets.Value; }


        void TargetChanged()
        {
            SaveTarget();
            string t = CurrentTarget();
            shownTarget = t;
            cfg.Target = t;
            if (t == "longshot")
            {
                left.PathTitle = "Longshot's launcher folder or a game folder";
                left.PathBox.Text = cfg.LongshotDir != "" ? cfg.LongshotDir : LongshotGame.Hint();
                left.RomfsBox.Enabled = false;
                left.RomfsBox.Text = cfg.Romfs;
                ShowLongshotGame();
            }
            else if (t == "rekarina")
            {
                left.PathTitle = "Rekarina's game folder (with Rekarina.exe)";
                left.RomfsTitle = "Game files: a dumped romfs folder (empty = Longshot's copy)";
                left.PathBox.Text = cfg.RekarinaDir != "" ? cfg.RekarinaDir : AppConfig.RekarinaHint();
                left.RomfsBox.Enabled = true;
                left.RomfsBox.Text = cfg.Romfs;
            }
            else if (t == "sdcard")
            {
                left.PathTitle = "The SD card's root (the mod goes to atmosphere\\contents\\0400486024DEC000)";
                left.RomfsTitle = "Game files: a dumped romfs folder (empty = Longshot's copy)";
                left.PathBox.Text = cfg.SdOut != "" ? cfg.SdOut : cfg.ModOut;
                left.RomfsBox.Enabled = true;
                left.RomfsBox.Text = cfg.Romfs;
            }
            else
            {
                left.PathTitle = "The emulator's mod folder for this game (Ryujinx: mods\\contents\\0400486024DEC000)";
                left.RomfsTitle = "Game files: a dumped romfs folder (empty = Longshot's copy)";
                left.PathBox.Text = cfg.EmuOut;
                left.RomfsBox.Enabled = true;
                left.RomfsBox.Text = cfg.Romfs;
            }
            left.Browse2.Enabled = left.RomfsBox.Enabled;
            left.ShowRomfs = left.RomfsBox.Enabled;
            left.PerformLayout();
            left.Invalidate();
        }

        // "A", "A and B", "A, B and C"
        static string And(List<string> names)
        {
            return names.Count <= 1 ? string.Join("", names) : string.Join(", ", names.Take(names.Count - 1)) + " and " + names[names.Count - 1];
        }

        // Longshot 4.0: what the player's other profiles play, for the notes: the game as it is, but for any still
        // holding an older seed that's switched on there (LongshotGame.OlderSeeds)
        static string OthersPlay(List<LongshotGame.OlderSeed> older)
        {
            var on = older.Where(s => s.On).Select(s => s.ProfileName).Distinct().ToList();
            return "your other profiles play the game as it is"
                 + (on.Count == 0 ? "" : ", except " + And(on) + (on.Count == 1 ? ", which still has" : ", which still have") + " an older seed switched on");
        }

        // The question when making a seed finds older seeds: keep them (finish them there) or take them out
        static string OlderQuestion(List<LongshotGame.OlderSeed> older)
        {
            bool one = older.Count == 1;
            var sb = new StringBuilder();
            foreach (var s in older)
                sb.Append((sb.Length > 0 ? "\n\n" : "") + "Your " + s.ProfileName + " profile still has " + (s.Seed != null ? "seed " + s.Seed : "a seed")
                          + " from before the randomizer had a profile of its own. "
                          + (s.On ? "It's switched on there, so " + s.ProfileName + " plays that seed and not the game as it is."
                                  : "It's switched off there, so " + s.ProfileName + " plays the game as it is."));
            sb.Append("\n\nKeep " + (one ? "it" : "them") + " if you're still playing, and finish " + (one ? "it" : "them") + " there. Take " + (one ? "it" : "them")
                      + " out and " + (one ? "it's" : "they're") + " gone from " + (one ? "that profile" : "those profiles") + ": your saves stay, but a run on "
                      + (one ? "that seed" : "those seeds") + " can't go on once " + (one ? "it's" : "they're") + " out.");
            sb.Append("\n\nThe new seed goes in the " + LongshotGame.OurProfileName + " profile either way.");
            return sb.ToString();
        }

        AskDialog OlderDialog(List<LongshotGame.OlderSeed> older)
        {
            bool one = older.Count == 1;
            return new AskDialog(one ? "Still playing your older seed?" : "Still playing your older seeds?", OlderQuestion(older),
                                 one ? "Take it out" : "Take them out", one ? "Keep it" : "Keep them", ButtonKind.Primary) { ForceDpi = ForceDpi };
        }

        // Under the Longshot box we show the game the seed goes to (the launcher's default build, or the folder
        // picked), so a launcher folder never hides which build that is.
        void ShowLongshotGame()
        {
            if (CurrentTarget() != "longshot") return;
            string p = Clean(left.PathBox.Text);
            var g = LongshotGame.Find(p);
            string text;
            if (g.Folder == "")
                text = p == "" ? "Pick Longshot's launcher folder: the seed goes in its game as a mod."
                     : g.Why != null ? g.Why + "."
                     : "No Longshot game there: pick the launcher's folder (the one with library.json, or builds.json before Longshot 4.0) or a game folder (with romfs and bin).";
            else if (g.Four && g.OurProfile)
            {
                var older = g.OlderSeeds();
                text = "Game: " + g.Short() + " (" + (g.Default ? "the launcher's default version" : "the profile's version") + "), profile " + g.ProfileName
                     + ". The seed goes in its Mods list, as a mod. Y" + OthersPlay(older).Substring(1) + (older.Any(s => s.On) ? ": the next seed you make asks whether to keep it." : ".");
            }
            else if (g.Four)
            {
                var on = g.OlderSeeds().Where(s => s.On).Select(s => s.ProfileName).Distinct().ToList();
                text = "Game: " + g.Short() + " (" + (g.Default ? "the launcher's default version" : "the profile's version") + "). The seed goes in a profile of its own, "
                     + LongshotGame.OurProfileName + ", made beside your " + g.ProfileName + " profile at the first install, "
                     + (on.Count == 0 ? "so " + g.ProfileName + " keeps playing the game as it is."
                                      : "and " + And(on) + (on.Count == 1 ? " still has" : " still have") + " an older seed switched on: making the seed asks whether to keep it.");
            }
            else if (g.Picked)
                text = "The seed goes in this game's mods folder, as a mod. Longshot's own game files aren't changed.";
            else
                text = "Game: " + g.Short() + (g.Version != null ? " (" + g.Version + ", " : " (") + (g.Default ? "the launcher's default build" : "the launcher's newest build")
                     + "). The seed goes in its mods folder, as a mod.";
            if (text == left.RomfsTitle) return;
            left.RomfsTitle = text;
            left.PerformLayout();
            left.Invalidate();
        }

        // Longshot Launcher 1.2.0 moved the game out of the folder we saved before (builds\rc). So we save the
        // launcher folder above it instead and use its default build. The note goes in the log once the window is
        // ready.
        string MigrateSavedLongshot()
        {
            string saved = Clean(cfg.LongshotDir), home = LongshotGame.Migrated(saved);
            if (home == null) return null;
            cfg.LongshotDir = home;
            return LongshotMovedNote(saved, home);
        }

        static string LongshotMovedNote(string saved, string home)
        {
            var g = LongshotGame.Find(home);
            return "Longshot's game is no longer in " + saved + ": Longshot Launcher 1.2.0 keeps each version in a folder of its own. "
                 + "The randomizer now uses the launcher's folder, " + home + ", and its " + (g.Default ? "default" : "newest") + " build, "
                 + g.Short() + (g.Version != null ? " (" + g.Version + ")" : "") + ".";
        }

        void SaveTarget()
        {
            string p = left.PathBox.Text.Trim();
            if (shownTarget == "longshot") cfg.LongshotDir = p;
            else if (shownTarget == "rekarina") cfg.RekarinaDir = p;
            else if (shownTarget == "sdcard") cfg.SdOut = p;
            else if (shownTarget == "emulator") cfg.EmuOut = p;
            if (left.RomfsBox.Enabled) cfg.Romfs = left.RomfsBox.Text.Trim();
        }

        // Settings
        void LoadBase()
        {
            var js = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
            var d = js.Deserialize<Dictionary<string, object>>(File.ReadAllText(Path.Combine(root, "config", "rando_settings.json")));
            object s;
            if (d.TryGetValue("settings", out s) && s is Dictionary<string, object>)
                foreach (var kv in (Dictionary<string, object>)s) baseValues[kv.Key] = kv.Value;
        }

        void LoadSchema()
        {
            string p = Path.Combine(root, "release", "data", "settings_schema.json");
            if (!File.Exists(p)) p = Path.Combine(root, "data", "settings_schema.json");
            var js = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
            var d = js.Deserialize<Dictionary<string, object>>(File.ReadAllText(p));
            object names;
            if (d.TryGetValue("presets", out names) && names is ArrayList)
                foreach (object n in (ArrayList)names) if (n is string) ootrPresets.Add((string)n);
            object ours;
            if (d.TryGetValue("app_presets", out ours) && ours is ArrayList)
                foreach (Dictionary<string, object> pr in (ArrayList)ours)
                    presets.Add(new Preset { Name = Convert.ToString(pr["name"]), About = Convert.ToString(pr["about"]),
                                             Values = (Dictionary<string, object>)pr["values"] });
            object qs;
            if (d.TryGetValue("quick_setup", out qs) && qs is ArrayList)
            {
                var page = new Page { Title = "Quick Setup", Blurb = QuickBlurb };
                foreach (Dictionary<string, object> sec in (ArrayList)qs)
                {
                    var list = new List<Setting>();
                    foreach (Dictionary<string, object> r in (ArrayList)sec["rows"])
                    {
                        var row = new QuickRow { Name = Convert.ToString(r["name"]), Owns = ((ArrayList)r["owns"]).Cast<object>().Select(Convert.ToString).ToList() };
                        foreach (Dictionary<string, object> c in (ArrayList)r["choices"])
                            row.Choices.Add(new QuickChoice { Id = Convert.ToString(c["id"]), Name = Convert.ToString(c["name"]), About = Convert.ToString(c["about"]),
                                                              Values = (Dictionary<string, object>)c["values"] });
                        var st = new Setting
                        {
                            Name = "quick_" + Convert.ToString(r["id"]), Label = row.Name, Type = "choice", Quick = true,
                            Tooltip = Convert.ToString(r["about"]) + "\n\n" + string.Join("\n", row.Choices.Select(c => c.Name + ": " + c.About)),
                            Summary = row.Choices[0].About, Default = row.Choices[0].Id, C = 0, Tab = page.Title, Section = Convert.ToString(sec["name"])
                        };
                        foreach (var c in row.Choices) st.Choices.Add(new[] { c.Id, c.Name });
                        st.Choices.Add(new[] { "custom", "Custom" });
                        st.OffChoices = new HashSet<string> { "custom" };  // shown when nothing matches, never picked
                        row.St = st;
                        quickRows.Add(row);
                        list.Add(st);
                    }
                    page.Sections.Add(new KeyValuePair<string, List<Setting>>(Convert.ToString(sec["name"]), list));
                }
                pages.Add(page);
            }
            object warns;
            if (d.TryGetValue("warnings", out warns) && warns is ArrayList)
                foreach (Dictionary<string, object> w in (ArrayList)warns)
                {
                    Func<string, List<string[]>> pairs = key =>
                    {
                        object v;
                        return w.TryGetValue(key, out v) && v is ArrayList
                            ? ((ArrayList)v).Cast<ArrayList>().Select(c => c.Cast<object>().Select(Convert.ToString).ToArray()).ToList()
                            : new List<string[]>();
                    };
                    warnings.Add(new Warning { Heading = Convert.ToString(w["heading"]), Text = Convert.ToString(w["text"]),
                                               Ok = Convert.ToString(w["ok"]), When = pairs("when"), Any = pairs("any") });
                }
            foreach (Dictionary<string, object> t in (ArrayList)d["tabs"])
            {
                object bl, lk;
                var page = new Page { Title = (string)t["text"], Blurb = t.TryGetValue("blurb", out bl) ? Convert.ToString(bl) : "" };
                bool looks = t.TryGetValue("looks", out lk) && lk is bool && (bool)lk;
                foreach (Dictionary<string, object> sec in (ArrayList)t["sections"])
                {
                    var list = new List<Setting>();
                    foreach (Dictionary<string, object> e in (ArrayList)sec["settings"])
                    {
                        var st = MakeSetting(e);
                        if (st == null) continue;
                        st.Tab = page.Title; st.Section = (string)sec["text"]; st.Looks = looks;
                        list.Add(st);
                        settings.Add(st);
                        byName[st.Name] = st;
                    }
                    page.Sections.Add(new KeyValuePair<string, List<Setting>>((string)sec["text"], list));
                }
                pages.Add(page);
            }
            ApplyDisables();
        }

        // a setting's one-line summary: the first sentence of its explanation
        static readonly string[] Abbrev = { "e.g", "i.e", "etc", "vs", "approx", "incl", "no", "St", "Mr", "Dr" };

        // A tooltip's first sentence, shown under the setting's name (the whole tooltip shows on hover). It ends at a
        // ". " that isn't part of an abbreviation ("e.g. ", "i.e. "). A long first sentence is shown whole, never cut.
        static string Summary(string tip)
        {
            if (string.IsNullOrEmpty(tip)) return "";
            string t = System.Text.RegularExpressions.Regex.Replace(tip.Replace("\r", " ").Replace("\n", " "), @"\s+", " ").Trim();
            int from = 0;
            while (true)
            {
                int i = t.IndexOf(". ", from, StringComparison.Ordinal);
                if (i <= 0) return t;
                int w = i;
                while (w > 0 && (char.IsLetter(t[w - 1]) || t[w - 1] == '.')) w--;
                string word = t.Substring(w, i - w);
                if (Abbrev.Any(a => string.Equals(a, word, StringComparison.OrdinalIgnoreCase)))
                {
                    from = i + 2;
                    continue;
                }
                return t.Substring(0, i + 1);
            }
        }

        // a free-form value as the player types it: words as they are, tables and lists as JSON
        static string AsText(object v)
        {
            if (v == null) return "";
            if (v is string) return (string)v;
            return new JavaScriptSerializer().Serialize(v);
        }

        string ShownValue(Setting st)
        {
            switch (st.Type)
            {
                case "choice": return st.C >= 0 && st.C < st.Choices.Count ? st.Choices[st.C][1] : "";
                case "list":
                    if (st.On.Count == 0) return "";
                    var names = st.Choices.Where(c => st.On.Contains(c[0])).Select(c => c[1]).ToList();
                    if (names.Count > 2 && names.Count == st.Choices.Count) return "All " + names.Count;
                    return names.Count <= 2 ? string.Join(", ", names) : names.Count + " chosen: " + string.Join(", ", names.Take(2)) + ", ...";
                default: return st.T;
            }
        }

        static string Key(object v)
        {
            if (v is bool) return (bool)v ? "True" : "False";
            return Convert.ToString(v);
        }

        // OoTR's rules for greying a setting out while another one has some value ("!v" means any value but v).
        // Greyed-out settings aren't written, and the generator gives them their "disabled" value like OoTR's GUI
        // does.
        void ApplyDisables()
        {
            var byName = new Dictionary<string, Setting>();
            foreach (var st in settings) byName[st.Name] = st;
            bool changed = false;
            // A choice that goes back to its default can grey out or free other rows, so then it all runs again.
            for (int pass = 0; pass < 3; pass++)
            {
                var off = new HashSet<string>();
                for (int round = 0; round < 3; round++)
                {
                    var now = new HashSet<string>();
                    foreach (var st in settings)
                    {
                        if (off.Contains(st.Name) || st.Disable.Count == 0) continue;
                        object v = Value(st);
                        foreach (var rule in st.Disable)
                            if (Holds(v, rule.When) && AllHold(rule.And, byName, o => off.Contains(o.Name)))
                                foreach (var n in rule.Settings) now.Add(n);
                    }
                    if (now.SetEquals(off)) break;
                    off = now;
                }
                foreach (var st in settings)
                {
                    bool o = off.Contains(st.Name);
                    if (st.Off != o)
                    {
                        st.Off = o;
                        changed = true;
                    }
                }
                // Single choices another setting rules out (With the Bombchu Bag needs Add Bombchu Bag and Drops).
                // They're greyed out in the list, and a setting left on one goes back to its default, like a greyed-out
                // row.
                var offChoices = new Dictionary<string, HashSet<string>>();
                foreach (var st in settings)
                {
                    if (st.Off || st.DisableChoices.Count == 0) continue;
                    object v = Value(st);
                    foreach (var rule in st.DisableChoices)
                    {
                        if (!Holds(v, rule.When) || !AllHold(rule.And, byName, o => o.Off)) continue;
                        HashSet<string> set;
                        if (!offChoices.TryGetValue(rule.Target, out set)) offChoices[rule.Target] = set = new HashSet<string>();
                        set.UnionWith(rule.Choices);
                    }
                }
                bool reset = false;
                foreach (var st in settings)
                {
                    HashSet<string> set;
                    st.OffChoices = offChoices.TryGetValue(st.Name, out set) ? set : new HashSet<string>();
                    if (st.Type != "choice" || st.C < 0 || st.C >= st.Choices.Count || !st.OffChoices.Contains(st.Choices[st.C][0])) continue;
                    int d = st.Choices.FindIndex(c => c[0] == Key(st.Default));
                    if (d < 0 || st.OffChoices.Contains(st.Choices[d][0])) d = st.Choices.FindIndex(c => !st.OffChoices.Contains(c[0]));
                    if (d >= 0 && d != st.C)
                    {
                        st.C = d;
                        reset = true;
                    }
                }
                if (!reset) break;
            }
            if (changed) view.Rebuild(); else view.Invalidate();
            tabs.Invalidate();
            ShowCurrentPreset();
        }

        // a rule's value: v is when, or with "!when" anything but it. On a list, when is one of its choices ticked.
        static bool Holds(object v, string when)
        {
            bool neg = when.StartsWith("!");
            string want = neg ? when.Substring(1) : when;
            bool hit = v is System.Collections.IEnumerable && !(v is string)
                ? ((System.Collections.IEnumerable)v).Cast<object>().Any(x => Convert.ToString(x) == want)
                : Key(v) == want;
            return hit != neg;
        }

        // a rule's other conditions, each [setting, when]. A greyed-out setting counts as its default, since that's
        // what the seed gets.
        bool AllHold(List<string[]> and, Dictionary<string, Setting> byName, Func<Setting, bool> isOff)
        {
            foreach (var c in and)
            {
                Setting o;
                if (!byName.TryGetValue(c[0], out o) || !Holds(isOff(o) ? o.Default : Value(o), c[1])) return false;
            }
            return true;
        }

        static List<string[]> AndConditions(Dictionary<string, object> rule)
        {
            var out_ = new List<string[]>();
            object v;
            if (rule.TryGetValue("and", out v) && v is ArrayList)
                foreach (ArrayList c in (ArrayList)v) out_.Add(new[] { Convert.ToString(c[0]), Convert.ToString(c[1]) });
            return out_;
        }

        Setting MakeSetting(Dictionary<string, object> e)
        {
            var st = new Setting { Name = (string)e["name"], Label = (string)e["label"], Type = (string)e["type"] };
            object v;
            st.Tooltip = e.TryGetValue("tooltip", out v) ? Convert.ToString(v) : "";
            // the line under its name: the schema's own summary, else the explanation's first sentence
            st.Summary = e.TryGetValue("summary", out v) ? Convert.ToString(v) : Summary(st.Tooltip);
            st.Default = baseValues.TryGetValue(st.Name, out v) ? v : (e.TryGetValue("default", out v) ? v : null);
            if (e.TryGetValue("choices", out v) && v is ArrayList)
                foreach (ArrayList c in (ArrayList)v) st.Choices.Add(new[] { Convert.ToString(c[0]), Convert.ToString(c[1]) });
            if (e.TryGetValue("disable", out v) && v is ArrayList)
                foreach (Dictionary<string, object> r in (ArrayList)v)
                    st.Disable.Add(new DisableRule { When = Convert.ToString(r["when"]), Settings = ((ArrayList)r["settings"]).Cast<object>().Select(Convert.ToString).ToList(), And = AndConditions(r) });
            if (e.TryGetValue("disable_choices", out v) && v is ArrayList)
                foreach (Dictionary<string, object> r in (ArrayList)v)
                    st.DisableChoices.Add(new ChoiceRule { When = Convert.ToString(r["when"]), Target = Convert.ToString(r["setting"]), Choices = ((ArrayList)r["choices"]).Cast<object>().Select(Convert.ToString).ToList(), And = AndConditions(r) });
            if (st.Type == "text") st.Max = e.TryGetValue("max", out v) ? Convert.ToInt32(v) : 1000;  // its length
            if (st.Type == "int")
            {
                st.Min = e.TryGetValue("min", out v) ? Convert.ToInt32(v) : 0;
                st.Max = e.TryGetValue("max", out v) ? Convert.ToInt32(v) : 1000;
                st.Step = e.TryGetValue("step", out v) ? Math.Max(1, Convert.ToInt32(v)) : 1;
                st.MinLabel = e.TryGetValue("min_label", out v) ? Convert.ToString(v) : null;
            }
            if (!SetValue(st, st.Default))
            {
                if (st.Type == "choice" && st.Choices.Count > 0) st.C = 0;
                if (st.Type == "int") st.I = st.Min;
            }
            return st;
        }

        object Value(Setting s)
        {
            switch (s.Type)
            {
                case "bool": return s.B;
                case "int": return s.Min + (s.I - s.Min) / s.Step * s.Step;  // on its step
                case "choice": return s.C >= 0 && s.C < s.Choices.Count ? s.Choices[s.C][0] : s.Default;
                case "list":
                    var on = s.Choices.Where(c => s.On.Contains(c[0])).Select(c => c[0]).ToList();
                    // the loaded order first (the same file makes the same seed), then new ones in the list's order
                    return s.ListOrder.Where(on.Contains).Concat(on.Where(k => !s.ListOrder.Contains(k))).ToList();
                case "text": return (s.T ?? "").Trim();  // words as typed, never read as JSON
                default:
                    string t = (s.T ?? "").Trim();
                    if (t == "") return null;
                    // a table or list as JSON, a plain word or number as itself ("vanilla", 12)
                    try { return new JavaScriptSerializer().DeserializeObject(t); } catch (Exception) { return t; }
            }
        }

        static bool Same(object a, object b)
        {
            var js = new JavaScriptSerializer();
            return js.Serialize(a) == js.Serialize(b);
        }

        string SettingsJson()
        {
            view.Commit();
            var changed = new Dictionary<string, object>();
            foreach (var s in settings)
            {
                if (s.Off) continue;
                var v = Value(s);
                if (v == null) continue;
                // Only what differs from its default (the base file's value, else the generator's default). That way a
                // setting left alone behaves exactly like it would without the app (some follow another one's value).
                if (!Same(v, s.Default)) changed[s.Name] = v;
            }
            var d = new Dictionary<string, object> { { "_about", "Made by the randomizer app" }, { "base", "config/rando_settings.json" }, { "settings", changed } };
            return new JavaScriptSerializer().Serialize(d);
        }

        // Shows v, or returns false when it isn't a value the app offers (a choice it doesn't have, a number out of
        // its range).
        bool SetValue(Setting st, object v)
        {
            switch (st.Type)
            {
                case "bool": st.B = v is bool && (bool)v; return v is bool;
                case "int":
                    decimal x;
                    try { x = Convert.ToDecimal(v); } catch (Exception) { return false; }
                    if (x < st.Min || x > st.Max || (x - st.Min) % st.Step != 0) return false;
                    st.I = (int)x;
                    return true;
                case "choice":
                    int i = st.Choices.FindIndex(c => c[0] == Key(v));
                    if (i < 0) return false;
                    st.C = i;
                    return true;
                case "list":
                    st.ListOrder = (v as ArrayList ?? new ArrayList()).Cast<object>().Select(Convert.ToString).ToList();
                    st.On = new HashSet<string>(st.ListOrder.Where(k => st.Choices.Any(c => c[0] == k)));
                    return st.ListOrder.All(k => st.Choices.Any(c => c[0] == k));
                default: st.T = AsText(v); return true;
            }
        }

        // Loads a settings file the way the generator reads it, with its "base" chain and familiar names such as
        // shuffle_trees (tools/release/resolve_settings.py). Settings it doesn't name keep their default.
        void LoadSettingsFile(string path, bool tell)
        {
            path = Path.GetFullPath(path);  // Python runs in the randomizer's folder
            if (LoadResolved(Q(PyPath(path)), path, tell, false))
            {
                cfg.LastSettings = path;
                presetFrom = tell ? Path.GetFileName(path) : null;
                ShowCurrentPreset();
            }
        }

        // A tournament or community preset by name, over our defaults.
        void LoadOotrPreset(string name)
        {
            presetFrom = name;
            if (LoadResolved("--preset " + Q(name), "the " + name + " preset", true, true)) cfg.LastSettings = null;
        }

        // Sets every setting from what tools/release/resolve_settings.py prints for `args` (a settings file or
        // --preset NAME). `path` names it in the log. False when nothing was loaded.
        bool LoadResolved(string args, string path, bool tell, bool keepLooks)
        {
            try
            {
                var psi = new ProcessStartInfo(Python(), "-s tools/release/resolve_settings.py " + args)
                {
                    WorkingDirectory = pyRoot, UseShellExecute = false, RedirectStandardOutput = true, CreateNoWindow = true,
                    StandardOutputEncoding = Encoding.UTF8
                };
                Isolate(psi);
                string text;
                using (var p = Process.Start(psi))
                {
                    text = p.StandardOutput.ReadToEnd();
                    p.WaitForExit();
                }
                var js = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
                var d = js.Deserialize<Dictionary<string, object>>(text);
                if (d == null)
                {
                    Log("Couldn't load " + path + ": the randomizer's Python gave no answer.");
                    return false;
                }
                if (d.ContainsKey("error"))
                {
                    Log("Couldn't load " + path + ": " + d["error"]);
                    return false;
                }
                var s = (Dictionary<string, object>)d["settings"];
                var notOffered = new List<string>();
                foreach (var st in settings)
                {
                    if (keepLooks && st.Looks) continue;  // a preset leaves your colours and sounds alone
                    object v = s.ContainsKey(st.Name) ? s[st.Name] : st.Default;
                    if (!SetValue(st, v))
                    {
                        SetValue(st, st.Default);
                        if (s.ContainsKey(st.Name)) notOffered.Add(st.Label + " = " + AsText(v));
                    }
                }
                // settings the app doesn't show: only those that would change something are worth a word
                var dropped = s.Keys.Where(k => !byName.ContainsKey(k) && !(baseValues.ContainsKey(k) && Same(baseValues[k], s[k])))
                                    .ToList();
                ApplyDisables();
                object fileSeed;
                if (tell && d.TryGetValue("seed", out fileSeed) && fileSeed is string && ((string)fileSeed).Trim() != "")
                {
                    left.Seed.Text = ((string)fileSeed).Trim();  // a seed folder's settings_used.json: the same seed again
                    Log("Seed " + left.Seed.Text + " from the file too, so Make the seed makes that same seed (with this version of Rando of Time).");
                }
                if (notOffered.Count > 0)
                    Log("Not something the remake can make, so left at the default: " + string.Join("; ", notOffered));
                if (dropped.Count > 0)
                    Log("Settings this app doesn't have, so left out: " + string.Join(", ", dropped));
                if (tell)
                {
                    Log("Loaded " + path);
                    SetStatus("Loaded " + (File.Exists(path) ? Path.GetFileName(path) : path), Pal.TextDim);
                }
                return true;
            }
            catch (Exception e) { Log("Couldn't load " + path + ": " + e.Message); return false; }
        }

        // The preset picker: our presets, each with what it does, then the tournament and community presets
        // (resolve_settings.py --preset NAME, over our defaults).
        class PresetRow
        {
            public Preset P;       // one of ours
            public string More;    // a tournament or community preset, by name
            public bool Header;    // the line above those
        }

        // It opens beside the left panel, level with the picker, and as tall as the window lets it (the rest scrolls).
        public Popup ShowPresets()  // the screenshot runs open it too (--presets-menu)
        {
            var p = PresetsPopup();
            var client = RectangleToScreen(ClientRectangle);
            int room = client.Height - Px(24), h = 0, rows = 0;
            for (; rows < p.List.Items.Count; rows++)
            {
                int next = p.List.RowHeightOf(rows) * Dpi / 96;
                if (rows > 0 && h + next > room) break;
                h += next;
            }
            h += Px(10);  // the popup's own edge and padding
            var at = left.PointToScreen(new Point(left.Width + Px(6), left.Preset.Top));
            at.Y = Math.Max(client.Top + Px(12), Math.Min(at.Y, client.Bottom - Px(12) - h));
            p.ShowAt(at, Dpi, PresetsWidth(), rows);
            return p;
        }

        int PresetsWidth() { return Px(500); }

        public void TestPreset(string name)  // --preset NAME for the screenshot runs
        {
            var p = presets.FirstOrDefault(x => string.Equals(x.Name, name, StringComparison.OrdinalIgnoreCase));
            if (p != null) ApplyPreset(p);
        }

        const string MoreNote = "Tournament and community settings. Anything the remake can't make stays at its default, and "
                                + "the log says which.";

        Popup PresetsPopup()
        {
            var p = new Popup();
            var current = CurrentPreset();
            foreach (var pr in presets) p.List.Items.Add(new PresetRow { P = pr });
            if (ootrPresets.Count > 0)
            {
                p.List.Items.Add(new PresetRow { Header = true });
                foreach (string n in ootrPresets) p.List.Items.Add(new PresetRow { More = n });
            }
            Func<float, FontStyle, Font> font = (pt, style) => Fonts.Get(Dpi, pt, style, Fonts.Ui);
            int textW = PresetsWidth() - 2 - Px(36);
            Func<string, float, int> textH = (t, pt) => TextRenderer.MeasureText(t, font(pt, FontStyle.Regular), new Size(textW, 2000), Gfx.Wrap).Height;
            p.List.RowHeightOf = i =>
            {
                var r = (PresetRow)p.List.Items[i];
                if (r.P != null) return (Px(12) + Px(22) + textH(r.P.About, 9f) + Px(12)) * 96 / Dpi;
                return r.Header ? (Px(32) + textH(MoreNote, 8.5f) + Px(8)) * 96 / Dpi : 30;
            };
            p.List.Selectable = i => !((PresetRow)p.List.Items[i]).Header;
            p.List.Selected = current == null ? -1 : presets.IndexOf(current);
            p.List.DrawRow = (g, rect, i, s) =>
            {
                var r = (PresetRow)p.List.Items[i];
                int x = rect.X + Px(18), w = rect.Width - Px(36);
                if (r.Header)
                {
                    using (var pen = new Pen(Paper.Border)) g.DrawLine(pen, rect.X + Px(12), rect.Y + Px(8), rect.Right - Px(12), rect.Y + Px(8));
                    Gfx.Text(g, "More presets", font(10f, FontStyle.Bold), new Rectangle(x, rect.Y + Px(12), w, Px(22)), Paper.Ink, Gfx.Left);
                    Gfx.Text(g, MoreNote, font(8.5f, FontStyle.Regular), new Rectangle(x, rect.Y + Px(32), w, rect.Height - Px(32)),
                             Paper.InkDim, Gfx.Wrap);
                    return;
                }
                if (s.Hover || s.Selected) Gfx.Fill(g, new Rectangle(rect.X + Px(4), rect.Y + 1, rect.Width - Px(8), rect.Height - 2), Px(4), s.Hover ? Paper.Hover : Paper.Bg);
                if (r.P != null)
                {
                    bool now = r.P == current;
                    if (now) Gfx.Fill(g, new RectangleF(rect.X + Px(8), rect.Y + Px(14), Px(3), Px(18)), Px(1.5f), Paper.Gold);
                    Gfx.Text(g, r.P.Name, font(10.5f, FontStyle.Bold), new Rectangle(x, rect.Y + Px(12), w, Px(22)), Paper.Ink, Gfx.Left);
                    Gfx.Text(g, r.P.About, font(9f, FontStyle.Regular), new Rectangle(x, rect.Y + Px(12) + Px(22), w, rect.Height - Px(34)), Paper.InkDim, Gfx.Wrap);
                }
                else Gfx.Text(g, r.More, font(10f, FontStyle.Regular), new Rectangle(x, rect.Y, w, rect.Height), Paper.Ink, Gfx.Left);
            };
            Action<int> pick = i =>
            {
                var r = (PresetRow)p.List.Items[i];
                if (r.Header) return;
                p.Close();
                if (r.P != null) ApplyPreset(r.P); else LoadOotrPreset(r.More);
            };
            p.List.RowClick += (i, e) => { if (e.Button == MouseButtons.Left) pick(i); };
            p.List.KeyDown += (s, e) =>
            {
                if (e.KeyCode == Keys.Enter && p.List.Selected >= 0) pick(p.List.Selected);
                if (e.KeyCode == Keys.Escape) p.Close();
            };
            return p;
        }

        // Every setting but the looks (Cosmetics and SFX) to the preset's value, or its default where the preset has
        // none. Instant: the export already resolved and checked each preset.
        void ApplyPreset(Preset p)
        {
            foreach (var st in settings)
            {
                if (st.Looks) continue;
                object v;
                if (!p.Values.TryGetValue(st.Name, out v) || !SetValue(st, v)) SetValue(st, st.Default);
            }
            presetFrom = p.Name;
            cfg.LastSettings = null;
            ApplyDisables();
            Log("Preset: " + p.Name + ". Your colours and sounds stay as they were.");
            SetStatus("Preset: " + p.Name, Pal.TextDim);
        }

        // A value the way the preset check compares it: as JSON, a list's choices in one order.
        static string CompareKey(object v)
        {
            if (v is System.Collections.IEnumerable && !(v is string) && !(v is IDictionary))
                v = ((System.Collections.IEnumerable)v).Cast<object>().Select(Convert.ToString).OrderBy(x => x, StringComparer.Ordinal).ToList();
            return new JavaScriptSerializer().Serialize(v);
        }

        // The preset every setting (but the looks) matches, or null when it's a mix of your own.
        Preset CurrentPreset()
        {
            var have = new Dictionary<string, string>();
            foreach (var st in settings)
            {
                if (st.Looks) continue;
                object v = st.Off ? null : Value(st);
                have[st.Name] = CompareKey(v ?? st.Default);  // greyed out or empty: what the seed gets is the default
            }
            foreach (var p in presets)
            {
                if (p.Keys == null)
                {
                    p.Keys = new Dictionary<string, string>();
                    foreach (var st in settings)
                    {
                        if (st.Looks) continue;
                        object v;
                        p.Keys[st.Name] = CompareKey(p.Values.TryGetValue(st.Name, out v) ? v : st.Default);
                    }
                }
                if (have.All(kv => p.Keys[kv.Key] == kv.Value)) return p;
            }
            return null;
        }

        // A Quick Setup row's pick: its own settings to the choice's values, or their defaults where it has none.
        void ApplyQuick(Setting st)
        {
            var row = quickRows.FirstOrDefault(r => r.St == st);
            var choice = row == null || st.C < 0 || st.C >= st.Choices.Count ? null : row.Choices.FirstOrDefault(c => c.Id == st.Choices[st.C][0]);
            if (choice == null) return;
            foreach (string k in row.Owns)
            {
                Setting o;
                if (!byName.TryGetValue(k, out o)) continue;
                object v;
                if (!choice.Values.TryGetValue(k, out v) || !SetValue(o, v)) SetValue(o, o.Default);
            }
            cfg.LastSettings = null;
            Log(row.Name + ": " + choice.Name + ".");
        }

        // Each Quick Setup row shows the choice its settings match, or Custom, with what that means underneath.
        void ShowQuickRows()
        {
            bool resized = false;
            foreach (var row in quickRows)
            {
                var keys = row.Owns.Where(byName.ContainsKey).ToDictionary(k => k, k => byName[k]);
                var hit = row.Choices.FirstOrDefault(c => keys.All(kv =>
                {
                    object want, have = kv.Value.Off ? null : Value(kv.Value);
                    if (!c.Values.TryGetValue(kv.Key, out want)) want = kv.Value.Default;
                    return CompareKey(have ?? kv.Value.Default) == CompareKey(want);
                }));
                string about = hit != null ? hit.About : "Your own mix: these settings don't match any choice here. Pick one to set them all.";
                row.St.C = hit != null ? row.Choices.IndexOf(hit) : row.St.Choices.Count - 1;
                if (row.St.Summary != about)
                {
                    resized = true;
                    row.St.Summary = about;
                }
            }
            if (resized) view.Rebuild(); else view.Invalidate();
        }

        void ShowCurrentPreset()
        {
            ShowQuickRows();
            if (presets.Count == 0) return;
            var p = CurrentPreset();
            if (p != null) left.ShowPreset(p.Name, p.About);
            else left.ShowPreset("Custom", (presetFrom != null ? "Your own mix, changed from " + presetFrom + "." : "Your own mix of settings.")
                                           + " Pick a preset to start over, or save these settings to use them again.");
        }

        // A tooltip's text in lines of about 70 characters (menu tooltips don't wrap by themselves).
        static string TipLines(string text)
        {
            var sb = new StringBuilder();
            int line = 0;
            foreach (string w in text.Split(' '))
            {
                if (line > 0 && line + 1 + w.Length > 70) { sb.Append('\n'); line = 0; }
                else if (line > 0) { sb.Append(' '); line++; }
                sb.Append(w);
                line += w.Length;
            }
            return sb.ToString();
        }

        // The settings in use, kept between runs (%APPDATA%\RemakeRandomizer\last_settings.json).
        static string LastSettingsPath
        {
            get { return Path.Combine(AppConfig.DataFolder(), "last_settings.json"); }
        }

        void SaveLastSettings()
        {
            if (testing || settings.Count == 0) return;
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(LastSettingsPath));
                File.WriteAllText(LastSettingsPath, SettingsJson());
            }
            catch (Exception) { }
        }

        // Run
        readonly StringBuilder logText = new StringBuilder();

        string LogText() { lock (logText) return logText.ToString(); }

        void Log(string text)
        {
            lock (logText) logText.AppendLine(text);
            if (IsDisposed) return;
            if (InvokeRequired) { try { BeginInvoke(new Action<string>(LogUi), text); } catch (Exception) { } return; }
            LogUi(text);
        }

        void LogUi(string text)
        {
            if (logPanel.Box.IsDisposed) return;
            logPanel.Box.AppendText(text + Environment.NewLine);
            if (logPanel.Busy && !text.StartsWith(" ")) SetStatus(text.StartsWith("== ") ? text.Substring(3) + "..." : text, Pal.TextDim);
        }

        void SafeInvoke(Action a)
        {
            if (IsDisposed) return;
            try { BeginInvoke(a); } catch (Exception) { }
        }

        // The bundled Python runs on its own. None of the player's PYTHON* settings (PYTHONPATH, PYTHONOPTIMIZE, which
        // would drop the format checks, ...) or RANDO_* switches get through, and no user packages (-s).
        string stepRomfs;     // the game files this run's steps read (the tools' REMAKE_ROMFS)
        string stepOriginal;  // where this game copy's originals and install record live (REMAKE_ORIGINAL)
        Process current;      // the step running now (stopped if the window closes)
        string lastStepLine;  // last line the running (or last) step wrote, which says why it stopped if it did

        void Isolate(ProcessStartInfo psi)
        {
            var env = psi.EnvironmentVariables;
            foreach (var k in env.Keys.Cast<string>().ToList())
                if (k.StartsWith("PYTHON", StringComparison.OrdinalIgnoreCase) || k.StartsWith("RANDO_", StringComparison.OrdinalIgnoreCase))
                    env.Remove(k);
            env["PYTHONHASHSEED"] = "0";
            env["PYTHONIOENCODING"] = "utf-8";
            env["PYTHONNOUSERSITE"] = "1";
            if (!string.IsNullOrEmpty(stepRomfs)) env["REMAKE_ROMFS"] = PyPath(stepRomfs).Replace(Path.DirectorySeparatorChar, '/');
            if (!string.IsNullOrEmpty(stepOriginal)) env["REMAKE_ORIGINAL"] = PyPath(stepOriginal);
            env.Remove("REMAKE_IGNORE_RUNNING");  // only a test on a scratch copy of a game folder (IgnoreRunning) sets it
            if (IgnoreRunning) env["REMAKE_IGNORE_RUNNING"] = "1";
        }

        // The bundled Python (python\python.exe), else the one on PATH. Windows only loads a DLL from a path of at
        // most 250 characters, whether long paths are on or not. I measured it: python\DLLs\unicodedata.pyd loads
        // at 250 and fails at 251 with "The filename or extension is too long", and a player's 224-character folder
        // made it 252. So Python is started through the folder's short (8.3) path, its working folder is that too,
        // and paths under the folder reach it the same way.
        string Python()
        {
            string bundled = Path.Combine(root, "python", "python.exe");
            return File.Exists(bundled) ? Path.Combine(pyRoot, "python", "python.exe") : "python";
        }

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        static extern uint GetShortPathNameW(string longPath, StringBuilder shortPath, uint size);

        // the short (8.3) form of an existing path, or the path itself when the volume keeps no short names
        static string ShortPath(string p)
        {
            try
            {
                string q = p.Length >= 240 && !p.StartsWith(@"\\") ? @"\\?\" + p : p;
                var sb = new StringBuilder(1024);
                uint n = GetShortPathNameW(q, sb, (uint)sb.Capacity);
                if (n >= sb.Capacity)
                {
                    sb = new StringBuilder((int)n + 1);
                    n = GetShortPathNameW(q, sb, (uint)sb.Capacity);
                }
                if (n == 0 || n >= sb.Capacity) return p;
                string sp = sb.ToString();
                if (sp.StartsWith(@"\\?\") && !p.StartsWith(@"\\?\")) sp = sp.Substring(4);
                return sp.Length > 0 && sp.Length <= p.Length ? sp : p;
            }
            catch (Exception) { return p; }
        }

        // a path the way Python gets it, through the short path when it's under the randomizer's folder
        string PyPath(string p)
        {
            if (string.IsNullOrEmpty(p) || pyRoot == root) return p;
            if (string.Equals(p, root, StringComparison.OrdinalIgnoreCase)) return pyRoot;
            return p.StartsWith(root + "\\", StringComparison.OrdinalIgnoreCase) ? pyRoot + p.Substring(root.Length) : p;
        }

        // A step's arguments, with the paths under the randomizer's folder going through the short path too.
        string PyArgs(string args) { return pyRoot == root ? args : args.Replace(root + "\\", pyRoot + "\\"); }

        // > 0 when the bundled Python can't run from here even through the short path. It's the length its deepest
        // DLL would have (python\...\*.pyd, *.dll, numpy's are the deepest at about 100 characters). 0 when it can,
        // or when Python isn't bundled.
        int PythonTooDeep()
        {
            string py = Path.Combine(root, "python");
            if (!File.Exists(Path.Combine(py, "python.exe")) || pyRoot.Length + 130 <= 250) return 0;
            int most = 0;
            try
            {
                string lp = Long(py);
                foreach (var pat in new[] { "*.pyd", "*.dll" })
                    foreach (var f in Directory.EnumerateFiles(lp, pat, SearchOption.AllDirectories))
                        most = Math.Max(most, f.Length - lp.Length);
            }
            catch (Exception) { }
            int deepest = pyRoot.Length + "\\python".Length + most;
            return deepest > 250 ? deepest : 0;
        }

        // key is the step's name for the progress bar (RunProgress.Plan). Its tool's "@progress F" lines move the bar
        // and stay out of the log (tools/progress.py only prints them with REMAKE_PROGRESS=1, which we set here).
        ProcessStartInfo StepInfo(string args)
        {
            var psi = new ProcessStartInfo(Python(), "-s " + PyArgs(args))
            {
                WorkingDirectory = pyRoot, UseShellExecute = false, RedirectStandardOutput = true, RedirectStandardError = true,
                CreateNoWindow = true, StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8
            };
            Isolate(psi);
            return psi;
        }

        int Step(string what, string args, string key = null)
        {
            Log("== " + what);
            lastStepLine = "";
            var psi = StepInfo(args);
            psi.EnvironmentVariables["REMAKE_PROGRESS"] = "1";
            var prog = key != null ? runProgress : null;
            if (prog != null) prog.Start(key);
            using (var p = new Process { StartInfo = psi })
            {
                p.OutputDataReceived += (s, e) =>
                {
                    if (e.Data == null) return;
                    if (e.Data.StartsWith("@progress "))
                    {
                        double f;
                        string[] parts = e.Data.Split(' ');
                        if (prog != null && double.TryParse(parts[1], NumberStyles.Float, CultureInfo.InvariantCulture, out f))
                            prog.Report(f);
                        return;
                    }
                    if (!e.Data.StartsWith("  note")) Log(e.Data);
                    if (e.Data.Trim() != "") lastStepLine = e.Data.Trim();
                };
                p.ErrorDataReceived += (s, e) => { if (e.Data != null) { Log(e.Data); if (e.Data.Trim() != "") lastStepLine = e.Data.Trim(); } };
                try { p.Start(); }
                catch (Exception e)
                {
                    Log("Couldn't start Python (" + Python() + "): " + e.Message);
                    if (prog != null) prog.End(key, false);
                    return -1;
                }
                current = p;
                p.BeginOutputReadLine(); p.BeginErrorReadLine(); p.WaitForExit();
                current = null;
                if (prog != null) prog.End(key, p.ExitCode == 0);
                return p.ExitCode;
            }
        }

        // The bars while a seed is made, 30 frames a second. They ease toward RunProgress.Overall(). After a seed that
        // worked the button fills, says "Done" for a second and then goes back to being the Make button. After a
        // failure it goes back at once.
        void ProgressTick()
        {
            var rp = runProgress;
            if (rp == null)
            {
                progressTimer.Stop();
                return;
            }
            progressFrame++;
            double target = runFinished && runOk ? 1.0 : rp.Overall();
            if (target > shownProgress)
                shownProgress = Math.Min(target, shownProgress + Math.Max((target - shownProgress) * 0.12, 0.002));
            int pct = (int)Math.Floor(shownProgress * 100 + 1e-9);
            bool indeterminate = rp.Indeterminate && !runFinished;
            string label = runFinished ? "Done"
                         : indeterminate ? "Preparing (only this once)\nPreparing"
                         : "Making the seed \u00b7 " + pct + "%\nMaking \u00b7 " + pct + "%\n" + pct + "%";
            if (runFinished && (!runOk || (shownProgress >= 1.0 && ++doneFrames > 30)))
            {
                progressTimer.Stop();
                runProgress = null;
                left.Make.Show(-1, false, null, 0);
                logPanel.Progress = -1;
                logPanel.Elapsed = "";
                logPanel.Invalidate();
                return;
            }
            left.Make.Show(shownProgress, indeterminate, label, progressFrame);
            logPanel.Progress = indeterminate ? -1 : shownProgress;
            var el = DateTime.Now - rp.Started;
            string elapsed = string.Format("{0}:{1:00}", (int)el.TotalMinutes, el.Seconds);
            if (elapsed != logPanel.Elapsed)
            {
                logPanel.Elapsed = elapsed;
                logPanel.Invalidate();
            }
        }

        // A check that only reads what the steps before it made can run beside the next step, on another core.
        // StartSide starts it with its lines held back. EndSide waits for it, logs them under its heading and gives
        // its exit code.
        Process side;
        string sideWhat;
        readonly List<string> sideLines = new List<string>();

        void StartSide(string what, string args)
        {
            sideWhat = what;
            lock (sideLines) sideLines.Clear();
            var p = new Process { StartInfo = StepInfo(args) };
            p.OutputDataReceived += (s, e) => { if (e.Data != null && !e.Data.StartsWith("  note")) lock (sideLines) sideLines.Add(e.Data); };
            p.ErrorDataReceived += (s, e) => { if (e.Data != null) lock (sideLines) sideLines.Add(e.Data); };
            try { p.Start(); }
            catch (Exception e)
            {
                lock (sideLines) sideLines.Add("Couldn't start Python (" + Python() + "): " + e.Message);
                p.Dispose();
                return;
            }
            side = p;
            p.BeginOutputReadLine(); p.BeginErrorReadLine();
        }

        int EndSide()
        {
            var p = side;
            int code = -1;
            if (p != null)
            {
                p.WaitForExit();  // with no timeout it also waits for the last lines
                code = p.ExitCode;
                side = null;
                p.Dispose();
            }
            Log("== " + sideWhat);
            lock (sideLines)
                foreach (var l in sideLines)
                {
                    Log(l);
                    if (l.Trim() != "") lastStepLine = l.Trim();
                }
            return code;
        }

        void StopStep()
        {
            foreach (var p in new[] { current, side })
                try { if (p != null && !p.HasExited) p.Kill(); } catch (Exception) { }
        }


        // A new seed the way OoTR makes them, 10 letters and digits. That's about 3.7 quadrillion for each choice of
        // settings (the generator mixes the seed with every setting and hashes it). Any seed text OoTR keeps (letters,
        // digits, - and _) can be typed in instead, numbers included.
        static readonly System.Security.Cryptography.RandomNumberGenerator seedRng = System.Security.Cryptography.RandomNumberGenerator.Create();

        static string NewSeed()
        {
            const string abc = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
            var sb = new StringBuilder();
            var b = new byte[1];
            while (sb.Length < 10)
            {
                seedRng.GetBytes(b);
                if (b[0] < 252) sb.Append(abc[b[0] % 36]);  // 252 = 7 x 36: every character equally likely
            }
            return sb.ToString();
        }

        // OoTR's rule (Settings.sanitize_seed keeps letters, digits, - and _), and it's safe in a folder name too
        static bool SeedOk(string seed)
        {
            return seed.Length > 0 && seed.Length <= 32 && seed.All(ch => (ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z') || (ch >= '0' && ch <= '9') || ch == '-' || ch == '_');
        }

        static string Q(string s)  // for CommandLineToArgvW, escape quotes and double the backslashes before them
        {
            var sb = new StringBuilder("\"");
            int bs = 0;
            foreach (char c in s ?? "")
            {
                if (c == '\\')
                {
                    bs++;
                    continue;
                }
                if (c == '"')
                {
                    sb.Append('\\', bs * 2 + 1);
                    sb.Append('"');
                }
                else
                {
                    sb.Append('\\', bs);
                    sb.Append(c);
                }
                bs = 0;
            }
            sb.Append('\\', bs * 2);
            sb.Append('"');
            return sb.ToString();
        }

        public void ExportSettings(string input, string output_)
        {
            testing = true;
            LoadSettingsFile(input, false);
            File.WriteAllText(output_, SettingsJson());
        }

        public void NoMemory() { testing = true; }  // a screenshot run leaves app.json and the last settings alone

        // for testing, scrolls the settings page (logical pixels, or "end") before the screenshot
        public void TestScroll(string v)
        {
            if (v.StartsWith("left:"))
            {
                left.ScrollBy(v == "left:end" ? int.MaxValue / 2 : Px(int.Parse(v.Substring(5))));
                return;
            }
            view.Scroll.Offset = v == "end" ? int.MaxValue / 2 : Px(int.Parse(v));
            view.Scroll.Clamp();
            view.Invalidate();
        }

        public void SelectTab(string tab)
        {
            int i;
            if (tab.StartsWith("search:")) search.Text = tab.Substring(7);
            else if (int.TryParse(tab, out i)) ShowTab(i);
        }

        public void SelfTest(string dir, string seed, string settingsFile)
        {
            testing = true;  // nothing of the test is remembered (app.json, last_settings.json)
            if (settingsFile != null) LoadSettingsFile(settingsFile, true);
            left.Targets.Pick("sdcard");
            left.Seed.Text = seed;
            left.PathBox.Text = dir;
            Run(null, ok =>
            {
                try { File.WriteAllText(Path.Combine(dir, "selftest.log"), (ok ? "OK" : "FAILED") + Environment.NewLine + LogText()); } catch (Exception) { }
                Close();
            });
        }

        // Self-test of the Longshot 4.0 mod path (--selftest DIR SEED --longshot LAUNCHER, a launcher folder with
        // library.json) on a scratch launcher folder, DIR\LongshotHome4, never the real one. Its library.json is the
        // real one's, its versions\<id> a junction to the real version folder (only read: the game folder, the
        // builder, the game files index), and its profiles\default a new profile naming the real .nup, with upscalers,
        // a licence and a settings folder, whose Mods list has our id switched off on the launcher's copy of a 3.x
        // seed (mods\local~rando-of-time). "Make the seed" unpacks the game files into
        // DIR\LongshotHome4\rando-of-time\romfs and installs the seed into our own profile, which it makes beside
        // Default (Default's game, upscalers and settings, not its licence), leaving Default as it was (the answer to
        // "Still playing your older seed?" is keep it), with the D-pad wheels', unequip's and the file-select card's
        // code in mods of their own under the seed's line when the seed has them. Then mod-status, the seed again answering take it out (the old
        // one and its line leave Default, the other mod stays), and "Restore the original game" (mod-remove), which
        // takes the seed and those mods out of our profile and keeps both profiles. DIR\selftest.log gets OK or
        // FAILED, each check, then the app's log. The junction and the unpacked files are removed at the end.
        public void SelfTestLongshot4(string dir, string seed, string settingsFile, string real)
        {
            testing = true;
            IgnoreRunning = true;  // a scratch profile, the real game may be running meanwhile
            dir = Path.GetFullPath(dir);
            real = Path.GetFullPath(real).TrimEnd('\\');
            string home = Path.Combine(dir, "LongshotHome4"), profile = Path.Combine(home, "profiles", "default");
            string mods = Path.Combine(profile, "mods"), copy = Path.Combine(mods, "local~rando-of-time"), mod = Path.Combine(mods, LongshotGame.ModFolder4);
            string unpacked = Path.Combine(home, LongshotGame.Unpacked), versionLink = null;
            var lines = new List<string>();
            bool good = true;
            Action<bool, string> check = (ok, what) => { lines.Add((ok ? "ok      " : "FAILED  ") + what); if (!ok) good = false; };
            Func<string, bool> isLink = q => Directory.Exists(q) && (File.GetAttributes(q) & FileAttributes.ReparsePoint) != 0;
            Func<string, Dictionary<string, object>> json = f => { try { return new JavaScriptSerializer().DeserializeObject(File.ReadAllText(f)) as Dictionary<string, object>; } catch (Exception) { return null; } };
            Func<string, List<Dictionary<string, object>>> listedIn = p =>
            {
                var top = json(Path.Combine(p, "profile.json"));
                object m;
                return top != null && top.TryGetValue("mods", out m) && m is IEnumerable ? ((IEnumerable)m).OfType<Dictionary<string, object>>().ToList() : new List<Dictionary<string, object>>();
            };
            Func<List<Dictionary<string, object>>> listed = () => listedIn(profile);
            Func<string, Dictionary<string, object>> oursIn = p => listedIn(p).FirstOrDefault(m => m.ContainsKey("id") && (m["id"] as string) == LongshotGame.ModId4);
            Func<Dictionary<string, object>> ours = () => oursIn(profile);
            string realGame = null;
            Func<string> realState = () =>  // the real game folder's data and the real profile's list, so any write would show
            {
                long n = 0, bytes = 0, newest = 0;
                if (realGame != null)
                    foreach (var f in new DirectoryInfo(Path.Combine(realGame, "data")).EnumerateFiles("*", SearchOption.AllDirectories))
                    {
                        n++;
                        bytes += f.Length;
                        newest = Math.Max(newest, f.LastWriteTimeUtc.Ticks);
                    }
                string prof = Path.Combine(real, "profiles", "default", "profile.json");
                int profiles = Directory.Exists(Path.Combine(real, "profiles")) ? Directory.GetDirectories(Path.Combine(real, "profiles")).Length : 0;
                return n + " files, " + bytes + " bytes, newest " + new DateTime(newest, DateTimeKind.Utc).ToString("u")
                     + "; profile.json " + (File.Exists(prof) ? File.GetLastWriteTimeUtc(prof).Ticks.ToString() : "none") + "; " + profiles + " profile(s)";
            };
            Action end = () =>
            {
                try { if (versionLink != null && isLink(versionLink)) Directory.Delete(versionLink); }  // only the link
                catch (Exception e) { check(false, "removing the junction " + versionLink + ": " + e.Message); }
                check(versionLink == null || !Directory.Exists(versionLink), "the junction is removed");
                try { if (Directory.Exists(unpacked) && !isLink(unpacked)) Directory.Delete(unpacked, true); }
                catch (Exception e) { check(false, "removing the unpacked game files: " + e.Message); }
                try { File.WriteAllText(Path.Combine(dir, "selftest.log"), (good ? "OK" : "FAILED") + Environment.NewLine + string.Join(Environment.NewLine, lines) + Environment.NewLine + Environment.NewLine + LogText()); }
                catch (Exception) { }
                Close();
            };
            try
            {
                if (settingsFile != null) LoadSettingsFile(settingsFile, true);
                var lib = json(Path.Combine(real, "library.json"));
                string vid = lib != null && lib.ContainsKey("default") ? lib["default"] as string : null;
                var realProfile = json(Path.Combine(real, "profiles", "default", "profile.json"));
                var realG = LongshotGame.Find(real);
                realGame = realG.Folder != "" ? realG.Folder : null;
                if (vid == null || realProfile == null || !realG.Four)
                {
                    check(false, "no Longshot 4.0 game in " + real + (realG.Why != null ? ": " + realG.Why : ""));
                    end();
                    return;
                }
                if (Directory.Exists(home))
                {
                    check(false, home + " is there already: the test starts from a folder without it");
                    end();
                    return;
                }
                Directory.CreateDirectory(Path.Combine(home, "versions"));
                File.Copy(Path.Combine(real, "library.json"), Path.Combine(home, "library.json"));
                versionLink = Path.Combine(home, "versions", vid);
                using (var mk = Process.Start(new ProcessStartInfo("cmd.exe", "/c mklink /J " + Q(versionLink) + " " + Q(Path.Combine(real, "versions", vid))) { UseShellExecute = false, CreateNoWindow = true }))
                    mk.WaitForExit();
                check(isLink(versionLink), "the scratch launcher's versions\\" + vid + " is a junction to the real one");
                // a profile of our own: the real .nup and version, our id switched off on the launcher's copy
                Directory.CreateDirectory(Path.Combine(copy, "romfs"));
                File.WriteAllText(Path.Combine(copy, "mod.toml"), "id = \"" + LongshotGame.ModId4 + "\"\nname = \"" + LongshotGame.ModName + "\"\nversion = \"1.0.0\"\n");
                File.WriteAllText(Path.Combine(copy, "mod.json"), "{\"id\": \"" + LongshotGame.ModId4 + "\"}");
                var prof = new Dictionary<string, object>();
                foreach (var k in new[] { "game", "version", "language", "v" }) if (realProfile.ContainsKey(k)) prof[k] = realProfile[k];
                prof["name"] = "Self-test";
                prof["mods_recorded"] = 1;
                prof["upscalers"] = new List<object> { "dlss" };
                prof["licenses"] = new Dictionary<string, object> { { "nvidia", "self-test" } };
                Directory.CreateDirectory(Path.Combine(profile, "settings"));
                File.WriteAllText(Path.Combine(profile, "settings", "settings.toml"), "# the self-test's settings\n");
                prof["mods"] = new List<object> { new Dictionary<string, object> { { "id", "local/another-mod" }, { "on", true }, { "path", "mods/another-mod" } },
                                                  new Dictionary<string, object> { { "id", LongshotGame.ModId4 }, { "on", false }, { "path", "mods/local~rando-of-time" } } };
                Directory.CreateDirectory(Path.Combine(mods, "another-mod", "romfs"));
                File.WriteAllText(Path.Combine(profile, "profile.json"), new JavaScriptSerializer().Serialize(prof));
                string before = realState();

                // finding the game
                var g = LongshotGame.Find(home);
                check(g.Four && g.Home == home && g.Version == realG.Version && g.Default && g.Profile == profile && g.ProfileName == "Self-test" && !g.OurProfile,
                      "the launcher folder: its default version, " + g.Short() + ", profile " + g.ProfileName + " (ours isn't made yet)");
                check(g.Folder.StartsWith(versionLink + "\\") && File.Exists(Path.Combine(g.Folder, "data", "longshot_romfs.idx")), "its game folder: " + g.Folder);
                check(g.Romfs == Path.Combine(unpacked, "romfs") && g.ModDir == mod, "game files " + g.Romfs + ", the seed's mod " + g.ModDir);
                check(LongshotGame.Find(g.Folder).Folder == g.Folder && LongshotGame.Find(profile).Folder == g.Folder, "its game folder or its profile: the same game");
                string old3 = Path.Combine(home, "builds", "stable", "v3.2.0");
                Directory.CreateDirectory(Path.Combine(old3, "romfs", "Pack"));
                check(LongshotGame.Find(old3).Four, "an old 3.x build folder under it: the launcher's 4.0 game");
                Directory.Delete(Path.Combine(home, "builds"), true);  // empty fakes
                check(g.SwitchedOff() == Path.Combine(profile, "profile.json"), "the seed's line switched off in the profile is noticed");
                var older = g.OlderSeeds();
                check(older.Count == 1 && older[0].Dir == copy && older[0].ProfileName == "Self-test" && !older[0].On && older[0].Seed == null,
                      "the older seed, before our profile is made: the launcher's copy in Self-test, switched off, no seed number");
                string asked = OlderQuestion(older);
                check(asked.Contains("Your Self-test profile still has a seed from before") && asked.Contains("It's switched off there, so Self-test plays the game as it is")
                      && asked.Contains("Keep it if you're still playing") && asked.Contains("in the " + LongshotGame.OurProfileName + " profile either way"),
                      "the question about it names the profile and says it's switched off");
                var onOne = new List<LongshotGame.OlderSeed> { new LongshotGame.OlderSeed { Dir = copy, ProfileName = "Self-test", Seed = "1234", On = true } };
                check(OlderQuestion(onOne).Contains("still has seed 1234") && OlderQuestion(onOne).Contains("It's switched on there, so Self-test plays that seed and not the game as it is"),
                      "for one switched on, it says that profile plays that seed");
                check(OthersPlay(onOne) == "your other profiles play the game as it is, except Self-test, which still has an older seed switched on"
                      && OthersPlay(older) == "your other profiles play the game as it is",
                      "the notes say which other profile still plays an older seed, and nothing for one switched off");
                string bare = Path.Combine(dir, "LongshotHome4Bare");
                Directory.CreateDirectory(Path.Combine(bare, "versions"));
                File.WriteAllText(Path.Combine(bare, "library.json"), "{\"default\": \"none\", \"format\": 1}");
                var nb = LongshotGame.Find(bare);
                check(nb.Folder == "" && nb.Why != null && nb.Why.Contains("profile"), "a launcher folder with no profile yet says so: " + nb.Why);
                Directory.Delete(bare, true);

                // the seed, as a mod
                left.Targets.Pick("longshot");
                left.PathBox.Text = home;
                check(left.RomfsTitle.Contains(g.Short()) && left.RomfsTitle.Contains("Self-test") && left.RomfsTitle.Contains(LongshotGame.OurProfileName),
                      "the note under the box names the version, the player's profile and ours: " + left.RomfsTitle);
                left.Seed.Text = seed;
                TestTakeOutOlder = false;
                Run(null, ok =>
                {
                    check(ok, "Make the seed: made, and installed as a Longshot mod");
                    check(LogText().Contains("Older seed: a seed in your Self-test profile. You said keep it"), "the log says the older seed was kept");
                    check(File.Exists(Path.Combine(unpacked, "romfs", ".rando-of-time-game.json")) && Directory.Exists(Path.Combine(unpacked, "romfs", "Pack")),
                          "the game files the tools read are unpacked in " + Path.Combine(unpacked, "romfs"));
                    // our own profile, made beside Default
                    var g2 = LongshotGame.Find(home);
                    string mine = g2.Profile ?? "", ourMod = Path.Combine(mine, "mods", LongshotGame.ModFolder4);
                    check(g2.OurProfile && g2.ProfileName == LongshotGame.OurProfileName && Path.GetDirectoryName(mine) == Path.Combine(home, "profiles")
                          && Path.GetFileName(mine).StartsWith("p-") && g2.Folder == g.Folder,
                          "the seed's profile is our own, " + mine + ", playing the same game folder");
                    var made = json(Path.Combine(mine, "profile.json")) ?? new Dictionary<string, object>();
                    object v;
                    check((made.TryGetValue(LongshotGame.ProfileKey, out v) ? v as string : null) == Path.GetFileName(mine) && Equals(made.ContainsKey("game") ? made["game"] : null, prof["game"])
                          && made.ContainsKey("upscalers") && !made.ContainsKey("licenses") && !made.ContainsKey("copy_of")
                          && made.ContainsKey("version") && (!prof.ContainsKey("version") || Equals(made["version"], prof["version"])),
                          "our profile.json: our key, Default's game, Longshot version and upscalers, not its licence");
                    check(File.Exists(Path.Combine(mine, "settings", "settings.toml")) && !Directory.Exists(Path.Combine(mine, "saves")) && !File.Exists(Path.Combine(mine, "trust.json")),
                          "our profile has Default's settings, and no saves or trust of its own yet");
                    string list = Path.Combine(ourMod, "randomizer_files.txt"), record = Path.Combine(ourMod, "rando-of-time.json");
                    check(File.Exists(record) && File.Exists(list) && File.Exists(Path.Combine(ourMod, "seed.txt")), "the mod folder has its record, file list and seed.txt: " + ourMod);
                    string ourToml = Path.Combine(ourMod, "mod.toml"), tomlText = File.Exists(ourToml) ? File.ReadAllText(ourToml) : "";
                    check(tomlText.Contains("id = \"" + LongshotGame.ModId4 + "\"") && tomlText.Contains("order = \"last\""),
                          "its mod.toml gives it our id, " + LongshotGame.ModId4 + ", and order = \"last\"");
                    var seedCheats = Path.Combine(root, "out", "seed_" + seed, "cheats");
                    if (Directory.Exists(seedCheats) && Directory.GetFiles(seedCheats, "*.txt").Length > 0)
                        check(File.Exists(Path.Combine(ourMod, "main.js")) && tomlText.Contains("entry = \"main.js\"") && tomlText.Contains("[[settings]]")
                              && tomlText.Contains("\"memory.write\"") && tomlText.Contains("label = \"Map: hide ") && !Directory.Exists(Path.Combine(ourMod, "cheats")),
                              "the map switches are the mod's settings, with its main.js, and there's no cheats folder (Longshot 4.0 doesn't run a mod.toml mod's cheats)");
                    var rels = File.Exists(list) ? File.ReadAllLines(list).Where(r => r.Trim() != "").ToList() : new List<string>();
                    int present = rels.Count(r => File.Exists(Long(Path.Combine(ourMod, "romfs", r))));
                    check(rels.Count > 0 && present == rels.Count, present + " of the " + rels.Count + " listed files are in the mod's romfs");
                    check(InstalledSeed(record) == seed, "the mod's record names seed " + seed);
                    var line = oursIn(mine);
                    var seedCode = CodePatches(Path.Combine(root, "out", "seed_" + seed)).Select(Path.GetFileName).ToList();
                    var split = LongshotGame.CodeMods4.Where(c => seedCode.Contains(c[0])).ToList();
                    var ids = listedIn(mine).Select(m => m.ContainsKey("id") ? m["id"] as string : null).ToList();
                    check(line != null && (line["path"] as string) == "mods/" + LongshotGame.ModFolder4 && line["on"] is bool && (bool)line["on"]
                          && ids.SequenceEqual(new[] { LongshotGame.ModId4 }.Concat(split.Select(c => "local/" + c[1])))
                          && listedIn(mine).All(m => m["on"] is bool && (bool)m["on"]),
                          "our profile's Mods list: our line, at " + (line != null ? line["path"] : "nothing") + ", then " + split.Count + " code mod(s) of its own under it, all on");
                    string seedOut = Path.Combine(root, "out", "seed_" + seed), dpad = Path.Combine("Sequence", "UpdateShortCutOpenHoldFrameCounter.module.ainb"),
                           wheelGraph = Path.Combine("Sequence", "ShortCut.module.ainb"), wheelsOff = Path.Combine(seedOut, "switched", "rando_of_time_gear_wheel", "off");
                    foreach (var c in split)
                    {
                        string cm = Path.Combine(mine, "mods", c[1]), toml = Path.Combine(cm, "mod.toml");
                        bool files = c[0] != "rando_of_time_gear_wheel.pchtxt" ||
                                     File.Exists(Path.Combine(cm, "romfs", dpad)) && File.ReadAllBytes(Path.Combine(cm, "romfs", dpad)).SequenceEqual(File.ReadAllBytes(Path.Combine(seedOut, "patch", dpad)))
                                     && File.Exists(Path.Combine(cm, "romfs", wheelGraph)) && File.ReadAllBytes(Path.Combine(cm, "romfs", wheelGraph)).SequenceEqual(File.ReadAllBytes(Path.Combine(seedOut, "patch", wheelGraph)));
                        check(File.Exists(Path.Combine(cm, "exefs", c[0])) && File.Exists(LongshotGame.RecordIn(cm)) && File.Exists(toml)
                              && File.ReadAllText(toml).Contains("id = \"local/" + c[1] + "\"") && File.ReadAllText(toml).Contains("order = \"last\"")
                              && !File.Exists(Path.Combine(ourMod, "exefs", c[0])) && files,
                              c[2] + ": its own mod, " + cm + ", with its code, its mod.toml" + (c[0] == "rando_of_time_gear_wheel.pchtxt" ? " and the wheels' two D-pad graphs" : "") + "; not in the seed's exefs");
                    }
                    if (split.Any(c => c[0] == "rando_of_time_gear_wheel.pchtxt"))
                        check(File.Exists(Path.Combine(ourMod, "romfs", dpad)) && File.ReadAllBytes(Path.Combine(ourMod, "romfs", dpad)).SequenceEqual(File.ReadAllBytes(Path.Combine(wheelsOff, dpad)))
                              && !File.Exists(Path.Combine(ourMod, "romfs", wheelGraph)),
                              "the seed keeps the plain hold graph for when the wheels' mod is off, and not the wheel's own graph");
                    // Default left as it was: the old seed and its line stay, so it can still be finished there
                    var old = ours();
                    check(Directory.Exists(copy) && !Directory.Exists(mod) && old != null && (old["path"] as string) == "mods/local~rando-of-time" && old["on"] is bool && !(bool)old["on"]
                          && listed().Count == 2, "Default is as it was: the launcher's copy of the 3.x seed and its line (off) stay");
                    check(LogText().Contains("pick the " + LongshotGame.OurProfileName + " profile") && LogText().Contains("older seed is still in your Self-test profile"),
                          "the log says which profile to pick, and that Default still has an older seed");
                    check(LogText().Contains("installed as a Longshot mod, in " + ourMod + ".") && LogText().Contains("Pick the " + LongshotGame.OurProfileName + " profile in Longshot's launcher")
                          && !LogText().Contains("has the randomizer's mod switched off"),
                          "the app's own Done line names our profile and its mod folder, and sees our line on");
                    string usen = Path.Combine("Mals", "USen.Product.110.sarc.zs"), patchText = Path.Combine(root, "out", "seed_" + seed, "patch", usen);
                    check(File.Exists(patchText) && File.Exists(Path.Combine(ourMod, "romfs", usen))
                          && !File.ReadAllBytes(patchText).SequenceEqual(File.ReadAllBytes(Path.Combine(ourMod, "romfs", usen))),
                          "the mod's English text carries Longshot's PC wording");
                    check(realState() == before, "the real game folder and profiles are unchanged: " + before);
                    var status = new Thread(() =>
                    {
                        Step("Test: the mod's status", "tools/install.py mod-status " + Q(g.Romfs));
                        string said = LogText();
                        SafeInvoke(() =>
                        {
                            check(said.Contains("installed as a mod:") && said.Contains(" files, complete") && !said.Contains(" CHANGED"), "mod-status: complete");
                            if (File.Exists(Path.Combine(ourMod, "main.js")))
                                check(said.Contains("the map switches: ") && said.Contains("the mod's settings in Longshot's Mods list") && !said.Contains("is GONE"),
                                      "mod-status: the map switches as the mod's settings");
                            check(said.Contains("in the " + LongshotGame.OurProfileName + " profile") && said.Contains("in Longshot's Mods list: on")
                                  && said.Contains("an older seed is in your Self-test profile"), "mod-status: in our profile, switched on, and Default's older seed");
                            var splitNow = LongshotGame.CodeMods4.Where(c => Directory.Exists(Path.Combine(mine, "mods", c[1]))).ToList();
                            check(splitNow.All(c => said.Contains(c[2] + ", a mod of its own: on")) && !said.Contains("ABOVE the seed"),
                                  "mod-status: " + splitNow.Count + " code mod(s) of its own, each on and under the seed");
                            var plan = PlanRestore("longshot", home);
                            check(plan.HasMod && !plan.OldInstall && plan.Message.Contains(ourMod) && plan.Message.Contains(seed) && plan.Message.Contains(copy)
                                  && splitNow.All(c => plan.Message.Contains(Path.Combine(mine, "mods", c[1]))),
                                  "the restore question names the seed, its mod folder, its code mods and Default's older seed");
                            // the seed again, this time saying take the older seed out
                            TestTakeOutOlder = true;
                            Run(null, ok3 =>
                            {
                                check(ok3, "Make the seed again, taking the older seed out: made");
                                var took = LogText().Split('\n');
                                check(took.Any(l => l.Contains("removed") && l.Contains("local~rando-of-time")) && took.Any(l => l.Contains("its line in the Mods list of your Self-test profile")),
                                      "the log shows the older seed and its line taken out");
                                string afterTake = LogText().Substring(Math.Max(0, LogText().LastIndexOf("You said take it out")));
                                check(!afterTake.Contains("NOTE: an older seed is still") && afterTake.Contains("press Play. Your other profiles play the game as it is")
                                      && !afterTake.Contains("play the game as it is, except"),
                                      "and from then on it doesn't say the older seed is still there");
                                check(!LogText().Contains("other seeds are on"), "the code mods the first seed left don't count as other seeds when the next one goes in");
                                check(!Directory.Exists(copy) && ours() == null && listed().Count == 1 && Directory.Exists(Path.Combine(mods, "another-mod")),
                                      "Default's older seed and its line are gone, the other mod and its line stay");
                                var again = oursIn(mine);
                                check(File.Exists(record) && InstalledSeed(record) == seed && again != null && again["on"] is bool && (bool)again["on"], "our seed and its line (on) stay");
                                check(LongshotGame.Find(home).OlderSeeds().Count == 0 && File.Exists(Path.Combine(profile, "profile.json")), "no older seed left, and Default stays");
                                check(realState() == before, "the real game folder and profiles are still unchanged");
                                Restore(false, ok2 =>
                                {
                                    check(ok2, "Restore the original game: done");
                                    check(!Directory.Exists(ourMod) && oursIn(mine) == null && File.Exists(Path.Combine(mine, "profile.json"))
                                          && LongshotGame.CodeMods4.All(c => !Directory.Exists(Path.Combine(mine, "mods", c[1]))) && listedIn(mine).Count == 0,
                                          "the mod folder, its code mods and their lines are gone from our profile, which stays");
                                    check(!Directory.Exists(copy) && ours() == null && listed().Count == 1, "Default's older seed and its line are still gone, the other mod's stays");
                                    check(realState() == before, "the real game folder and profiles are still unchanged");
                                    var after = PlanRestore("longshot", home);
                                    check(after.Nothing != null, "afterwards there's nothing to restore");
                                    end();
                                });
                            });
                        });
                    }) { IsBackground = true };
                    status.Start();
                });
            }
            catch (Exception e)
            {
                check(false, "error: " + e.Message);
                end();
            }
        }

        // Self-test of the Longshot mod path (--selftest DIR SEED --longshot ROMFS) on a scratch launcher folder,
        // never the real game folder. DIR\LongshotHome\builds.json names builds\stable\v3.1.0 as its default build,
        // and that build's romfs is a junction to ROMFS (only read) next to an empty bin.
        // First it tests finding the game (pure checks, including a second fake launcher folder). Then, with a gone
        // builds\rc in the box and the mod switched off in the launcher's user\mods.json, it runs "Make the seed"
        // (the box moves to the launcher folder, the seed goes in as a mod, the switch is noticed),
        // tools/install.py mod-status, and "Restore the original game" (mod-remove). ROMFS must be the same
        // throughout.
        // DIR\selftest.log gets OK or FAILED, each check, then the app's log. The junction is removed at the end.
        public void SelfTestLongshot(string dir, string seed, string settingsFile, string romfsSrc)
        {
            testing = true;        // nothing of the test is remembered (app.json, last_settings.json)
            IgnoreRunning = true;  // a scratch game folder, the real game may be running meanwhile
            dir = Path.GetFullPath(dir);
            string home = Path.Combine(dir, "LongshotHome"), game = Path.Combine(home, "builds", "stable", "v3.1.0");
            string junction = Path.Combine(game, "romfs"), stale = Path.Combine(home, "builds", "rc");
            string textsLink = Path.Combine(game, "texts"), textsSrc = null;  // Longshot's text copies, the PC wording
            string image = Path.Combine(game, "image.bin");  // a copy of the game's code, for a seed's code patch check
            string mod = Path.Combine(game, "mods", LongshotGame.ModName);
            var lines = new List<string>();
            bool good = true;
            Action<bool, string> check = (ok, what) => { lines.Add((ok ? "ok      " : "FAILED  ") + what); if (!ok) good = false; };
            Func<string, bool> isLink = p => Directory.Exists(p) && (File.GetAttributes(p) & FileAttributes.ReparsePoint) != 0;
            Action end = () =>
            {
                foreach (var made in new[] { junction, textsLink })
                {
                    try { if (isLink(made)) Directory.Delete(made); }  // only the link, never what it points to
                    catch (Exception e) { check(false, "removing the junction " + made + ": " + e.Message); }
                }
                check(!Directory.Exists(junction) && !Directory.Exists(textsLink), "the junctions are removed");
                try { if (File.Exists(image)) File.Delete(image); }
                catch (Exception e) { check(false, "removing the copy of the game's code " + image + ": " + e.Message); }
                try { File.WriteAllText(Path.Combine(dir, "selftest.log"), (good ? "OK" : "FAILED") + Environment.NewLine + string.Join(Environment.NewLine, lines) + Environment.NewLine + Environment.NewLine + LogText()); }
                catch (Exception) { }
                Close();
            };
            Func<string> romfsState = () =>  // the game files' count, size and newest change, so any write would show
            {
                long n = 0, bytes = 0, newest = 0;
                foreach (var src in new[] { romfsSrc, textsSrc })
                    if (src != null)
                        foreach (var f in new DirectoryInfo(src).EnumerateFiles("*", SearchOption.AllDirectories))
                        {
                            n++;
                            bytes += f.Length;
                            newest = Math.Max(newest, f.LastWriteTimeUtc.Ticks);
                        }
                return n + " files, " + bytes + " bytes, newest " + new DateTime(newest, DateTimeKind.Utc).ToString("u");
            };
            Func<string, string, bool> link = (at, to) =>
            {
                using (var mk = Process.Start(new ProcessStartInfo("cmd.exe", "/c mklink /J " + Q(at) + " " + Q(to)) { UseShellExecute = false, CreateNoWindow = true }))
                    mk.WaitForExit();
                return isLink(at);
            };
            try
            {
                if (settingsFile != null) LoadSettingsFile(settingsFile, true);
                romfsSrc = Path.GetFullPath(romfsSrc).TrimEnd('\\');
                if (!Directory.Exists(Path.Combine(romfsSrc, "Pack")))
                {
                    check(false, "no game files in " + romfsSrc);
                    end();
                    return;
                }
                if (Directory.Exists(home))
                {
                    check(false, home + " is there already: the test starts from a folder without it");
                    end();
                    return;
                }
                Directory.CreateDirectory(Path.Combine(game, "bin"));
                check(link(junction, romfsSrc) && Directory.Exists(Path.Combine(junction, "Pack")), "the scratch game's romfs is a junction to " + romfsSrc);
                string texts = Path.Combine(Path.GetDirectoryName(romfsSrc), "texts");
                if (Directory.Exists(texts) && link(textsLink, texts)) textsSrc = texts;
                check(textsSrc != null, "its texts (Longshot's own text copies) is a junction to " + texts);
                // A seed that changes the game's code checks its patches against the code Longshot built, image.bin
                // beside the romfs. A copy (not a link: a file link needs admin rights), removed at the end.
                string imageSrc = Path.Combine(Path.GetDirectoryName(romfsSrc), "image.bin");
                if (File.Exists(imageSrc)) File.Copy(imageSrc, image);
                check(File.Exists(image), "its code (image.bin) is a copy of " + imageSrc);
                var js = new JavaScriptSerializer();
                Func<string, string, string, bool, Dictionary<string, object>> build = (folder, version, channel, def) => new Dictionary<string, object>
                    { { "id", version }, { "name", version }, { "folder", folder }, { "version", version }, { "channel", channel }, { "default", def } };
                File.WriteAllText(Path.Combine(home, "builds.json"), js.Serialize(new Dictionary<string, object> { { "format", 1 }, { "home", home }, { "builds", new List<object> {
                    build(Path.Combine(home, "builds", "stable", "v3.0.0"), "v3.0.0", "stable", false), build(game, "v3.1.0", "stable", true) } } }));
                string before = romfsState();

                // finding the game
                check(LongshotGame.Migrated(stale) == home, "a gone game folder (builds\\rc) under a launcher folder moves to the launcher folder");
                check(LongshotGame.Migrated(game) == null && LongshotGame.Migrated(home) == null, "a game folder or a launcher folder stays as it is");
                var g = LongshotGame.Find(home);
                check(g.Folder == game && g.Default && g.Version == "v3.1.0" && g.Home == home, "the launcher folder: its default build, " + g.Folder + " (" + g.Version + ")");
                g = LongshotGame.Find(game);
                check(g.Folder == game && g.Picked && g.Home == home, "a game folder: itself, with the launcher folder above it");
                check(LongshotGame.Find(junction).Folder == game, "a game's romfs folder: its game folder");
                check(LongshotGame.Find(stale).Folder == game, "a gone game folder: the launcher's default build");
                check(LongshotGame.Find(dir).Folder == "", "a folder with no game and no launcher folder above: none");
                // A second launcher folder of tiny fakes (empty romfs\Pack). With no default we get the newest stable
                // build, and a moved portable launcher folder (builds.json's paths point elsewhere) finds its builds
                // where it is now.
                string home2 = Path.Combine(dir, "LongshotHome2");
                foreach (var v in new[] { @"stable\v1.0.0", @"stable\v1.10.0", @"stable\v1.9.0", @"beta\v2.0.0" })
                    Directory.CreateDirectory(Path.Combine(home2, "builds", v, "romfs", "Pack"));
                string elsewhere = @"Z:\Moved\LongshotLauncher-data";
                File.WriteAllText(Path.Combine(home2, "builds.json"), js.Serialize(new Dictionary<string, object> { { "home", elsewhere }, { "builds", new List<object> {
                    build(elsewhere + @"\builds\stable\v1.0.0", "v1.0.0", "stable", false), build(elsewhere + @"\builds\stable\v1.10.0", "v1.10.0", "stable", false),
                    build(elsewhere + @"\builds\stable\v1.9.0", "v1.9.0", "stable", false), build(elsewhere + @"\builds\beta\v2.0.0", "v2.0.0", "beta", false) } } }));
                g = LongshotGame.Find(home2);
                check(g.Folder == Path.Combine(home2, "builds", "stable", "v1.10.0") && !g.Default, "no default build: the newest stable one (v1.10.0 over v1.9.0 and beta v2.0.0), in the moved launcher folder: " + g.Folder);
                File.WriteAllText(Path.Combine(home2, "builds.json"), "not json");
                g = LongshotGame.Find(home2);
                check(g.Folder == Path.Combine(home2, "builds", "stable", "v1.10.0"), "an unreadable builds.json: the newest stable build folder under builds: " + g.Folder);
                Directory.Delete(home2, true);  // only tiny fakes, no junction in it

                // the seed, as a mod
                Directory.CreateDirectory(Path.Combine(home, "user"));
                File.WriteAllText(Path.Combine(home, "user", "mods.json"), "{\n  \"mods\": [\n    { \"id\": \"" + LongshotGame.ModName + "\", \"enabled\": false }\n  ]\n}\n");
                left.Targets.Pick("longshot");
                left.PathBox.Text = stale;
                check(left.RomfsTitle.Contains(@"builds\stable\v3.1.0") && left.RomfsTitle.Contains("default"), "the note under the box names the build: " + left.RomfsTitle);
                left.Seed.Text = seed;
                Run(null, ok =>
                {
                    check(ok, "Make the seed: made, and installed as a Longshot mod");
                    check(Clean(left.PathBox.Text) == home, "the gone builds\\rc in the box became the launcher folder: " + left.PathBox.Text);
                    check(LogText().Contains("Longshot Launcher 1.2.0 keeps each version"), "the log says why the folder changed");
                    check(LogText().Contains("switched off (" + Path.Combine(home, "user", "mods.json")), "the log notices the mod switched off on Longshot's Mods tab");
                    string list = Path.Combine(mod, "randomizer_files.txt"), record = Path.Combine(mod, "rando-of-time.json");
                    check(File.Exists(record) && File.Exists(list) && File.Exists(Path.Combine(mod, "seed.txt")), "the mod folder has its record, file list and seed.txt: " + mod);
                    var rels = File.Exists(list) ? File.ReadAllLines(list).Where(r => r.Trim() != "").ToList() : new List<string>();
                    int present = rels.Count(r => File.Exists(Long(Path.Combine(mod, "romfs", r))));
                    check(rels.Count > 0 && present == rels.Count, present + " of the " + rels.Count + " listed files are in the mod's romfs");
                    check(InstalledSeed(record) == seed, "the mod's record names seed " + seed);
                    // The release ships no game text (no data\longshot_pc_text.json), so the PC wording is
                    // worked out from the game. The mod's text then differs from the patch's where Longshot
                    // rewords things (the microphone help line).
                    string usen = Path.Combine("Mals", "USen.Product.110.sarc.zs"), patchText = Path.Combine(root, "out", "seed_" + seed, "patch", usen);
                    bool shipsPc = File.Exists(Path.Combine(root, "data", "longshot_pc_text.json"));
                    check(File.Exists(patchText) && File.Exists(Path.Combine(mod, "romfs", usen))
                          && !File.ReadAllBytes(patchText).SequenceEqual(File.ReadAllBytes(Path.Combine(mod, "romfs", usen))),
                          "the mod's English text carries Longshot's PC wording (" + (shipsPc ? "from data\\longshot_pc_text.json" : "worked out from the game") + ")");
                    check(!File.Exists(Path.Combine(game, "rando-of-time", "installed.json")), "no install into the game files (installed.json)");
                    check(romfsState() == before, "the game files (romfs) are unchanged: " + before);
                    var status = new Thread(() =>
                    {
                        Step("Test: the mod's status", "tools/install.py mod-status " + Q(junction));
                        // its first line; a seed with code patches or its patch folder still there gets more after it
                        string said = LogText().Split('\n').Select(l => l.Trim()).LastOrDefault(l => l.StartsWith("installed as a mod:")) ?? lastStepLine ?? "";
                        SafeInvoke(() =>
                        {
                            check(said.StartsWith("installed as a mod:") && said.Contains(" files, complete") && !said.Contains("CHANGED"), "mod-status: " + said);
                            var plan = PlanRestore("longshot", home);
                            check(plan.HasMod && !plan.OldInstall && plan.Message.Contains(mod) && plan.Message.Contains(seed), "the restore question names the seed and its mod folder");
                            Restore(false, ok2 =>
                            {
                                check(ok2, "Restore the original game: done");
                                check(!Directory.Exists(mod), "the mod folder is gone");
                                check(romfsState() == before, "the game files (romfs) are still unchanged");
                                var after = PlanRestore("longshot", home);
                                check(after.Nothing != null, "afterwards there's nothing to restore");
                                end();
                            });
                        });
                    }) { IsBackground = true };
                    status.Start();
                });
            }
            catch (Exception e)
            {
                check(false, "error: " + e.Message);
                end();
            }
        }

        static string Clean(string p)
        {
            p = (p ?? "").Trim().Trim('"');
            string t = p.TrimEnd('\\', '/');
            return t.Length == 2 && t[1] == ':' ? t + "\\" : t;  // a drive root ("F:\", an SD card) keeps its backslash
        }

        // The game files the patch is built from. Longshot keeps them extracted (<game folder>\romfs, LongshotGame).
        // Rekarina reads the dump in place, so it uses the romfs box or Longshot's copy, and so do consoles and
        // emulators.
        string FindRomfs(string target, string dest)
        {
            string box = Clean(left.RomfsBox.Text);
            if (target == "longshot") return LongshotGame.Find(dest).Romfs;
            if (box != "") return box;
            string ls = LongshotGame.Find(Clean(cfg.LongshotDir) != "" ? Clean(cfg.LongshotDir) : LongshotGame.Hint()).Romfs;
            return ls != "" && Directory.Exists(ls) ? ls : "";
        }

        static string NoLongshotGame(string dest)
        {
            string why = dest == "" ? null : LongshotGame.Find(dest).Why;
            if (why != null) return why + ".";
            return (dest == "" ? "Longshot's game isn't set" : "There's no Longshot game in " + dest)
                 + ": under \"Where the seed goes\", pick Longshot's launcher folder (the one with library.json, or builds.json before Longshot 4.0) or a game folder (the one with romfs and bin).";
        }

        // Where a game copy's original files and the install record live. For Longshot that's next to the game, so a
        // new copy of the randomizer finds what an older one installed. Otherwise it's per game copy. An older setup
        // that installed from the randomizer's own folder (original\ + installed.json there) keeps using it.
        // Longshot's store from before the rename (remake-rando next to the game) is used as it is when there's no
        // new one yet.
        string OriginalStore(string target, string romfs)
        {
            if (File.Exists(Path.Combine(root, "installed.json")) && Directory.Exists(Path.Combine(root, "original"))) return null;
            string full = Path.GetFullPath(romfs);
            if (target == "longshot")
            {
                string game = Path.GetDirectoryName(full.TrimEnd('\\'));
                // Longshot 4.0: our unpacked game files are <launcher folder>\rando-of-time\romfs, the store beside them
                if (string.Equals(Path.GetFileName(game), LongshotGame.Unpacked, StringComparison.OrdinalIgnoreCase)) return Path.Combine(game, "original");
                return NewOrOld(Path.Combine(game, "rando-of-time", "original"), Path.Combine(game, "remake-rando", "original"));
            }
            uint h = 2166136261;  // FNV-1a of the folder's path, one store per game copy
            foreach (char c in full.ToLowerInvariant())
            {
                h ^= c;
                h *= 16777619;
            }
            return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "RemakeRandomizer",
                                "originals", h.ToString("x8"), "original");
        }

        static string NewOrOld(string now, string old) { return !Directory.Exists(now) && Directory.Exists(old) ? old : now; }

        // Longshot 4.0: our copy of the game files the tools read (about 330 MB of the game's 24 GB), unpacked from the
        // .nup the first time and again after a game update (tools/longshot_game.py export). Instant when it's there.
        bool Unpacked(LongshotGame game)
        {
            if (Step("Getting the game files ready (the first time only, about 330 MB)", "tools/longshot_game.py export " + Q(game.Home)) == 0
                && Directory.Exists(Path.Combine(game.Romfs, "Pack"))) return true;
            Log("Couldn't unpack the game files from Longshot's game (see above).");
            return false;
        }

        // The files the release doesn't ship (the game's text, the tracker's check list) are built from the player's game
        // the first time (tools/release/first_run.py).
        bool FirstRunReady(string romfs)
        {
            var need = new[] { @"data\rando\hints_messages.json", @"data\rando\hints_extra.json", @"data\rando\extras_hints.json",
                               @"data\rando\prize_text.json", @"tracker\research\checks_proto.json" };
            if (need.All(n => File.Exists(Path.Combine(root, n))) && !Stale()) return true;
            if (Step("Preparing the randomizer from your game's files (only this once)", "tools/release/first_run.py " + Q(romfs), "first_run") == 0) return true;
            Log("The randomizer couldn't read what it needs from your game files (see above).");
            return false;
        }

        // A file built from the game is older than what it's made from (an updated randomizer folder), so
        // first_run.py builds it again. Same list as first_run.py's INPUTS.
        static readonly Dictionary<string, string[]> MadeFrom = new Dictionary<string, string[]> {
            { @"tracker\research\checks_proto.json", new[] { @"tracker\research\build_checks.py", @"tracker\research\mapinfo.py",
                                                              @"data\rando\drop_map.json" } },
            { @"data\rando\hints_messages.json", new[] { @"tools\rando\parity\_hints_extract.py",
                                                         @"data\rando\hints_targets.json" } },
            { @"data\rando\hints_extra.json", new[] { @"tools\rando\parity\_hints_extra.py" } },
            { @"data\rando\extras_hints.json", new[] { @"tools\rando\parity\_extras_hints_build.py" } },
            { @"data\rando\prize_text.json", new[] { @"tools\rando\parity\_prize_text.py" } } };

        bool Stale()
        {
            try
            {
                foreach (var kv in MadeFrom)
                {
                    var made = new FileInfo(Path.Combine(root, kv.Key));
                    if (!made.Exists) return true;
                    foreach (var rel in kv.Value)
                    {
                        var f = new FileInfo(Path.Combine(root, rel));
                        if (f.Exists && f.LastWriteTimeUtc > made.LastWriteTimeUtc) return true;
                    }
                }
            }
            catch (Exception) { }
            return false;
        }

        void Fail(string why, Action<bool> finish)
        {
            Log(why);
            SetStatus(why, Pal.Red);
            finish(false);
        }

        void Run() { Run(null, null); }

        void Run(string forceTarget, Action<bool> done)
        {
            if (worker != null && worker.IsAlive) return;
            view.Commit();
            SaveTarget();
            if (!testing)
            {
                cfg.Save();
                SaveLastSettings();
            }
            Action<bool> finish = ok => { if (done != null) done(ok); };
            string seed = left.Seed.Text.Trim();
            if (!SeedOk(seed))
            {
                Fail("A seed is up to 32 letters, digits, - or _ (the dice makes a new one).", finish);
                return;
            }
            string target = forceTarget ?? cfg.Target, dest = Clean(left.PathBox.Text);
            string moved = target == "longshot" ? LongshotGame.Migrated(dest) : null;
            if (moved != null)  // a Longshot folder typed or kept from before the launcher moved its game
            {
                Log(LongshotMovedNote(dest, moved));
                left.PathBox.Text = moved;
                dest = moved;
                SaveTarget();
                if (!testing) cfg.Save();
            }
            string romfs = FindRomfs(target, dest);
            // Longshot 4.0 keeps its game files packed: our copy of the ones the tools read is unpacked in the run
            var lsGame = target == "longshot" ? LongshotGame.Find(dest) : null;
            bool unpack = lsGame != null && lsGame.Four;
            if (!unpack && (romfs == "" || !Directory.Exists(romfs) || !Directory.Exists(Path.Combine(romfs, "Pack"))))
            {
                Fail(target == "longshot" ? NoLongshotGame(dest)
                     : "No game files" + (romfs != "" ? " at '" + romfs + "'" : "") + ": under \"Game files\", pick a dumped romfs folder (the one with Pack, Event, System ... inside).", finish);
                FocusSetup();
                return;
            }
            if (dest == "")
            {
                Fail("Pick the folder the seed goes to (Game & output).", finish);
                FocusSetup();
                return;
            }
            if (target == "rekarina" && !File.Exists(Path.Combine(dest, "Rekarina.exe")))
            {
                Fail("There's no Rekarina.exe in " + dest + ": pick Rekarina's game folder (the one with Rekarina.exe).", finish);
                FocusSetup();
                return;
            }
            if (!testing)
                foreach (var w in warnings)
                {
                    string text = w.For(c => AllHold(c, byName, o => o.Off));
                    if (text == null) continue;
                    if (AskDialog.Confirm(this, w.Heading, text, w.Ok, ForceDpi))
                    {
                        Log("Heads up: " + text);
                        continue;
                    }
                    SetStatus("Nothing made: change the settings or press \"Make the seed\" again.", Pal.TextDim);
                    finish(false);
                    return;
                }
            // Longshot 4.0: a seed an older version put in one of the player's profiles. Keep it there, or take it out
            // once the new one is in (tools/install.py mod-install --take-out-old)
            var older = unpack ? lsGame.OlderSeeds() : new List<LongshotGame.OlderSeed>();
            bool takeOutOlder = false;
            if (older.Count > 0)
            {
                if (testing) takeOutOlder = TestTakeOutOlder;
                else using (var d = OlderDialog(older)) takeOutOlder = d.ShowDialog(this) == DialogResult.OK;
                string named = And(older.Select(s => (s.Seed != null ? "seed " + s.Seed : "a seed") + " in your " + s.ProfileName + " profile").ToList());
                Log(takeOutOlder ? "Older seed: " + named + ". You said take it out, so it comes out once the new seed is in."
                                 : "Older seed: " + named + ". You said keep it, so you can finish it there. \"Restore the original game\" takes it out later.");
            }
            stepRomfs = romfs;
            stepOriginal = OriginalStore(target, romfs);
            string final = Path.Combine(root, "out", "seed_" + seed), outDir = final + ".new";
            string settingsPath = Path.Combine(root, "out", "seed_" + seed + "_settings.json");
            try
            {
                Directory.CreateDirectory(Path.Combine(root, "out"));
                File.WriteAllText(settingsPath, SettingsJson());
            }
            catch (Exception e)
            {
                Fail("Can't write in " + Path.Combine(root, "out") + " (" + e.Message + "). Move the randomizer's folder somewhere you can write, such as Documents.", finish);
                return;
            }
            logPanel.SetBusy(true);
            SetStatus("Making seed " + seed + "...", Pal.TextDim);
            runProgress = new RunProgress(RunProgress.Plan(target), cfg.StepSeconds);
            shownProgress = 0; progressFrame = 0; doneFrames = 0; runFinished = runOk = false;
            progressTimer.Start();
            worker = new Thread(() =>
            {
                bool ok = false;
                string patch = Path.Combine(outDir, "patch"), plan = Path.Combine(outDir, "plan.json");
                string result = null, status = null;  // status has the status line's shorter words when it worked
                try
                {
                    if (Directory.Exists(Long(outDir))) Directory.Delete(Long(outDir), true);  // deep patch paths
                    if (unpack && !Unpacked(lsGame))
                    {
                        result = "The randomizer couldn't unpack the game files it reads from Longshot's game (see the log).";
                        return;
                    }
                    if (!FirstRunReady(romfs))
                    {
                        result = "The randomizer couldn't read your game files (see the log).";
                        return;
                    }
                    if (Step("Making seed " + seed, "tools/rando/generate.py " + Q(outDir) + " --seed " + Q(seed) + " --settings " + Q(settingsPath), "generate") != 0)
                    {
                        result = "The seed couldn't be made (see the log).";
                        Log(result);
                        return;
                    }
                    if (Step("Building the patch", "tools/make_patch.py " + Q(romfs) + " " + Q(patch) + " " + Q(plan), "patch") != 0)
                    {
                        result = "The patch couldn't be built (see the log).";
                        Log(result);
                        return;
                    }
                    // make_patch already writes the cosmetics (same _cosmetics_apply.build, same bytes), so we
                    // don't write them a second time here. The check reads them back from the patch, beside the
                    // patch check: both only read.
                    StartSide("Checking the cosmetics", "tools/rando/parity/_cosmetics_apply.py " + Q(romfs) + " " + Q(patch) + " " + Q(plan) + " --check");
                    int patchCheck = Step("Checking the patch", "tools/rando/in_game_check.py " + Q(outDir) + " " + Q(romfs), "check");
                    int cosmetics = EndSide();
                    if (patchCheck != 0)
                    {
                        result = "The check found problems: this seed isn't safe to play. Try another seed, and report it.";
                        Log(result);
                        return;
                    }
                    if (cosmetics != 0)
                    {
                        result = "The cosmetics check failed (see the log).";
                        Log(result);
                        return;
                    }
                    if (!File.Exists(Path.Combine(outDir, "tracker.json")))
                        Log("Note: this seed's tracker file wasn't written (see above), so the tracker can't show its checks.");
                    // only now does the new seed replace an older one of the same number (its spoiler, its tracker file)
                    if (Directory.Exists(Long(final))) Directory.Delete(Long(final), true);
                    Directory.Move(Long(outDir), Long(final));
                    outDir = final;
                    patch = Path.Combine(final, "patch");
                    lastOut = final;
                    if (target == "longshot")
                    {
                        // Longshot 3.1.0 loads mods from <game folder>\mods\<name>\romfs, so the seed goes there
                        // and the game's own files stay untouched (tools/install.py mod-install). A seed put in them
                        // the old way comes out first.
                        if (Running(target))
                        { result = "Longshot is running: close the game, then press \"Make the seed\" again."; Log(result); return; }
                        var game = LongshotGame.Find(dest);
                        if (Step("Installing the seed as a Longshot mod", "tools/install.py mod-install " + Q(romfs) + " " + Q(patch) + (takeOutOlder ? " --take-out-old" : ""), "install") != 0)
                        { result = "The seed couldn't be installed: " + (string.IsNullOrEmpty(lastStepLine) ? "see the log." : lastStepLine); Log(result); return; }
                        if (game.Four) game = LongshotGame.Find(dest);  // the first install on 4.0 makes our own profile
                        try { File.WriteAllText(Path.Combine(game.ModDir, "seed.txt"), "Seed " + seed + Environment.NewLine + "Made " + DateTime.Now.ToString("yyyy-MM-dd HH:mm") + Environment.NewLine + "Files: " + final + Environment.NewLine); }
                        catch (Exception) { }
                        result = "Done: seed " + seed + " is installed as a Longshot mod, in " + game.ModDir + ". Longshot's own game files are untouched. "
                               + (game.Four ? "Pick the " + game.ProfileName + " profile in Longshot's launcher, press Play and begin a NEW file (" + OthersPlay(game.OlderSeeds()) + "). Its Mods list"
                                            : "Start the game from Longshot and begin a NEW file. Longshot's Mods tab (F1 in game)") + " lists the seed; "
                               + "\"Restore the original game\" takes it out.";
                        Log(result);
                        status = game.Four ? "Done: seed " + seed + " is in the " + game.ProfileName + " profile. Begin a NEW file there."
                                           : "Done: seed " + seed + " is a Longshot mod. Begin a NEW file.";
                        if (game.Four && CodePatches(final).Count > 0)
                        {
                            // Longshot 4.0 builds the code in when you press Play, once you've allowed that code
                            // (tools/install.py says whether you already have)
                            var own = LongshotGame.CodeMods4.Where(c => Directory.Exists(Path.Combine(game.Profile, "mods", c[1]))).Select(c => c[2]).ToList();
                            bool switches = File.Exists(Path.Combine(game.ModDir, "main.js"));  // the map switches, the seed's own settings
                            Log("This seed also changes the game's code. If Longshot asks you to allow the seed's mods when you press Play (their code"
                                + (switches ? ", and the memory access the seed's map switches use" : "") + "), say yes to each one: "
                                + "until you do, Longshot leaves that one out of the game."
                                + (own.Count > 0 ? " " + string.Join(" and ", own) + (own.Count > 1 ? " are mods" : " is a mod") + " of their own in its Mods list, "
                                                   + "so you can switch them off there to play without them (from the next start)." : ""));
                            status = "Done: seed " + seed + " is in the " + game.ProfileName + " profile. Press Play (allow its mods if Longshot asks), then begin a NEW file.";
                        }
                        else if (CodePatches(final).Count > 0)
                        {
                            // Longshot compiles the game's code ahead of time, so a code patch only gets in when
                            // the game is built again (its Builder applies the mod's exefs patches then)
                            Log("This seed also changes the game's code (its exefs folder): build the game again in the Longshot launcher before you play, "
                                + "or that part isn't in the game. Longshot's Mods tab (F1 in game) says whether it is.");
                            status = "Done: seed " + seed + " is a Longshot mod. Build the game again in Longshot, then begin a NEW file.";
                        }
                        string off = game.SwitchedOff();
                        if (off != null && game.Four)
                        {
                            Log("Note: Longshot's Mods list has the randomizer's mod switched off (" + off + "). Switch it on there, or the game starts without the seed.");
                            status = "Done, but Longshot has the seed's mod switched off: switch it on in its Mods list.";
                        }
                        else if (off != null)
                        {
                            Log("Note: Longshot's Mods tab has the randomizer's mod switched off (" + off + "). Switch it on there (F1 in game), or the game starts without the seed.");
                            status = "Done, but Longshot has the seed's mod switched off: switch it on in its Mods tab (F1).";
                        }
                    }
                    else
                    {
                        if (target == "rekarina" && Process.GetProcessesByName("Rekarina").Length > 0)
                        { result = "Rekarina is running: close it, then press \"Make the seed\" again."; Log(result); return; }
                        string modRoot;
                        if (target == "rekarina")
                        {
                            // Rekarina's fast text (rekarina.ini fast_text) is an overlay of the message archives,
                            // and a mod's archives win over it, so we take the same pauses out of the seed's
                            // (rekarina_text.py).
                            if (Step("Matching Rekarina's text speed", "tools/release/rekarina_text.py " + Q(patch) + " " + Q(dest), "rekarina") != 0)
                            { result = "Couldn't match Rekarina's fast text (see the log)."; Log(result); return; }
                            if (runProgress != null) runProgress.Start("export");
                            modRoot = ModRoot(target, dest, AppId);
                            ReplaceMod(modRoot, Files(patch, false)[AppId], false);
                        }
                        else
                        {
                            if (runProgress != null) runProgress.Start("export");
                            modRoot = ExportLayered(target, dest, patch);
                        }
                        File.WriteAllText(Path.Combine(modRoot, "seed.txt"), "Seed " + seed + Environment.NewLine + "Made " + DateTime.Now.ToString("yyyy-MM-dd HH:mm") + Environment.NewLine + "Files: " + final + Environment.NewLine);
                        int code = PlaceCodePatches(target, dest, modRoot, final);
                        PlaceCheats(modRoot, final);
                        if (runProgress != null) runProgress.End("export", true);
                        result = "Done: the mod is in " + modRoot + " (it replaces the previous seed). Begin a NEW file.";
                        if (code > 0)
                            result += target == "rekarina" ? " It also changes the game's code: Rekarina rebuilds the game by itself at its next start."
                                    : " It also changes the game's code, in " + CodePatchDir(target, dest, modRoot) + ".";
                        Log(result);
                        // the status line is one line, so it names the place in short and the full path is in the log
                        status = "Done: seed " + seed + (target == "sdcard" ? " is on the SD card" : target == "rekarina" ? " is in Rekarina's mods folder"
                                 : " is in the emulator's mod folder") + ". Begin a NEW file.";
                    }
                    ok = true;
                }
                catch (Exception e)
                {
                    result = "Error: " + e.Message;
                    Log(result);
                }
                finally
                {
                    try
                    {
                        string where = Directory.Exists(Long(outDir)) ? outDir : final;
                        if (Directory.Exists(Long(where))) File.WriteAllText(Path.Combine(where, "app.log"), LogText());
                    }
                    catch (Exception) { }
                    string r = ok && status != null ? status : result;
                    bool k = ok;
                    SafeInvoke(() =>
                    {
                        logPanel.SetBusy(false);
                        SetStatus(r ?? (k ? "Done" : "Stopped"), k ? Pal.Green : Pal.Red);
                        if (k && runProgress != null)  // each step's time, next run's weights (half old, half new)
                        {
                            foreach (var kv in runProgress.Took)
                            {
                                double old;
                                cfg.StepSeconds[kv.Key] = cfg.StepSeconds.TryGetValue(kv.Key, out old) && old > 0 ? (old + kv.Value) / 2 : kv.Value;
                            }
                            if (!testing) cfg.Save();
                        }
                        runFinished = true; runOk = k;
                        
                        finish(k);
                    });
                }
            }) { IsBackground = true };
            worker.Start();
        }

        // Paths past Windows' old 260-character limit (a deep mod folder) work with the \\?\ form.
        static string Long(string p)
        {
            p = Path.GetFullPath(p);
            return p.StartsWith(@"\\?\") ? p : (p.StartsWith(@"\\") ? @"\\?\UNC\" + p.Substring(2) : @"\\?\" + p);
        }

        // LayeredFS (a Switch console's SD card, an emulator's mod folders). Longshot's romfs holds the game and its
        // add-on content (the Master Quest DLC) together, with the DLC's files under AoC1/ (add-on content index 1).
        // On a Switch they belong to the DLC's own title, which is the application id + 0x1000 + the index
        // (0400486024DEC000 -> 0400486024DED001, see tools/release/layeredfs.py). Every other file is the game's.
        const string AppId = "0400486024DEC000", ModName = "Rando of Time";
        static readonly string[] NotGameFiles = { "patch_report.json", "rekarina_fast_text.txt" };

        static string AocTitle(int index)
        {
            ulong app = Convert.ToUInt64(AppId, 16);
            return ((app & ~0xFFFUL) + 0x1000UL + (ulong)index).ToString("X16");
        }

        // {title: [(source file, path inside that title's romfs)]}. With `split` false, AoC1/ stays a folder of the
        // game's romfs, since Rekarina reads the dump the way Longshot extracts it.
        static Dictionary<string, List<KeyValuePair<string, string>>> Files(string patch, bool split)
        {
            var by = new Dictionary<string, List<KeyValuePair<string, string>>> { { AppId, new List<KeyValuePair<string, string>>() } };
            string root = Long(Path.GetFullPath(patch));
            foreach (var f in Directory.GetFiles(root, "*", SearchOption.AllDirectories))
            {
                string rel = f.Substring(root.Length).TrimStart(Path.DirectorySeparatorChar);
                if (NotGameFiles.Contains(rel)) continue;
                string title = AppId, inner = rel;
                int cut = rel.IndexOf(Path.DirectorySeparatorChar);
                int n;
                if (split && cut > 3 && rel.StartsWith("AoC") && int.TryParse(rel.Substring(3, cut - 3), out n))
                {
                    title = AocTitle(n);
                    inner = rel.Substring(cut + 1);
                }
                if (!by.ContainsKey(title)) by[title] = new List<KeyValuePair<string, string>>();
                by[title].Add(new KeyValuePair<string, string>(f, inner));
            }
            return by;
        }

        // Exports the seed as a LayeredFS mod, the game's files in its title's folder and the DLC's in the DLC
        // title's, and returns the game's mod folder. A title with no files this time still loses the previous
        // seed's (its manifest).
        string ExportLayered(string target, string dest, string patch)
        {
            var by = Files(patch, true);
            if (!by.ContainsKey(AocTitle(1))) by[AocTitle(1)] = new List<KeyValuePair<string, string>>();
            string gameRoot = null;
            foreach (var kv in by)
            {
                string modRoot = ModRoot(target, dest, kv.Key);
                if (kv.Key == AppId) gameRoot = modRoot;
                if (kv.Value.Count == 0 && !File.Exists(Path.Combine(modRoot, "randomizer_files.txt"))) continue;
                ReplaceMod(modRoot, kv.Value, target == "sdcard");
                if (kv.Key != AppId && kv.Value.Count > 0) Log(kv.Value.Count + " Master Quest (DLC) files went to " + modRoot + ".");
            }
            return gameRoot;
        }

        // Where a target keeps the seed's files for a title (the game's, AppId, or the Master Quest DLC's). That's
        // Rekarina's mods folder (just one, with AoC1\ inside), the SD card's atmosphere\contents\<title>, or an
        // emulator's mod folder for the game with the DLC's next to it (<mods>\<DLC title>\Rando of Time).
        static string ModRoot(string target, string dest, string title)
        {
            if (target == "rekarina") return Path.Combine(dest, "mods", ModName);
            if (target == "sdcard") return Path.Combine(dest, "atmosphere", "contents", title);
            return title == AppId ? Path.Combine(dest, ModName)
                 : Path.Combine(Path.GetDirectoryName(dest.TrimEnd(Path.DirectorySeparatorChar)) ?? dest, title, ModName);
        }

        // A seed's code patches: make_patch writes them to <seed>\exefs beside the patch (romfs) folder, IPSwitch
        // .pchtxt files for the game's code (tools/rando/parity/_extras_wheel.py). Longshot gets them through
        // tools/install.py mod-install and applies them when the game is built again. Rekarina and the emulators read
        // a mod's exefs folder as it is. Atmosphere only reads IPS files, one per build id, in
        // atmosphere\exefs_patches\<name>, so for the SD card each one is turned into that.
        static List<string> CodePatches(string seedDir)
        {
            string d = Path.Combine(seedDir, "exefs");
            if (!Directory.Exists(d)) return new List<string>();
            return Directory.GetFiles(d, "rando_of_time*.pchtxt").OrderBy(f => f, StringComparer.OrdinalIgnoreCase).ToList();
        }

        static string CodePatchDir(string target, string dest, string modRoot)
        {
            return target == "sdcard" ? Path.Combine(dest, "atmosphere", "exefs_patches", ModName) : Path.Combine(modRoot, "exefs");
        }

        // Takes out the code patches a previous seed put there (ours only, by name), so a seed without one doesn't
        // keep the old one.
        static void RemoveCodePatches(string dir, bool ips)
        {
            if (!Directory.Exists(dir)) return;
            foreach (var f in Directory.GetFiles(dir, ips ? "*.ips" : "rando_of_time*.pchtxt")) File.Delete(f);
            RemoveIfEmpty(dir);
        }

        // (build id, IPS32 bytes) of a .pchtxt: its lines "OFFSET BYTES" between @enabled and @stop, offsets shifted
        // by "@flag offset_shift" (an IPS offset counts the NSO header, as Atmosphere and Longshot read them).
        static KeyValuePair<string, byte[]> PchtxtToIps(string text)
        {
            string bid = null;
            int shift = 0;
            bool on = false;
            var ips = new List<byte>(Encoding.ASCII.GetBytes("IPS32"));
            foreach (var raw in text.Split('\n'))
            {
                string line = raw.Split(new[] { "//" }, StringSplitOptions.None)[0].Trim();
                if (line == "") continue;
                if (line.StartsWith("@stop")) break;
                if (line.StartsWith("@nsobid-")) { bid = line.Substring(8).Trim(); continue; }
                if (line.StartsWith("@enabled")) { on = true; continue; }
                if (line.StartsWith("@disabled")) { on = false; continue; }
                if (line.StartsWith("@flag"))
                {
                    var f = line.Split((char[])null, StringSplitOptions.RemoveEmptyEntries);
                    if (f.Length >= 3 && f[1] == "offset_shift")
                        shift = f[2].StartsWith("0x") ? Convert.ToInt32(f[2].Substring(2), 16) : int.Parse(f[2]);
                    continue;
                }
                if (line.StartsWith("@") || !on) continue;
                var parts = line.Split((char[])null, StringSplitOptions.RemoveEmptyEntries);
                if (parts.Length != 2 || parts[1].Length % 2 != 0) throw new InvalidDataException("not a patch line: " + line);
                uint off = Convert.ToUInt32(parts[0], 16) + (uint)shift;
                var body = new byte[parts[1].Length / 2];
                for (int i = 0; i < body.Length; i++) body[i] = Convert.ToByte(parts[1].Substring(2 * i, 2), 16);
                for (int at = 0; at < body.Length; at += 0xFFFF)
                {
                    int n = Math.Min(0xFFFF, body.Length - at);
                    uint o = off + (uint)at;
                    ips.AddRange(new[] { (byte)(o >> 24), (byte)(o >> 16), (byte)(o >> 8), (byte)o, (byte)(n >> 8), (byte)n });
                    ips.AddRange(body.Skip(at).Take(n));
                }
            }
            if (bid == null) throw new InvalidDataException("no @nsobid line");
            ips.AddRange(Encoding.ASCII.GetBytes("EEOF"));
            return new KeyValuePair<string, byte[]>(bid.ToUpperInvariant().PadRight(64, '0'), ips.ToArray());
        }

        // Puts the seed's code patches where the target reads them (none: the previous seed's are taken out).
        int PlaceCodePatches(string target, string dest, string modRoot, string seedDir)
        {
            string dir = CodePatchDir(target, dest, modRoot);
            RemoveCodePatches(dir, target == "sdcard");
            var patches = CodePatches(seedDir);
            if (patches.Count == 0) return 0;
            Directory.CreateDirectory(dir);
            foreach (var p in patches)
            {
                if (target == "sdcard")
                {
                    var ips = PchtxtToIps(File.ReadAllText(p));
                    File.WriteAllBytes(Path.Combine(dir, ips.Key + ".ips"), ips.Value);
                }
                else File.Copy(p, Path.Combine(dir, Path.GetFileName(p)), true);
            }
            Log(patches.Count + " code patch(es) went to " + dir + ".");
            return patches.Count;
        }

        // The map switches (the map tracker's): make_patch writes a cheats file named by the game's build id to
        // <seed>\cheats. Longshot shows each cheat as a switch in its Insert menu (the Mods tab; tools/install.py puts
        // it in the mod), and so do the emulators' cheat lists and Atmosphere's cheat tools, from the mod's cheats
        // folder (on the SD card atmosphere\contents\<title>\cheats). A cheats file there that isn't ours stays as it is.
        const string CheatsHeading = "[Rando of Time: map tracker switches]";

        static bool OurCheats(string f)
        {
            try { return File.ReadLines(f).FirstOrDefault() == CheatsHeading; }
            catch (Exception) { return false; }
        }

        void PlaceCheats(string modRoot, string seedDir)
        {
            string dir = Path.Combine(modRoot, "cheats");
            if (Directory.Exists(dir))
                foreach (var f in Directory.GetFiles(dir, "*.txt")) if (OurCheats(f)) File.Delete(f);
            string src = Path.Combine(seedDir, "cheats");
            if (!Directory.Exists(src)) { RemoveIfEmpty(dir); return; }
            foreach (var f in Directory.GetFiles(src, "*.txt"))
            {
                string to = Path.Combine(dir, Path.GetFileName(f));
                if (File.Exists(to))
                {
                    Log("  kept      " + to + " (a cheats file that isn't ours): the map switches aren't there");
                    continue;
                }
                Directory.CreateDirectory(dir);
                File.Copy(f, to);
                Log("The map switches went to " + to + ".");
            }
        }

        // Puts this seed in a mod folder, removing the previous seed's files (randomizer_files.txt) first. A Switch
        // SD card's romfs folder is shared by every LayeredFS mod for the game, so other mods' files there stay.
        void ReplaceMod(string modRoot, List<KeyValuePair<string, string>> files, bool shared)
        {
            string romfsOut = Path.Combine(modRoot, "romfs"), list = Path.Combine(modRoot, "randomizer_files.txt");
            if (File.Exists(list))
            {
                foreach (var rel in File.ReadAllLines(list))
                {
                    string f = Long(Path.Combine(romfsOut, rel));
                    if (rel.Trim() != "" && File.Exists(f)) File.Delete(f);
                }
            }
            else if (!shared && Directory.Exists(Long(romfsOut))) Directory.Delete(Long(romfsOut), true);  // our own folder
            var written = new List<string>();
            foreach (var kv in files)
            {
                string dst = Long(Path.Combine(romfsOut, kv.Value));
                Directory.CreateDirectory(Path.GetDirectoryName(dst));
                File.Copy(kv.Key, dst, true);
                written.Add(kv.Value);
            }
            Directory.CreateDirectory(Long(modRoot));
            File.WriteAllLines(list, written);
            if (shared && Directory.Exists(Long(romfsOut)))
            {
                int others = Directory.GetFiles(Long(romfsOut), "*", SearchOption.AllDirectories).Length - written.Count;
                if (others > 0) Log(others + " files of other mods are in " + romfsOut + " too: a mod that changes the same game files can clash with the seed.");
            }
        }

        // The tracker's map art and icons come from the player's own game, since nothing of the game ships with
        // the randomizer. They're built once, the first time the tracker opens (tools/tracker/build_data.py assets).
        void OpenTracker()
        {
            string exe = Path.Combine(root ?? "", "tracker", "dist", "RandoOfTimeTracker.exe");
            if (!File.Exists(exe)) exe = Path.Combine(root ?? "", "RandoOfTimeTracker.exe");
            if (!File.Exists(exe))
            {
                Log("The tracker (RandoOfTimeTracker.exe) isn't next to the randomizer.");
                SetStatus("The tracker isn't next to the randomizer.", Pal.Red);
                return;
            }
            string maps = Path.Combine(Path.GetDirectoryName(exe), "data", "maps");
            if (!Directory.Exists(maps) || Directory.GetFiles(maps).Length < 20 || !File.Exists(Path.Combine(maps, "full.txt")))
            {
                if (worker != null && worker.IsAlive) return;
                SaveTarget();
                string romfs = FindRomfs(cfg.Target, Clean(left.PathBox.Text));
                if (romfs == "" || !Directory.Exists(Path.Combine(romfs, "Pack")))
                {
                    Log("The tracker builds its maps from your game files once: set where the seed goes (Longshot) or the game files (romfs) first.");
                    SetStatus("Set the game files first (Game & output): the tracker builds its maps from them once.", Pal.Red);
                    FocusSetup();
                    return;
                }
                left.Tracker.Enabled = false;
                logPanel.SetBusy(true);
                stepRomfs = romfs;
                worker = new Thread(() =>
                {
                    bool ok = false;
                    try
                    {
                        ok = Step("Building the tracker's maps from your game (about a minute, only this once)",
                                  "tools/tracker/build_data.py assets " + Q(romfs)) == 0;
                        // seeds made before the maps existed get their pins placed again on the drawn art
                        var seeds = SeedFolders();
                        if (ok && seeds.Count > 0)
                            Step("Placing the made seeds' checks on the new maps", "tools/tracker/build_data.py seed " + string.Join(" ", seeds.Select(Q).ToArray()));
                    }
                    catch (Exception e) { Log("Error: " + e.Message); }
                    SafeInvoke(() =>
                    {
                        left.Tracker.Enabled = true;
                        logPanel.SetBusy(false);
                        if (ok)
                        {
                            SetStatus("Tracker maps ready", Pal.Green);
                            OpenTrackerNow(exe);
                        }
                        else
                        {
                            Log("The tracker's maps couldn't be built (see above).");
                            SetStatus("The tracker's maps couldn't be built (see the log).", Pal.Red);
                        }
                    });
                }) { IsBackground = true };
                worker.Start();
                return;
            }
            OpenTrackerNow(exe);
        }

        // every made seed (out\seed_*) with what its tracker file is made from
        List<string> SeedFolders()
        {
            var list = new List<string>();
            try
            {
                string outDir = Path.Combine(root, "out");
                if (Directory.Exists(outDir))
                    foreach (var d in Directory.GetDirectories(outDir, "seed_*"))
                        if (!d.EndsWith(".new") && File.Exists(Path.Combine(d, "spoiler.json")) && File.Exists(Path.Combine(d, "plan.json")))
                            list.Add(d);
            }
            catch (Exception) { }
            return list;
        }

        void OpenTrackerNow(string exe)
        {
            string seedFile = lastOut != null ? Path.Combine(lastOut, "tracker.json") : NewestTrackerFile();
            var psi = new ProcessStartInfo(exe) { UseShellExecute = false, WorkingDirectory = Path.GetDirectoryName(exe) };
            var args = new List<string>();
            if (seedFile != null && File.Exists(seedFile)) args.Add(Q(seedFile));
            else Log("No tracker file for the last seed: the tracker opens without one.");
            // Where the chosen game keeps its saves (slot_NN\progress.sav below) and, for Longshot, its log (the live
            // map follows it). For a console or an emulator the player picks the save folder in the tracker.
            SaveTarget();
            string dest = Clean(left.PathBox.Text);
            var game = cfg.Target == "longshot" ? LongshotGame.Find(dest) : null;
            if (game != null && game.Folder != "")
            {
                // the saves are in the launcher folder (user\save) for every 3.x build and in the profile on 4.0; the
                // log is in the game folder (LongshotGame.SaveDir, LogFile)
                args.Add("--save " + Q(game.SaveDir));
                args.Add("--log " + Q(game.LogFile));
            }
            else if (cfg.Target == "rekarina" && dest != "")
            {
                args.Add("--save " + Q(Path.Combine(dest, "profile", "save")));
                args.Add("--log \"\"");
            }
            else
            {
                args.Add("--save \"\"");
                args.Add("--log \"\"");
            }
            psi.Arguments = string.Join(" ", args);
            try { Process.Start(psi); }
            catch (Exception e)
            {
                Log("Couldn't open the tracker: " + e.Message);
                SetStatus("Couldn't open the tracker: " + e.Message, Pal.Red);
                return;
            }
            Log("Tracker opened" + (seedFile != null ? " for " + seedFile : "") + ".");
            SetStatus("Tracker opened", Pal.TextDim);
        }

        // Restore
        // "Restore the original game" takes the seed out of where it went.
        // - Longshot 3.1.0 and later: the seed is a mod, <game folder>\mods\Rando of Time, and tools/install.py
        //   mod-remove deletes it (only a folder holding its record). A seed installed the old way, into the game
        //   files (installed.json next to the originals kept by the game, OriginalStore), is put back first with
        //   tools/install.py restore, like mod-install does.
        // - Rekarina, a console's SD card, an emulator: we delete the files the randomizer wrote there, as each mod
        //   folder's randomizer_files.txt lists them (ReplaceMod), so other mods' files stay.
        // It's refused while the game is running, same as installs. We ask first and say plainly what happened after.
        class RestorePlan
        {
            public string Error, Nothing;                          // can't / there's no seed to take out
            public string Heading, Message, OkText, DoneMessage;
            public string Romfs, Store, ModDir;                    // Longshot
            public LongshotGame Game;                              // Longshot
            public bool OldInstall, HasMod;                        // Longshot: a seed in the game files / its mod folder
            public readonly List<string> Mods = new List<string>(); // the others: mod folders with a file list
            public int Files;
        }

        static string Where(string target)
        {
            return target == "longshot" ? "Longshot" : target == "rekarina" ? "Rekarina" : target == "sdcard" ? "the Switch" : "the emulator";
        }

        // the seed an install record names (its patch: out\seed_<seed>\patch), or null
        static string InstalledSeed(string record)
        {
            try
            {
                var d = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(record));
                object patch;
                if (d == null || !d.TryGetValue("patch", out patch) || !(patch is string)) return null;
                string dir = Path.GetFileName(Path.GetDirectoryName(((string)patch).TrimEnd('\\', '/')));
                return dir != null && dir.StartsWith("seed_") ? dir.Substring(5) : null;
            }
            catch (Exception) { return null; }
        }

        RestorePlan PlanRestore(string target, string dest)
        {
            var plan = new RestorePlan();
            if (target == "longshot")
            {
                var game = LongshotGame.Find(dest);
                plan.Game = game;
                plan.Romfs = game.Romfs;
                if (game.Folder == "")
                {
                    plan.Error = NoLongshotGame(dest);
                    return plan;
                }
                plan.Store = OriginalStore(target, plan.Romfs);
                string store = plan.Store ?? Path.Combine(root, "original");
                string record = Path.Combine(Path.GetDirectoryName(store), "installed.json");
                plan.ModDir = game.InstalledModDir;
                plan.HasMod = File.Exists(LongshotGame.RecordIn(plan.ModDir)) || File.Exists(Path.Combine(plan.ModDir, "randomizer_files.txt"))
                              || (game.Four && Directory.Exists(game.ImportedCopy));  // 4.0: the launcher's copy of a 3.x seed
                if (game.Four && !File.Exists(LongshotGame.RecordIn(plan.ModDir)) && Directory.Exists(game.ImportedCopy)) plan.ModDir = game.ImportedCopy;
                var oldSeeds = game.OldSeeds();  // 4.0: seeds in the player's other profiles, from before our own profile
                if (!plan.HasMod && oldSeeds.Count > 0)
                {
                    plan.HasMod = true;
                    plan.ModDir = oldSeeds[0];
                    oldSeeds.RemoveAt(0);
                }
                plan.OldInstall = File.Exists(record) && File.Exists(Path.Combine(store, "SHA256SUMS.txt"));
                if (!plan.HasMod && !plan.OldInstall)
                {
                    plan.Nothing = "There's no seed of this randomizer in Longshot's game, " + (game.Four ? game.Short() + " (profile " + game.ProfileName + ")" : game.Folder)
                                 + ": no " + LongshotGame.ModName + " mod in its mods folder, and its own game files are as they came. Longshot already plays the vanilla game.";
                    return plan;
                }
                string seed = plan.HasMod ? InstalledSeed(LongshotGame.RecordIn(plan.ModDir)) : InstalledSeed(record);
                string old = plan.OldInstall ? InstalledSeed(record) : null;
                plan.Heading = "Remove the seed from Longshot?";
                plan.OkText = "Remove the seed";
                var msg = new StringBuilder();
                if (plan.HasMod)
                {
                    msg.Append((seed != null ? "Seed " + seed + " is" : "The seed is") + " a Longshot mod: its folder, " + plan.ModDir
                               + ", is deleted. The seed never changed Longshot's own game files, so they stay as they are, and so do other mods.");
                    var codeMods = game.CodeModDirs();
                    if (codeMods.Count > 0)
                        msg.Append("\n\nIts mods of their own come out with it: " + string.Join(", ", codeMods) + ".");
                    foreach (var o in oldSeeds)
                        msg.Append("\n\nAn older seed in another of your profiles comes out too: " + o + ".");
                    if (plan.OldInstall)
                        msg.Append("\n\nAn older seed" + (old != null && old != seed ? " (" + old + ")" : "") + " that this randomizer put into the game files "
                                   + "themselves comes out first: Longshot's original files go back in " + plan.Romfs + ".");
                }
                else
                    msg.Append((seed != null ? "Seed " + seed + " was" : "A seed was") + " put into Longshot's game files themselves, as the randomizer did "
                               + "before Longshot had mods: Longshot's original files go back in " + plan.Romfs + ", from the copies kept next to the game.");
                msg.Append("\n\nYour saves stay as they are. Afterwards Longshot plays the vanilla game, with no seed, until you make a new one.");
                if (plan.HasMod && game.Four && game.OurProfile)
                    msg.Append(" To play the game as it is only for a while, pick another profile in Longshot's launcher instead: the seed stays in " + game.ProfileName + ".");
                else if (plan.HasMod) msg.Append(" To play without the seed only for a while, switch it off on Longshot's Mods tab (F1 in game) instead.");
                plan.Message = msg.ToString();
                plan.DoneMessage = (plan.HasMod ? "The seed's mod folder is gone from " + Path.GetDirectoryName(plan.ModDir) + (plan.OldInstall ? ", and " : ". ") : "")
                                 + (plan.OldInstall ? "Longshot's original game files are back in " + plan.Romfs + (plan.HasMod ? " (an older seed had changed them). " : ". ")
                                                    : "Longshot's own game files were left untouched. ")
                                 + "Other mods are as they were: Longshot plays the vanilla game until you make a new seed.";
                return plan;
            }
            if (dest == "")
            {
                plan.Error = "Pick the folder the seed went to under \"Where the seed goes\" first.";
                return plan;
            }
            var titles = target == "rekarina" ? new[] { AppId } : new[] { AppId, AocTitle(1) };
            foreach (var title in titles)
            {
                string mod = ModRoot(target, dest, title), list = Path.Combine(mod, "randomizer_files.txt");
                if (!File.Exists(list)) continue;
                plan.Mods.Add(mod);
                string romfsOut = Path.Combine(mod, "romfs");
                plan.Files += File.ReadAllLines(list).Count(rel => rel.Trim() != "" && File.Exists(Long(Path.Combine(romfsOut, rel))));
            }
            string where = Where(target);
            if (plan.Mods.Count == 0)
            {
                plan.Nothing = "There's no seed of this randomizer in " + ModRoot(target, dest, AppId) + " (no randomizer_files.txt there): "
                             + where.Substring(0, 1).ToUpperInvariant() + where.Substring(1) + " already plays the game without it.";
                return plan;
            }
            // the folders under where the seed went, named from there since the paths are long (the place
            // is said once)
            string under = dest.TrimEnd('\\') + "\\";
            string folders = plan.Mods.All(m => m.StartsWith(under, StringComparison.OrdinalIgnoreCase))
                           ? dest + " (" + string.Join(" and ", plan.Mods.Select(m => m.Substring(under.Length))) + ")"
                           : string.Join(" and ", plan.Mods);
            plan.Heading = "Remove the seed from " + (target == "sdcard" ? "the SD card" : where) + "?";
            plan.Message = "The " + plan.Files + " files this randomizer put in " + folders + " are deleted, as the list it keeps there "
                         + "(randomizer_files.txt) names them. Other mods' files stay as they are.\n\nYour saves stay as they are. "
                         + "Afterwards " + where + " plays the vanilla game, with no seed, until you make a new one.";
            plan.OkText = "Remove the seed";
            plan.DoneMessage = "The seed's files are gone from " + folders + ". " + where.Substring(0, 1).ToUpperInvariant() + where.Substring(1)
                             + (target == "sdcard" ? " plays the vanilla game with this SD card" : " plays the vanilla game") + "; other mods are as they were.";
            return plan;
        }

        public bool IgnoreRunning;  // --ignore-running, to test on a scratch game folder copy while the real game runs

        bool Running(string target)
        {
            if (IgnoreRunning) return false;
            if (target == "longshot") return Process.GetProcessesByName("longshot").Length > 0 || Process.GetProcessesByName("longshot-game").Length > 0;
            if (target == "rekarina") return Process.GetProcessesByName("Rekarina").Length > 0;
            return false;
        }

        static string RunningNote(string target)
        {
            return Where(target) + " is running: close " + (target == "longshot" ? "the game" : "it") + ", then press \"Restore the original game\" again.";
        }

        void Restore() { Restore(true, null); }

        // ask shows the questions and the closing message as dialogs (false when testing with --restore-test)
        void Restore(bool ask, Action<bool> done)
        {
            if (worker != null && worker.IsAlive) return;
            view.Commit();
            SaveTarget();
            if (!testing) cfg.Save();
            Action<bool> finish = ok => { if (done != null) done(ok); };
            string target = cfg.Target;
            var plan = PlanRestore(target, Clean(left.PathBox.Text));
            if (plan.Error != null)
            {
                Fail(plan.Error, finish);
                FocusSetup();
                return;
            }
            if (Running(target))
            {
                Fail(RunningNote(target), finish);
                return;
            }
            if (plan.Nothing != null)
            {
                Log(plan.Nothing);
                SetStatus("Nothing to restore: no seed of this randomizer is there.", Pal.TextDim);
                if (ask) AskDialog.Tell(this, "Nothing to restore", plan.Nothing, ForceDpi);
                finish(true);
                return;
            }
            if (ask && !AskDialog.Confirm(this, plan.Heading, plan.Message, plan.OkText, ForceDpi))
            {
                SetStatus("Nothing changed.", Pal.TextDim);
                return;
            }
            left.Restore.Enabled = false;
            logPanel.SetBusy(true);
            SetStatus("Removing the seed...", Pal.TextDim);
            worker = new Thread(() =>
            {
                bool ok = false;
                string result = null;
                try
                {
                    if (Running(target))
                    {
                        result = RunningNote(target);
                        Log(result);
                        return;
                    }  // started while asking
                    if (target == "longshot")
                    {
                        stepRomfs = plan.Romfs;
                        stepOriginal = plan.Store;
                        if (plan.Game != null && plan.Game.Four && !Unpacked(plan.Game))  // install.py reads the profile through it
                        { result = "The seed couldn't be removed (see the log)."; Log(result); return; }
                        if (plan.OldInstall && Step("Putting back Longshot's original game files (a seed installed the old way)", "tools/install.py restore " + Q(plan.Romfs)) != 0)
                        { result = "The original game files couldn't be put back: " + (string.IsNullOrEmpty(lastStepLine) ? "see the log." : lastStepLine); Log(result); return; }
                        if (plan.HasMod && Step("Removing the seed's Longshot mod", "tools/install.py mod-remove " + Q(plan.Romfs)) != 0)
                        { result = "The seed's mod couldn't be removed: " + (string.IsNullOrEmpty(lastStepLine) ? "see the log." : lastStepLine); Log(result); return; }
                    }
                    else
                    {
                        Log("== Removing the seed from " + Where(target));
                        foreach (var mod in plan.Mods) RemoveMod(mod);
                    }
                    ok = true;
                    result = "Done: the game is back to vanilla. " + plan.DoneMessage;
                    Log(result);
                }
                catch (Exception e)
                {
                    result = "Error: " + e.Message;
                    Log(result);
                }
                finally
                {
                    string r = result;
                    bool k = ok;
                    SafeInvoke(() =>
                    {
                        left.Restore.Enabled = true;
                        logPanel.SetBusy(false);
                        SetStatus(k ? "The game is back to vanilla." : r ?? "Stopped", k ? Pal.Green : Pal.Red);
                        if (ask)
                        {
                            if (k) AskDialog.Tell(this, "The game is back to vanilla", plan.DoneMessage, ForceDpi);
                            else AskDialog.Tell(this, "Couldn't restore the original game", (r ?? "It stopped.") + "\n\nThe log has the details.", ForceDpi);
                        }
                        finish(k);
                    });
                }
            }) { IsBackground = true };
            worker.Start();
        }

        // Deletes the files a mod folder's randomizer_files.txt lists (only under its romfs folder), then the
        // folders that held only them, the list and seed.txt. The mod folder itself only goes if nothing else is
        // left in it.
        void RemoveMod(string modRoot)
        {
            string romfsOut = Path.GetFullPath(Path.Combine(modRoot, "romfs")), list = Path.Combine(modRoot, "randomizer_files.txt");
            var dirs = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            int n = 0;
            foreach (var rel in File.ReadAllLines(list))
            {
                if (rel.Trim() == "") continue;
                string f = Path.GetFullPath(Path.Combine(romfsOut, rel));
                // a list only names files inside it
                if (!f.StartsWith(romfsOut + "\\", StringComparison.OrdinalIgnoreCase)) continue;
                if (File.Exists(Long(f)))
                {
                    File.Delete(Long(f));
                    n++;
                }
                for (string d = Path.GetDirectoryName(f); d != null && d.Length > romfsOut.Length; d = Path.GetDirectoryName(d)) dirs.Add(d);
            }
            foreach (var d in dirs.OrderByDescending(x => x.Length)) RemoveIfEmpty(d);
            RemoveIfEmpty(romfsOut);
            foreach (var f in new[] { list, Path.Combine(modRoot, "seed.txt") }) if (File.Exists(f)) File.Delete(f);
            // the seed's code patches: in the mod's exefs folder, or for the SD card Atmosphere's exefs_patches
            RemoveCodePatches(Path.Combine(modRoot, "exefs"), false);
            string cheats = Path.Combine(modRoot, "cheats");  // the map switches (ours only)
            if (Directory.Exists(cheats))
            {
                foreach (var f in Directory.GetFiles(cheats, "*.txt")) if (OurCheats(f)) File.Delete(f);
                RemoveIfEmpty(cheats);
            }
            string contents =Path.GetDirectoryName(Path.GetFullPath(modRoot).TrimEnd('\\'));
            if (contents != null && string.Equals(Path.GetFileName(contents), "contents", StringComparison.OrdinalIgnoreCase)
                && string.Equals(Path.GetFileName(modRoot.TrimEnd('\\')), AppId, StringComparison.OrdinalIgnoreCase))
                RemoveCodePatches(Path.Combine(Path.GetDirectoryName(contents), "exefs_patches", ModName), true);
            RemoveIfEmpty(modRoot);
            Log("  removed   " + n + " files from " + romfsOut);
        }

        static void RemoveIfEmpty(string d)
        {
            try { if (Directory.Exists(Long(d)) && !Directory.EnumerateFileSystemEntries(Long(d)).Any()) Directory.Delete(Long(d)); }
            catch (Exception) { }
        }

        // For testing: where the seed goes (--target T [--path P]), the restore without its dialogs
        // (--restore-test LOG), and a dialog as it would open (--dialog restore|restored|nothing).
        public void TestTarget(string target, string path)
        {
            if (target != null) left.Targets.Pick(target);
            if (path != null) left.PathBox.Text = path;
        }

        public void RestoreTest(string logFile)
        {
            testing = true;
            Restore(false, ok =>
            {
                try { File.WriteAllText(logFile, (ok ? "OK" : "FAILED") + Environment.NewLine + LogText()); } catch (Exception) { }
                Close();
            });
        }

        public AskDialog TestDialog(string kind)
        {
            if (kind == "warning" && warnings.Count > 0)  // every setting it names as if it holds
                return new AskDialog(warnings[0].Heading, warnings[0].For(c => true), warnings[0].Ok, "Cancel", ButtonKind.Primary) { ForceDpi = ForceDpi };
            if (kind == "older-seed")  // the box's game's older seeds, else a made-up one switched on
            {
                var older = LongshotGame.Find(Clean(left.PathBox.Text)).OlderSeeds();
                if (older.Count == 0) older.Add(new LongshotGame.OlderSeed { ProfileName = "Default", Seed = "1234", On = true });
                return OlderDialog(older);
            }
            SaveTarget();
            var plan = PlanRestore(cfg.Target, Clean(left.PathBox.Text));
            AskDialog d;
            if (plan.Error != null) d = new AskDialog("Restore the original game", plan.Error, "OK", null, ButtonKind.Primary);
            else if (plan.Nothing != null || kind == "nothing") d = new AskDialog("Nothing to restore", plan.Nothing ?? "", "OK", null, ButtonKind.Primary);
            else if (kind == "restored") d = new AskDialog("The game is back to vanilla", plan.DoneMessage, "OK", null, ButtonKind.Primary);
            else d = new AskDialog(plan.Heading, plan.Message, plan.OkText, "Cancel", ButtonKind.Primary);
            d.ForceDpi = ForceDpi;
            return d;
        }

        // The seed made last (out\seed_*\tracker.json), so the tracker opens on it after a restart too.
        string NewestTrackerFile()
        {
            string outDir = Path.Combine(root, "out");
            if (!Directory.Exists(outDir)) return null;
            return Directory.GetDirectories(outDir, "seed_*").Where(d => !d.EndsWith(".new"))
                .Select(d => Path.Combine(d, "tracker.json")).Where(File.Exists)
                .OrderByDescending(File.GetLastWriteTimeUtc).FirstOrDefault();
        }
    }

    static class Program
    {
        // --screenshot FILE [PAGE] [--scroll PX|end] [--dialog restore|restored|nothing]: render the window to a PNG
        //   and exit. PAGE is a settings page's number, setup, log, or search:WORDS. --scroll scrolls the page that
        //   far first. --dialog shows the restore question, its closing message or its "nothing to restore" over the
        //   window. --presets-menu shows the preset list open. --preset NAME applies one of our presets first.
        // --dpi N: laid out as at that scaling (96 = 100%, 144 = 150%, 192 = 200%). --size W H is then at 96 DPI.
        // --target longshot|rekarina|sdcard|emulator [--path DIR]: where the seed goes, for the test (not remembered).
        // --restore-test LOG: "Restore the original game" for that target without its dialogs. LOG gets OK or FAILED
        //   and the log. [--ignore-running] runs it on a scratch copy of a game folder while the real game runs.
        // --selftest DIR SEED [--load FILE]: make SEED as a LayeredFS mod in DIR and write DIR\selftest.log.
        //   [--longshot ROMFS] does the Longshot mod path instead, on a scratch launcher folder in DIR whose game's
        //   romfs is a junction to ROMFS: finding the game, a gone builds\rc moved, install, mod-status, restore
        //   (SelfTestLongshot). [--longshot LAUNCHER], a Longshot 4.0 launcher folder (library.json), does the same
        //   on a scratch launcher folder linked to its version (SelfTestLongshot4). [--frames FRAMEDIR] shows the window and saves it every 1.5 s while it works, and
        //   --scroll left:N|left:end scrolls the left column after 6 frames, like --scroll does for a settings page.
        // --export-settings IN OUT: what the app would hand the generator for a settings file.
        [STAThread]
        static void Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            var form = new MainWindow();
            int di = Array.IndexOf(args, "--dpi");  // N lays it out as on a screen at that scaling (144 = 150%)
            if (di >= 0 && di + 1 < args.Length) form.ForceDpi = int.Parse(args[di + 1]);
            int zi = Array.IndexOf(args, "--size");  // W H (at 96 DPI), to try the window at a laptop's size
            if (zi >= 0 && zi + 2 < args.Length)
            {
                int zw = int.Parse(args[zi + 1]), zh = int.Parse(args[zi + 2]);
                if (form.ForceDpi > 0)
                {
                    form.MinimumSize = new Size(1, 1);
                    form.Size = new Size(zw * form.ForceDpi / 96, zh * form.ForceDpi / 96);
                }
                else form.SetLogicalSize(zw, zh, Math.Min(zw, 900), Math.Min(zh, 600));
            }
            int gi = Array.IndexOf(args, "--target"), pi = Array.IndexOf(args, "--path");
            string testTarget = gi >= 0 && gi + 1 < args.Length ? args[gi + 1] : null;
            string testPath = pi >= 0 && pi + 1 < args.Length ? args[pi + 1] : null;
            form.IgnoreRunning = Array.IndexOf(args, "--ignore-running") >= 0 && Array.IndexOf(args, "--restore-test") >= 0;
            int ri = Array.IndexOf(args, "--restore-test");
            if (ri >= 0 && ri + 1 < args.Length)
            {
                string log = args[ri + 1];
                form.NoMemory();
                form.WindowState = FormWindowState.Minimized; form.ShowInTaskbar = false;
                form.Shown += (s, e) => { form.TestTarget(testTarget, testPath); form.RestoreTest(log); };
                Application.Run(form);
                return;
            }
            int si = Array.IndexOf(args, "--screenshot"), ti = Array.IndexOf(args, "--selftest");
            int ei = Array.IndexOf(args, "--export-settings");
            if (ei >= 0 && ei + 2 < args.Length)
            {
                form.ExportSettings(args[ei + 1], args[ei + 2]);
                return;
            }
            if (si >= 0 && si + 1 < args.Length)
            {
                string file = args[si + 1];
                string tab = si + 2 < args.Length && !args[si + 2].StartsWith("--") ? args[si + 2] : "0";
                int sci = Array.IndexOf(args, "--scroll");
                string scroll = sci >= 0 && sci + 1 < args.Length ? args[sci + 1] : null;
                int dli = Array.IndexOf(args, "--dialog");
                string dialogKind = dli >= 0 && dli + 1 < args.Length ? args[dli + 1] : null;
                bool presets = Array.IndexOf(args, "--presets-menu") >= 0;  // the preset list open over the window
                int pri = Array.IndexOf(args, "--preset");
                string presetName = pri >= 0 && pri + 1 < args.Length ? args[pri + 1] : null;
                form.NoMemory();
                form.Shown += (s, e) =>
                {
                    if (testTarget != null || testPath != null) form.TestTarget(testTarget, testPath);
                    if (presetName != null) form.TestPreset(presetName);
                    form.SelectTab(tab);
                    if (scroll != null) form.TestScroll(scroll);
                    var t = new System.Windows.Forms.Timer { Interval = 1200 };
                    t.Tick += (s2, e2) =>
                    {
                        t.Stop();
                        using (var bmp = new Bitmap(form.Width, form.Height))
                        {
                            form.DrawToBitmap(bmp, new Rectangle(0, 0, form.Width, form.Height));
                            if (dialogKind != null)  // the dialog over the window, where it would open
                            {
                                var dialog = form.TestDialog(dialogKind);
                                dialog.StartPosition = FormStartPosition.Manual;
                                dialog.Show(form);
                                dialog.Location = new Point(form.Left + (form.Width - dialog.Width) / 2, form.Top + (form.Height - dialog.Height) / 2);
                                Application.DoEvents();
                                using (var ob = new Bitmap(dialog.Width, dialog.Height))
                                using (var g = Graphics.FromImage(bmp))
                                {
                                    dialog.DrawToBitmap(ob, new Rectangle(0, 0, dialog.Width, dialog.Height));
                                    using (var shade = new SolidBrush(Color.FromArgb(70, 0, 0, 0))) g.FillRectangle(shade, 0, 0, bmp.Width, bmp.Height);
                                    g.DrawImage(ob, dialog.Left - form.Left, dialog.Top - form.Top, dialog.Width, dialog.Height);
                                }
                                dialog.Close();
                            }
                            if (presets)
                            {
                                var m = form.ShowPresets();
                                Application.DoEvents();
                                using (var ob = new Bitmap(m.Width, m.Height))
                                using (var g = Graphics.FromImage(bmp))
                                {
                                    m.DrawToBitmap(ob, new Rectangle(0, 0, m.Width, m.Height));
                                    // the list is a control the popup hosts: drawn over the frame where it sits
                                    using (var lb = new Bitmap(m.List.Width, m.List.Height))
                                    using (var og = Graphics.FromImage(ob))
                                    {
                                        m.List.DrawToBitmap(lb, new Rectangle(0, 0, lb.Width, lb.Height));
                                        var lp = m.PointToClient(m.List.PointToScreen(Point.Empty));
                                        og.DrawImage(lb, lp.X, lp.Y);
                                    }
                                    g.DrawImage(ob, m.Left - form.Left, m.Top - form.Top, m.Width, m.Height);
                                }
                                m.Close();
                            }
                            bmp.Save(file, System.Drawing.Imaging.ImageFormat.Png);
                        }
                        form.Close();
                    };
                    t.Start();
                };
            }
            else if (ti >= 0 && ti + 2 < args.Length)
            {
                string dir = args[ti + 1], seed = args[ti + 2];
                int li = Array.IndexOf(args, "--load"), fi = Array.IndexOf(args, "--frames");
                string load = li >= 0 && li + 1 < args.Length ? args[li + 1] : null;
                string frames = fi >= 0 && fi + 1 < args.Length ? args[fi + 1] : null;
                if (frames == null)
                {
                    form.WindowState = FormWindowState.Minimized;
                    form.ShowInTaskbar = false;
                }
                else  // --frames DIR keeps the window up, on top, and saves its pixels on screen to DIR\frame_NNN.png
                {     // every 1.5 s (DrawToBitmap would stack overlapping child controls the wrong way round)
                    Directory.CreateDirectory(frames);
                    form.TopMost = true;
                    int n = 0;
                    var ft = new System.Windows.Forms.Timer { Interval = 1500 };
                    ft.Tick += (s2, e2) =>
                    {
                        var r = form.Bounds;
                        using (var bmp = new Bitmap(r.Width, r.Height))
                        {
                            using (var g = Graphics.FromImage(bmp)) g.CopyFromScreen(r.Location, Point.Empty, r.Size);
                            bmp.Save(Path.Combine(frames, string.Format("frame_{0:000}.png", n++)), System.Drawing.Imaging.ImageFormat.Png);
                        }
                    };
                    int sci2 = Array.IndexOf(args, "--scroll");
                    string scroll2 = sci2 >= 0 && sci2 + 1 < args.Length ? args[sci2 + 1] : null;
                    if (scroll2 != null) ft.Tick += (s3, e3) => { if (n == 6) form.TestScroll(scroll2); };
                    form.Shown += (s2, e2) => ft.Start();
                }
                int lsi = Array.IndexOf(args, "--longshot");
                string lsRomfs = lsi >= 0 && lsi + 1 < args.Length ? args[lsi + 1] : null;
                form.Shown += (s, e) =>
                {
                    if (lsRomfs != null && File.Exists(Path.Combine(lsRomfs, "library.json"))) form.SelfTestLongshot4(dir, seed, load, lsRomfs);
                    else if (lsRomfs != null) form.SelfTestLongshot(dir, seed, load, lsRomfs);
                    else form.SelfTest(dir, seed, load);
                };
            }
            Application.Run(form);
        }
    }
}

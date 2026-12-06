// What the tracker watches. The save folder gives the newest progress.sav of any slot, read again whenever the
// game writes it. Longshot's log gives the level and age on every map change, and hearts and Gold Skulltulas
// from its status line. For other emulators you pick their save folder (the slot_NN/progress.sav layout is the
// game's own), and the log is optional.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;

namespace RandoOfTimeTracker
{
    public class SaveWatcher
    {
        public string Root;
        public string Slot;  // null = the newest slot
        string lastPath;
        DateTime lastTime;
        long lastLen;

        public string CurrentPath { get { return lastPath; } }

        // Newer Longshot builds keep their saves in %APPDATA%\Longshot\save\<account>\slot_NN after their save
        // import, and Hookshot, which Longshot came from, uses %APPDATA%\Hookshot\save. Older ones use
        // LongshotLauncher-data\user\save. For a Longshot save folder (or one holding no save) we look in all of
        // them and the newest save wins. Another game's folder (an emulator's) is read on its own, so a Longshot
        // save never stands in for it.
        public IEnumerable<string> Roots()
        {
            var roots = new List<string>();
            if (!string.IsNullOrEmpty(Root)) roots.Add(Root);
            bool longshot = string.IsNullOrEmpty(Root) || Root.IndexOf("longshot", StringComparison.OrdinalIgnoreCase) >= 0
                            || Root.IndexOf("hookshot", StringComparison.OrdinalIgnoreCase) >= 0 || !HasSave(Root);
            if (longshot)
            {
                string app = Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData);
                foreach (var name in new[] { "Longshot", "Hookshot" }) roots.Add(Path.Combine(app, name, "save"));
                roots.AddRange(LongshotHome.SaveRoots());  // Longshot 4.0's profiles and 3.x's user\save
            }
            return roots.Where(Directory.Exists).Distinct(StringComparer.OrdinalIgnoreCase);
        }

        static bool HasSave(string root)
        {
            try { return Directory.Exists(root) && Directory.EnumerateFiles(root, "progress.sav", SearchOption.AllDirectories).Any(); }
            catch (Exception) { return false; }
        }

        public string Newest()
        {
            try
            {
                var files = Roots().SelectMany(r => Directory.GetFiles(r, "progress.sav", SearchOption.AllDirectories));
                if (Slot != null) files = files.Where(f => string.Equals(Path.GetFileName(Path.GetDirectoryName(f)), Slot, StringComparison.OrdinalIgnoreCase));
                return files.OrderByDescending(File.GetLastWriteTimeUtc).FirstOrDefault();
            }
            catch (Exception) { return null; }
        }

        /// <summary>The newest save when it changed since the last call, else null.</summary>
        public SaveFile Poll(bool force = false)
        {
            string p = Newest();
            if (p == null) return null;
            var fi = new FileInfo(p);
            if (!force && p == lastPath && fi.LastWriteTimeUtc == lastTime && fi.Length == lastLen) return null;
            try
            {
                var s = SaveFile.Load(p);
                lastPath = p;
                lastTime = fi.LastWriteTimeUtc;
                lastLen = fi.Length;
                return s;
            }
            catch (Exception) { return null; }
        }
    }

    public class LogWatcher
    {
        // The log file, or a Longshot 4.0 launcher folder: 4.0 builds the game into a new folder
        // (versions\<id>\builds\<name>) whenever the mods' code changes, so the log to read is the one written last.
        public string PathName;
        long pos = -1;
        string file;            // the log file being read
        DateTime looked;        // when a launcher folder's logs were last looked through
        // Longshot 4.0 writes "Discord: the status:" (3.x "discord: the status:")
        static readonly Regex MapRe = new Regex(@"\] map: (\S+) \((child|adult)\)");
        static readonly Regex StatusRe = new Regex(@"discord: the status: (.*?) / \S+ ([\d.]+)/(\d+) · \S+ (\d+) · \S+ (\d+)", RegexOptions.IgnoreCase);
        public string Level, Age, AreaLabel;
        public double Hearts = double.NaN;
        public int MaxHearts, Skulltulas = -1;
        public bool GameRunning;

        /// <summary>The log written last under a Longshot 4.0 launcher folder (its game folders', and its 3.x
        /// builds' when it still has them), or null.</summary>
        public static string NewestLog(string home)
        {
            try
            {
                var logs = new List<string>();
                string versions = Path.Combine(home, "versions"), builds = Path.Combine(home, "builds");
                if (Directory.Exists(versions))
                    logs.AddRange(Directory.GetDirectories(versions)
                                           .Select(v => Path.Combine(v, "builds")).Where(Directory.Exists).SelectMany(Directory.GetDirectories)
                                           .Select(b => Path.Combine(b, "diagnostics", "logs", "longshot_log.txt")));
                if (Directory.Exists(builds))  // builds\<channel>\<version>\logs
                    logs.AddRange(Directory.GetDirectories(builds).SelectMany(Directory.GetDirectories)
                                           .Select(b => Path.Combine(b, "logs", "longshot_log.txt")));
                return logs.Where(File.Exists).OrderByDescending(File.GetLastWriteTimeUtc).FirstOrDefault();
            }
            catch (Exception) { return null; }
        }

        string LogFile()
        {
            if (string.IsNullOrEmpty(PathName) || !Directory.Exists(PathName)) return PathName;
            if (file == null || (DateTime.Now - looked).TotalSeconds >= 5)  // a few folders, looked through now and then
            {
                looked = DateTime.Now;
                string newest = NewestLog(PathName);
                if (newest != file) pos = -1;  // another game folder: its log from the start
                file = newest;
            }
            return file;
        }

        bool ReadMap(string line)
        {
            var m = MapRe.Match(line);
            if (!m.Success) return false;
            Level = m.Groups[1].Value;
            Age = m.Groups[2].Value;
            return true;
        }

        bool ReadStatus(string line)
        {
            var m = StatusRe.Match(line);
            if (!m.Success) return false;
            AreaLabel = m.Groups[1].Value;
            Hearts = double.Parse(m.Groups[2].Value, CultureInfo.InvariantCulture);
            MaxHearts = int.Parse(m.Groups[3].Value);
            Skulltulas = int.Parse(m.Groups[4].Value);
            return true;
        }

        const int Tail = 4000000;  // what the first look reads

        /// <summary>The newest map and status lines before byte `end` (a line start), read back a few MB at a time:
        /// a player who stays in one place can be far behind the log's last 4 MB, Longshot 4.0's above all.</summary>
        void LookBack(FileStream fs, long end, bool map, bool status)
        {
            while (end > 0 && (map || status))
            {
                long start = Math.Max(0, end - Tail);
                var buf = new byte[end - start];
                fs.Seek(start, SeekOrigin.Begin);
                int got = 0, n;
                while (got < buf.Length && (n = fs.Read(buf, got, buf.Length - got)) > 0) got += n;
                // a line cut at this chunk's start is read whole with the chunk before it
                int from = start > 0 ? Array.IndexOf(buf, (byte)'\n', 0, got) + 1 : 0;
                if (start > 0 && (from == 0 || from >= got))  // no whole line in it
                {
                    end = start;
                    continue;
                }
                var lines = Encoding.UTF8.GetString(buf, from, got - from).Split('\n');
                for (int i = lines.Length - 1; i >= 0 && (map || status); i--)
                {
                    if (map && ReadMap(lines[i])) map = false;
                    if (status && ReadStatus(lines[i])) status = false;
                }
                end = start + from;
            }
        }

        /// <summary>Reads what the log gained; true if the level changed.</summary>
        public bool Poll()
        {
            GameRunning = false;
            string path = LogFile();
            if (string.IsNullOrEmpty(path) || !File.Exists(path)) return false;
            string oldLevel = Level;
            try
            {
                // before the reads, which stop early when the log hasn't grown (the game closed)
                GameRunning = (DateTime.Now - File.GetLastWriteTime(path)).TotalSeconds < 30;
                using (var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                {
                    bool first = pos < 0 || fs.Length < pos;  // first look, or a new log
                    if (first) pos = Math.Max(0, fs.Length - Tail);
                    if (fs.Length == pos) return false;
                    fs.Seek(pos, SeekOrigin.Begin);
                    var buf = new byte[fs.Length - pos];
                    int got = fs.Read(buf, 0, buf.Length);
                    if (got <= 0) return false;
                    // Only whole lines: a line the game is still writing waits for the next look, or its two
                    // halves would both miss (a map change lost).
                    int end = Array.LastIndexOf(buf, (byte)'\n', got - 1) + 1;
                    if (end == 0) return false;
                    // the first look starts mid-line: that line is read whole by LookBack
                    int from = first && pos > 0 ? Array.IndexOf(buf, (byte)'\n', 0, end) + 1 : 0;
                    long start = pos + from;
                    pos += end;
                    bool map = false, status = false;
                    foreach (var line in Encoding.UTF8.GetString(buf, from, end - from).Split('\n'))
                    {
                        map |= ReadMap(line);
                        status |= ReadStatus(line);
                    }
                    if (first && start > 0 && !(map && status)) LookBack(fs, start, !map, !status);
                }
            }
            catch (Exception) { return false; }
            return Level != oldLevel;
        }
    }
}

"""Builds tools/_rotfast (rotfast.c here) for the Python running this, with Microsoft's C compiler.

  python tools/native/build.py           builds tools/_rotfast<ext> (e.g. _rotfast.cp314-win_amd64.pyd)
  python tools/native/build.py --check   just says whether the built module is there and up to date

The tools work without it (they run the same code in Python, slower), so a PC without Visual Studio's C++ build tools
can still make seeds. The release build (tools/release/build_release.py) builds it first, so players always get it.
Needs Visual Studio 2022's "Desktop development with C++" (or its Build Tools): found with vswhere.
"""
import glob
import hashlib
import os
import subprocess
import sys
import sysconfig
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
SOURCES = [os.path.join(HERE, "rotfast.c")]
OUT = os.path.join(TOOLS, "_rotfast" + sysconfig.get_config_var("EXT_SUFFIX"))
STAMP = OUT + ".src"  # the sources' SHA-256 the module was built from


def source_hash():
    h = hashlib.sha256()
    for p in SOURCES:
        h.update(open(p, "rb").read())
    return h.hexdigest()


def up_to_date():
    try:
        return os.path.exists(OUT) and open(STAMP, encoding="utf-8").read().strip() == source_hash()
    except OSError:
        return False


def vcvars():
    """vcvars64.bat of the newest Visual Studio with the C++ tools, or None."""
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    vswhere = os.path.join(pf86, "Microsoft Visual Studio", "Installer", "vswhere.exe")
    roots = []
    if os.path.exists(vswhere):
        out = subprocess.run([vswhere, "-latest", "-products", "*", "-requires",
                              "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"],
                             capture_output=True, text=True).stdout.strip()
        roots += [out] if out else []
    for pf in (pf86, os.environ.get("ProgramFiles", r"C:\Program Files")):
        roots += sorted(glob.glob(os.path.join(pf, "Microsoft Visual Studio", "*", "*")), reverse=True)
    for r in roots:
        bat = os.path.join(r, "VC", "Auxiliary", "Build", "vcvars64.bat")
        if os.path.exists(bat):
            return bat
    return None


def build():
    bat = vcvars()
    if not bat:
        sys.exit("no Visual Studio C++ build tools found (vcvars64.bat): the tools still work, just slower")
    inc = sysconfig.get_paths()["include"]
    libs = os.path.join(sys.base_prefix, "libs")
    with tempfile.TemporaryDirectory() as tmp:
        pyd = os.path.join(tmp, "m.pyd")
        srcs = " ".join(f'"{s}"' for s in SOURCES)
        lines = [f'@call "{bat}" >nul',
                 # /Fo names a folder: its trailing backslash is doubled so it doesn't escape the quote
                 f'@cl /nologo /O2 /GL /W3 /LD /MD /DNDEBUG /I"{inc}" {srcs} /Fo"{tmp}\\\\" '
                 f'/link /LTCG /NOLOGO /LIBPATH:"{libs}" /OUT:"{pyd}" /IMPLIB:"{tmp}\\m.lib"']
        script = os.path.join(tmp, "build.bat")  # a batch file, so it's cmd's own quoting and none of Python's
        with open(script, "w", encoding="mbcs") as f:
            f.write("\r\n".join(lines) + "\r\n")
        r = subprocess.run(["cmd", "/d", "/c", script], capture_output=True, text=True, cwd=tmp)
        if r.returncode != 0 or not os.path.exists(pyd):
            sys.exit(f"the build failed:\n{r.stdout}\n{r.stderr}")
        warnings = [ln for ln in r.stdout.splitlines() if "warning" in ln.lower()]
        if warnings:
            print("\n".join(warnings))
        tmp_out = OUT + ".new"
        with open(pyd, "rb") as f, open(tmp_out, "wb") as g:
            g.write(f.read())
        os.replace(tmp_out, OUT)
    with open(STAMP, "w", encoding="utf-8") as f:
        f.write(source_hash() + "\n")
    print(f"built {OUT}")


if __name__ == "__main__":
    if "--check" in sys.argv:
        print(f"{OUT}: {'up to date' if up_to_date() else 'missing or out of date'}")
        sys.exit(0 if up_to_date() else 1)
    build()

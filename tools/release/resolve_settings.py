"""Prints a settings file as JSON, the way the generator reads it. The randomizer app loads settings files with this.

  python tools/release/resolve_settings.py FILE            a settings file, or a seed folder's settings_used.json
                                                            (then its "seed" comes too)
  python tools/release/resolve_settings.py --preset NAME     an OoTR preset (vendor/ootr/data/presets_default.json)
                                                            over our defaults

Follows the file's "base" chain (config/rando_settings.json included) and maps familiar names (config/
setting_aliases.json, e.g. shuffle_trees) to the remake's own keys, exactly as tools/rando/generate.py does.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(HERE, "tools", "rando"))


def split_tables(d):
    """Splits table settings back into the entries the app shows one at a time, whether the table is given whole or by
    entry. These are config/setting_aliases.json entries with an "item", e.g. remake_trap_weights shown as
    remake_trap_weight_<kind>."""
    table = json.load(open(os.path.join(HERE, "config", "setting_aliases.json"), encoding="utf-8"))["names"]
    parts = {}
    for name, a in table.items():
        if "item" in a:
            parts.setdefault(a["key"], []).append((name, a))
    for key, entries in parts.items():
        if not isinstance(d.get(key), dict):
            continue
        whole = d.pop(key)
        for name, a in entries:
            d[name] = whole.get(a["item"], 0)  # an entry the table leaves out weighs nothing
    gk = d.get("remake_gk_durability")
    if isinstance(gk, int) and not isinstance(gk, bool):  # older form, the number of hits is the setting itself
        d["remake_gk_durability"], d["remake_gk_durability_hits"] = "fixed", gk
    return d


def resolve(path, preset=None):
    """A settings file (or an OoTR preset over it) as the app shows it, in the app's own setting names."""
    import generate
    import app_layout  # merged rows get their remake setting's choice back
    import glitch_ui  # the remake glitch tricks become the app's own switches
    aliases = json.load(open(os.path.join(HERE, "config", "setting_aliases.json"), encoding="utf-8"))["names"]
    return app_layout.fold(glitch_ui.split(split_tables(generate.load_settings(os.path.abspath(path), preset))),
                           aliases)


def main(path, preset=None):
    try:
        d = resolve(path, preset)
    except Exception as e:  # noqa: BLE001 - shown to the player as is
        print(json.dumps({"error": str(e)}))
        return 1
    out = {"settings": d}
    try:  # a seed folder's settings_used.json names its seed too, so loading it makes the same seed again
        seed = json.load(open(os.path.abspath(path), encoding="utf-8")).get("seed")
    except (OSError, ValueError, AttributeError):
        seed = None
    if seed is not None and not preset:
        out["seed"] = str(seed)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--preset"]:
        sys.exit(main(os.path.join(HERE, "config", "rando_settings.json"), sys.argv[2]))
    sys.exit(main(sys.argv[1]))

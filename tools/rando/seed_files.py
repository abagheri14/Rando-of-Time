"""A seed folder's spoiler log, for the build's own tools (the patcher's read-backs, the tracker's seed file).

Normally that's spoiler.json, OoTR's spoiler log. A seed made with OoTR's "Create Spoiler Log" off has OoTR's
settings log there instead, with no items in it, so the app, the tracker and anyone opening the folder see no
spoiler. The build still needs to know what it placed, so generate.py keeps the full log in plan.json's
"_spoiler_log". That's the same as the patch: its files hold every item anyway (OoTR's ROM does too).
Only these tools read it. The tracker and its logic server read spoiler.json itself."""
import json
import os

KEY = "_spoiler_log"


def _load(path):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None


def has_items(sp):
    """Whether a spoiler log names the items (OoTR's settings log doesn't)."""
    return bool((sp or {}).get("locations"))


def spoiler(out_dir, plan=None):
    """The seed's full spoiler log: spoiler.json, or plan.json's copy when spoiler.json is a settings log. {} when
    the folder has neither."""
    sp = _load(os.path.join(out_dir, "spoiler.json")) or {}
    if has_items(sp):
        return sp
    if plan is None:
        plan = _load(os.path.join(out_dir, "plan.json")) or {}
    return plan.get(KEY) or sp


def public(out_dir):
    """spoiler.json as the player has it, or None. That's None for a seed made without a spoiler log too."""
    sp = _load(os.path.join(out_dir, "spoiler.json"))
    return sp if has_items(sp) else None

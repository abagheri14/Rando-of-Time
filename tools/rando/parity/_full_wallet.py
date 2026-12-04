"""remake_full_wallets (SoH Full Wallets): every wallet you get comes full, and a new file starts with a full wallet.

How (Longshot v3.2.0's game files):
- The pouch table's fill-on-get column (RSDB/PouchActorInfo IsItemStockMaxIfGet, what fills a new quiver or bag)
  can't do it: the wallet rows don't have it, and OOTRR found in game that it does nothing for rupees. The count
  lives in PlayerStatus.CurrentRupee, not in the pouch.
- Every give of a wallet ends in one pouch step, GetPouchContent Event0 (PouchSystemActor
  .EventTriggerAddOrRemovePouchContent of the scene's ActorName). That's chests, people, scenes, scrubs, Great
  Fairies, a shop's special deal, Archipelago, and the Kokiri Wallet's own get (extras_items Rando_GetWalletSmall).
  Wallets are progressive items, so they never lie on the ground and the pickup adds in Dm_SY_Get never see one.
- So right after that step (a segment of parity/_after_add.py) we compare the message target (UI_MessageTargetActorName, which the add sets and the ammo
  guard in front of it already wrote) with each wallet. For a wallet we do what Ingo's bet in Get_Epona does: open
  the rupee counter, add 1000 rupees (PouchSystemActor.EventTriggerIncreaseRupee, and the game stops at the wallet's
  size), wait for the counter to settle, hold it a moment so you can see it's full, close it. Anything else goes
  straight on to Event83, where it went before.
- A new file starts with 200 rupees (the starting wallet). Wallets among the starting items get filled right after
  the opening scene adds them (world_settings.starting_items_plan, fill_steps).
- The read-back checks the hook and that nothing else in the patch adds a wallet by name, or hands one to a get
  routine that adds it without GetPouchContent (Dm_SY_GetInEvent's own adds, Event124 / Event430 / Event442)."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))

FILE = "GetPouchContent"
STEP, AFTER = "Event0", "Event83"
GRAPH = "Rando_FullWallet"
START = "Rando_StartingItems"  # world_settings' entry for the starting items, in the same file
NAME_SLOT = "UI_MessageTargetActorName"
FILL = 1000           # more than the biggest wallet holds; the game stops at the wallet's size
HOLD_FRAMES = 30      # the full count stays on screen this long before the counter closes
YES, NO = 0, 1
# Dm_SY_GetInEvent entries that add their ActorName themselves instead of calling GetPouchContent
OWN_ADD_ENTRIES = ("GetInEvent_Goron", "GetInEvent_Zeldaletter", "GetInEvent_NotTurn_2DShop",
                   "DekuShield_GetAndEquipCheck")
ADD = "EventTriggerAddOrRemovePouchContent"


def wallets():
    """Every wallet actor a give adds: the Progressive Wallet's tiers and what the Kokiri Wallet's own get adds."""
    import progressive
    out = []
    for item in ("Progressive Kokiri Wallet", "Progressive Wallet"):
        for t in progressive.PROGRESSIVE[item]["tiers"]:
            a = (progressive.GIVE.get(t) or {}).get("add", t)
            if a not in out:
                out.append(a)
    return out


def fill_nodes(nxt):
    """The counter-and-fill steps, ending at `nxt` (a label or "@Event" reference)."""
    return {
        "open": {"actor": "UISystemActor", "action": "EventOpenRupeeDisplay",
                 "params": {"IsWaitEnd": True, "IsWaitOpenAnim": True}, "next": "add"},
        "add": {"actor": "PouchSystemActor", "action": "EventTriggerIncreaseRupee", "params": {"Value": FILL},
                "next": "count"},
        "count": {"actor": "UISystemActor", "action": "EventWaitStableNumDisplay", "params": {"IsWaitEnd": True},
                  "next": "hold"},
        "hold": {"actor": "GameSystemActor", "action": "EventWait", "params": {"IsWaitEnd": True,
                                                                              "Frames": HOLD_FRAMES},
                 "next": "close"},
        "close": {"actor": "UISystemActor", "action": "EventCloseRupeeDisplay", "params": {"IsWaitEnd": True},
                  "next": nxt},
    }


def fill_steps():
    """Plan entry steps (no "next") for the opening scene's starting items: once the adds have landed, fill the
    wallet quietly, no counter."""
    from write_read_check import SETTLE_FRAMES
    return [{"actor": "GameSystemActor", "action": "EventWait", "params": {"IsWaitEnd": True, "Frames": SETTLE_FRAMES}},
            {"actor": "PouchSystemActor", "action": "EventTriggerIncreaseRupee", "params": {"Value": FILL}}]


def segment(after):
    """(graph, nodes, start) of the after-the-add segment (parity/_after_add.py): the wallet checks, and for a wallet
    the counter and the fill, then on to `after` (an "@" reference)."""
    names = wallets()
    nodes = fill_nodes(after)
    for k, w in enumerate(names):
        nodes[f"is{k}"] = {"actor": "GameDataActor", "query": "EventQueryIsGameDataString64",
                           "params": {"GameDataName": NAME_SLOT, "Index": -1, "Value": w},
                           "cases": {YES: "open", NO: f"is{k + 1}" if k + 1 < len(names) else after}}
    return GRAPH, nodes, "is0"


def _value(p):
    return p.get("value") if isinstance(p, dict) else p


def _params(e):
    return {k: _value(v) for k, v in ((e.get("params") or {}).get("items") or {}).items()}


def verify(patch, rb, romfs):
    """Reads the hook back from the built patch, then looks through every event file the patch has for a wallet added
    some other way."""
    from romtools import Romfs
    from evfl import Evfl
    bad = []
    names = rb.get("wallets") or wallets()
    fs = Romfs(romfs, os.path.join(HERE, "original"), [patch])
    rel = f"Event/EventFlow/{FILE}.bfevfl.zs"
    if not os.path.exists(os.path.join(patch, rel)):
        return [f"full wallets: {rel} not in the patch"]
    fc = Evfl(fs.read(rel)).flowcharts[0]
    evs = fc["events"]
    by = {e["name"]: e for e in evs}
    after = rb.get("after") or AFTER  # the next segment's first step, or Event83 (parity/_after_add.py)
    seen = []
    for k in range(len(names)):
        q = by.get(f"{GRAPH}_is{k}")
        if q is None:
            bad.append(f"full wallets: {GRAPH}_is{k} missing")
            continue
        p = _params(q)
        seen.append(p.get("Value"))
        cases = {c["value"]: evs[c["next"]]["name"] if c["next"] < len(evs) else None for c in q.get("cases") or []}
        if p.get("GameDataName") != NAME_SLOT or cases.get(YES) != f"{GRAPH}_open":
            bad.append(f"full wallets: {GRAPH}_is{k} doesn't send {p.get('Value')} to the fill")
        want_no = f"{GRAPH}_is{k + 1}" if k + 1 < len(names) else after
        if cases.get(NO) != want_no:
            bad.append(f"full wallets: {GRAPH}_is{k} goes on to {cases.get(NO)}, not {want_no}")
    if seen != names:
        bad.append(f"full wallets: the check compares {seen}, not every wallet {names}")
    # the fill: open, add, settle, hold, close, then on to the next segment or Event83
    want = [("open", "UISystemActor", "EventOpenRupeeDisplay"), ("add", "PouchSystemActor", "EventTriggerIncreaseRupee"),
            ("count", "UISystemActor", "EventWaitStableNumDisplay"), ("hold", "GameSystemActor", "EventWait"),
            ("close", "UISystemActor", "EventCloseRupeeDisplay")]
    for k, (lab, actor, action) in enumerate(want):
        e = by.get(f"{GRAPH}_{lab}")
        a = fc["actors"][e["actor"]] if e is not None and e["type"] == "action" else None
        if a is None or a["name"] != actor or a["actions"][e["action"]] != action:
            bad.append(f"full wallets: {GRAPH}_{lab} isn't {actor}.{action}")
            continue
        n = evs[e["next"]]["name"] if e.get("next", 0xFFFF) < len(evs) else None
        to = f"{GRAPH}_{want[k + 1][0]}" if k + 1 < len(want) else after
        if n != to:
            bad.append(f"full wallets: {GRAPH}_{lab} goes on to {n}, not {to}")
    if (_params(by.get(f"{GRAPH}_add") or {}) or {}).get("Value") != FILL:
        bad.append(f"full wallets: the fill doesn't add {FILL} rupees")
    # the starting items: a wallet added there is filled by a later step of the same entry
    start = [e for e in evs if e["name"].startswith(START + "_")]
    added = [k for k, e in enumerate(start) if e["type"] == "action" and
             fc["actors"][e["actor"]]["actions"][e["action"]] == ADD and _params(e).get("Actor") in names]
    if added and not any(e["type"] == "action" and fc["actors"][e["actor"]]["actions"][e["action"]] ==
                         "EventTriggerIncreaseRupee" for e in start[added[-1] + 1:]):
        bad.append(f"full wallets: {START} adds a starting wallet and never fills it")
    # nothing else adds a wallet: no literal add of one outside the opening's starting items (which fill after), and
    # no call hands one to a get routine with its own add
    for root, _, files in os.walk(os.path.join(patch, "Event", "EventFlow")):
        for f in files:
            if not f.endswith(".bfevfl.zs"):
                continue
            r = os.path.relpath(os.path.join(root, f), patch).replace(os.sep, "/")
            try:
                flows = Evfl(fs.read(r)).flowcharts
            except Exception:  # noqa: BLE001  (a file the reader can't parse isn't a wallet give we can judge)
                continue
            for x in flows:
                for e in x["events"]:
                    p = _params(e)
                    if e["type"] == "action":
                        a = x["actors"][e["actor"]]
                        if a["actions"][e["action"]] == ADD and p.get("Actor") in names and (p.get("Num") or 0) > 0:
                            if not (x["name"] == FILE and e["name"].startswith(START + "_")) and \
                                    not e["name"].startswith("Rando_Test"):  # a dev test build's quiet setup
                                bad.append(f"full wallets: {r} {e['name']} adds {p['Actor']} without the fill")
                    elif e["type"] == "subflow" and e.get("entry_point") in OWN_ADD_ENTRIES and \
                            p.get("ActorName") in names:
                        bad.append(f"full wallets: {r} {e['name']} gives {p['ActorName']} through "
                                   f"{e.get('entry_point')}, which adds it without the fill")
    return bad

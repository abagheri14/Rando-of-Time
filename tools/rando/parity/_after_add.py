"""Steps that run right after an item lands in the pouch, for every give that ends in GetPouchContent Event0 (chests,
people, scenes, scrubs, Great Fairies, a shop's special deal, Archipelago, the sage scenes' rewards).

Event0 is PouchSystemActor.EventTriggerAddOrRemovePouchContent of the scene's ActorName, and it goes on to Event83
(the rupee counter's close for rupee gives). Features hook in as segments that run one after the other between
the two: Event0 -> first segment -> ... -> last segment -> Event83. A segment is (graph name, nodes, start label)
built for the step it should go on to, so chain() builds them last to first, and adds them in that order too, so
every "@" reference to the next segment's first step already exists when a segment is built.
By the time a segment runs, UI_MessageTargetActorName holds the item's name: the add step sets it, and the ammo
guard in front of the add wrote it a moment before."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))

FILE = "GetPouchContent"
STEP, AFTER = "Event0", "Event83"
ADD = "EventTriggerAddOrRemovePouchContent"
NAME_SLOT = "UI_MessageTargetActorName"


def check(romfs):
    """Refuses a game whose GetPouchContent Event0 isn't the pouch add going on to Event83."""
    from romtools import Romfs
    from evfl import Evfl
    fc = Evfl(Romfs(romfs, os.path.join(HERE, "original")).read(f"Event/EventFlow/{FILE}.bfevfl.zs")).flowcharts[0]
    e = next((x for x in fc["events"] if x["name"] == STEP), None)
    if e is None or e["type"] != "action" or fc["actors"][e["actor"]]["actions"][e["action"]] != ADD:
        raise RuntimeError(f"{FILE} {STEP} is no longer the pouch add")
    if e.get("next") in (None, 0xFFFF) or fc["events"][e["next"]]["name"] != AFTER:
        raise RuntimeError(f"{FILE} {STEP} no longer goes on to {AFTER}")


def chain(romfs, builders):
    """Plan "events" ops for the segments, in run order. Each builder is f(next) -> (graph, nodes, start), `next`
    being the "@" reference its last steps go on to. Returns (ops, [(graph, start, next step name)] in run order)."""
    if not builders:
        return [], []
    check(romfs)
    ops, order, nxt = [], [], AFTER
    for build in reversed(builders):
        graph, nodes, start = build(f"@{nxt}")
        ops.append({"file": FILE, "flowchart": FILE, "add_graph": graph, "nodes": nodes, "start": start})
        order.insert(0, (graph, start, nxt))
        nxt = f"{graph}_{start}"
    ops.append({"file": FILE, "flowchart": FILE, "event": STEP, "next": nxt})
    return ops, order


def name_checks(names, yes, no, label="is"):
    """Nodes asking whether the item just added is one of `names`: yes -> `yes`, none of them -> `no`."""
    n = {}
    for k, a in enumerate(names):
        n[f"{label}{k}"] = {"actor": "GameDataActor", "query": "EventQueryIsGameDataString64",
                            "params": {"GameDataName": NAME_SLOT, "Index": -1, "Value": a},
                            "cases": {0: yes, 1: f"{label}{k + 1}" if k + 1 < len(names) else no}}
    return n


def next_of(fc, e):
    evs = fc["events"]
    return evs[e["next"]]["name"] if e is not None and e.get("next", 0xFFFF) < len(evs) else None


def verify_chain(fc, order):
    """[problem] unless Event0 leads into the first segment and each segment's start is there."""
    bad = []
    by = {e["name"]: e for e in fc["events"]}
    want = f"{order[0][0]}_{order[0][1]}" if order else AFTER
    if next_of(fc, by.get(STEP)) != want:
        bad.append(f"{FILE} {STEP} goes on to {next_of(fc, by.get(STEP))}, not {want}")
    for graph, start, _ in order:
        if f"{graph}_{start}" not in by:
            bad.append(f"{FILE}: {graph}_{start} missing")
    return bad

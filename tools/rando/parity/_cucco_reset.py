"""Anju's Cuccos come back out every time you come back to Kakariko after her quest, at their first spots, in every
seed (story plugin). OOTRR does the same, always on.
TODO: not seen in game yet.

What the game does (read from the flows):
- Handing in the Cuccos (Minigame_CatchCucco:RewardFlow) sets Npc_Hylia_049_Child_IsCompleted and stamps the time
  (CatchCucco_ElapsedTime). The first time she gives her item, every time after a Red Rupee
  (MiniGame_CatchCucco_IsCompleted, which nothing clears), so a second round can't hand the item out twice.
- Two copies of the reset: Kakariko's own arrival (Dm_SY_BancChangeGo:Dm_SY_BancChangeGo_KakarikoVillage) and
  Minigame_CatchCucco:CatchCucco_ResetTimeCheck (the running man's race and the Death Mountain owl call it). With
  the quest done, each one waits for 72 in-game hours (EventQueryCheckElapsedTime), then lets the Cuccos out of the
  pen, clears the quest, rolls new spots for them (EventTriggerMiniGameCatchCuccoPositionLottery) and sets the
  challenge back to Ready.

What this changes: in both copies the wait and the new spots get bypassed, so the reset runs on every return and the
Cuccos stand where they first stood. That's what you'd expect after handing them in, and you can always grab one to
glide with (the logic never needs one, so nothing else changes)."""

FLOWS = {  # flow file: (the wait, the reset's first step, the new spots, the step after them)
    "Minigame_CatchCucco": ("Event137", "Event140", "Event39", "Event141"),
    "Dm_SY_BancChangeGo": ("Event165", "Event167", "Event170", "Event168"),
}
ENTRIES = {"Minigame_CatchCucco": "CatchCucco_ResetTimeCheck",
           "Dm_SY_BancChangeGo": "Dm_SY_BancChangeGo_KakarikoVillage"}
DONE = "Npc_Hylia_049_Child_IsCompleted"
WAIT = "GameDataActor.EventQueryCheckElapsedTime"
LOTTERY = "ChallengeSystemActor.EventTriggerMiniGameCatchCuccoPositionLottery"
RESET = ["action GameDataActor.EventTriggerSetGameDataBoolArrayAllOnce",  # the Cuccos out of the pen
         "action GameDataActor.EventTriggerSetGameDataBool",  # the quest cleared
         "action ChallengeSystemActor.EventExecuteRollbackChallengeStep"]  # the challenge back to Ready


def world_plan(settings, world):
    ops = []
    for f, (wait, reset, lottery, after) in FLOWS.items():
        ops += [{"file": f, "flowchart": f, "event": wait, "bypass": reset},
                {"file": f, "flowchart": f, "event": lottery, "bypass": after}]
    return {"events": ops, "_verify_plugins": ["_cucco_reset"]}


def UNTESTED(settings):
    return ["Anju's Cuccos back out at their first spots on every return to Kakariko after her quest"]


def _walk(fc, start, done):
    """The steps a run from step index `start` takes with the quest done or not: [kind], with "WAIT" / "LOTTERY" for
    the steps this bypasses and "?" for a query it doesn't expect."""
    from parity._story_build import describe, flat
    path, i = [], start
    for _ in range(200):
        if i is None or i >= len(fc["events"]):
            return path
        e = fc["events"][i]
        kind = describe(fc, e)
        if kind.startswith("query "):
            if kind.endswith(WAIT):
                path.append("WAIT")
                v = 0
            elif kind.endswith("GameDataActor.EventQueryIsGameDataBool") and \
                    flat(e.get("params"), {}).get("GameDataName") == DONE:
                v = 0 if done else 1
            else:
                return path + ["?" + kind]
            i = next((c["next"] for c in e.get("cases") or [] if c["value"] == v), None)
            continue
        if kind.endswith(LOTTERY):
            path.append("LOTTERY")
        elif kind not in ("fork", "join"):
            path.append(kind)
        i = e.get("next")
    return path + ["loop"]


def verify(patch, plan, romfs):
    """[problem]: in both patched copies of the reset, a run with the quest done lets the Cuccos out, clears the
    quest and sets the challenge back with no wait and no new spots, and a run without it does none of that."""
    import os
    import romtools
    from evfl import Evfl
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    fs = romtools.Romfs(romfs, os.path.join(here, "original"), [patch])
    bad = []
    for f, entry in ENTRIES.items():
        fc = next(x for x in Evfl(fs.read(f"Event/EventFlow/{f}.bfevfl.zs")).flowcharts if x["name"] == f)
        start = fc["entry_points"][entry]["main"]
        done, fresh = _walk(fc, start, True), _walk(fc, start, False)
        if "WAIT" in done or "LOTTERY" in done or any(k.startswith("?") for k in done) or \
                [k for k in done if k in RESET] != RESET:
            bad.append(f"_cucco_reset: {f}:{entry} with the quest done runs {done}")
        if any(k in RESET for k in fresh):
            bad.append(f"_cucco_reset: {f}:{entry} resets before the quest is done: {fresh}")
    return bad

"""Story cutscene skips (remake_skip_story). Part of extras_story.

What's cut, and what's left behind so the world still knows it happened:
- Each dungeon's ending scenes that only show something (the Deku Tree's last words and death, Link leaving the
  forest, the Gorons celebrating, Ruto at the fountain, the sages waking up, the forest and Kakariko after their
  temples, Lake Hylia refilling). Their transitions in Dm_SY_BancChange_EscapeDungeon become a write of the scene's
  played flag, which is all those scenes leave (a few maps read the flags, like the lake's water and the birds on
  Death Mountain). Back-to-back scenes are cut as one run. The scenes that hand over a reward stay, and so do the
  quest steps and flags around them.
  The Kakariko scene after the Fire Temple is also the only step of the village's boot event that waits for the
  load, so it keeps a load wait and a fade-in. Without them the change to the Chamber of Sages comes too early and
  Link stands frozen at the village entrance. The well's flashback in the burning village is the same.
- Zelda and Impa riding out of the castle as you reach the drawbridge. The Ocarina still waits in the moat and Zelda's
  song still plays when you pick it up.
- The white screen after each medallion in the Chamber of Sages: the wait, the sage's parting lines and the wait
  after them. The medallion is given before, and the flag the Forest and Fire ones write after still is.
- The child Temple of Time: its first-entry scene and the Master Sword discovery start a new file played, with the
  first-time light shaft gone.
- The long scenes around the ones that hand something over: Saria's farewell on the bridge, the Deku Tree's speech,
  Ganondorf in the Sacred Realm and Rauru's speech after the first Master Sword draw, Kakariko burning and the well's
  flashback, waking up grown in the Temple of Time, Zelda's reveal and Ganondorf taking her around the Light Arrows,
  and the sages gathering after the last of them wakes. Each is a timeline that only shows things (the data builder checks every action it has), and the scene that
  gives (Saria's gift, the Deku Tree opening up, the Light Medallion, Sheik's lesson, the Light Arrows) still plays.
  Kakariko's two scenes set the clock (midnight, then 22:00), so the skip sets it the same way.
- The owls. The ones a story scene plays (the first one in Hyrule Field, the one at Zora's River, the Lost Woods ones)
  are cut the same way, and the ones that stop Link by themselves (Hyrule Field near the castle, toward Gerudo Valley
  and toward Lake Hylia, Zora's River) start a new file played. The flight owls on Death Mountain and at Lake Hylia
  still talk when you go up to them.
- The talks after a gift that only explain it: the Silver Scale's lecture, Malon about her egg, Anju about hers, Talon
  about his milk. The gift and everything written around it stay. The Kokiri shop's shield lesson starts a new file
  heard.
- The story scenes inside the dungeons. A new file starts with the state they leave: Darunia gone from the Fire
  Temple with the boss door chained and its smoke off, Ruto gone from the Water Temple, child Nabooru never in the
  Spirit Temple and its crawl tunnel always open (the game shuts it while the quest waits for her meeting). The quest
  step each scene moved on is asked for where the scene was (Darunia's door, the songs that move the water, the
  Silver Gauntlets chest), only while the quest isn't past it. The scene after that chest is cut but not marked
  played, so the owl's goodbye that waits for it never sends the other owls away. Rauru's speech about the barriers in
  Ganon's Castle is cut like the dungeon endings.
The steps and flags come from data/rando/extras_story_data.json (_extras_story_build.py STORY_SKIP, STORY_DUNGEONS).
"""
import json
import os

from parity import _story_conditions as C

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
GRAPH_START = "w0"


def _flag(scene, nxt):
    return {"actor": "GameDataActor", "action": "EventTriggerSetGameDataBool",
            "params": {"GameDataName": f"HavePlayedEvent.{scene}", "Index": -1, "Value": True}, "next": nxt}


def runs(cut, steps):
    """[(first step, [(step, scene), ...], the step after the run)] for every cut step something outside the cut
    reaches. A run follows the cut steps' own next steps, so back-to-back scenes go together."""
    out = []
    for step in cut:
        if all(kind == "next" and where in cut for kind, where, _ in steps[step]["preds"]):
            continue  # only reached from another cut step, which skips past it
        run, cur = [], step
        while cur in cut:
            run.append((cur, cut[cur]))
            cur = steps[cur]["next"]
        out.append((step, run, cur))
    return out


def _past(exp, yes, no):
    """A step asking whether an expression flag (a quest's IsAfter) is true: case 0 yes, case 1 no."""
    return {"actor": "GameDataActor", "query": "EventQueryIsGameDataBoolExp", "params": {"GameDataName": exp},
            "cases": {0: yes, 1: no}}


RUTO_GRAPH = "Rando_Extras_RutoStep"


def dungeon_plan(h, defaults, boolexp, d, events):
    """The story scenes inside the Fire, Water and Spirit Temples (_extras_story_build.py STORY_DUNGEONS): the
    new-file state their scenes leave, Nabooru and the crawl tunnel's expressions, and each scene's quest step asked
    for where the scene was, guarded so it never moves back. Returns the read-back record."""
    dd = d["story_skip"]["dungeons"]
    for flag, v in dd["new_file"].items():
        defaults[flag] = v
    for exp, v in dd["always"].items():  # x or not x / x and not x: the same whatever the save holds
        boolexp[exp] = C.TRUE if v else C.TRUE[:3] + [[C.AND]]
    for x in dd["steps"].values():
        if d["gamedata"][x["guard"]]["type"] != "BoolExp":
            raise RuntimeError(f"extras_story: {x['guard']} isn't an expression flag")
    fire, water, spirit = dd["steps"]["fire"], dd["steps"]["water"], dd["steps"]["spirit"]
    # Darunia's door: his scene is played from the start, so the door ends there. GetBossKey first, unless past it.
    h.pre_hook(fire["file"], fire["door"], {"g": _past(fire["guard"], "NEXT", f"@{fire['step']}")}, "g")
    # the songs that move the water: after the scene, Ruto's Step07 unless past it
    fc = d["hooks"][water["file"]]["flowchart"]
    events.append({"file": water["file"], "flowchart": fc, "add_graph": RUTO_GRAPH, "start": "g", "nodes": {
        "g": _past(water["guard"], None, "s"), "s": {"copy": water["step"], "next": None}}})
    events += [{"file": water["file"], "flowchart": fc, "event": song, "next": f"{RUTO_GRAPH}_g"}
               for song in water["songs"]]
    # after the Silver Gauntlets chest: the flow's two writes, then Step07 unless past it (and its progress window)
    w0, w1 = spirit["writes"]
    h.pre_hook(spirit["file"], spirit["scene"], {
        "w0": {"copy": w0, "next": "w1"}, "w1": {"copy": w1, "next": "g"},
        "g": _past(spirit["guard"], None, f"@{spirit['step']}")}, "w0")
    return {"new_file": dict(dd["new_file"]), "always": dict(dd["always"]),
            "steps": {k: {n: x[n] for n in x} for k, x in dd["steps"].items()}}


def plan(h, defaults, d, events, boolexp):
    """Adds the hooks (extras_story Hooks h), the medallion scenes' routes (to `events`), the new-file defaults and
    the expression flags. Returns the read-back record."""
    sk = d["story_skip"]
    rb = {"files": {f: dict(c) for f, c in sk["files"].items()}, "runs": [], "owls": [], "medals": {}}
    rb["dungeons"] = dungeon_plan(h, defaults, boolexp, d, events)
    for base, m in sk["medals"].items():
        events.append({"file": base, "flowchart": m["flowchart"], "event": m["boots"], "next": m["to"]})
        rb["medals"][base] = {"flowchart": m["flowchart"], "boots": m["boots"], "to": m["to"]}
    for base, t in sk["talks"].items():
        events += [{"file": base, "flowchart": t["flowchart"], "event": step, "bypass": t["to"]}
                   for step, _line in t["steps"]]
        rb.setdefault("talks", {})[base] = {"flowchart": t["flowchart"], "steps": [list(x) for x in t["steps"]]}
    for file, cut in sk["files"].items():
        steps = d["hooks"][file]["steps"]
        waits = sk["load_wait"].get(file, [])
        replays = (sk.get("replay") or {}).get(file, {})
        for first, run, after in runs(cut, steps):
            nodes = {}
            for i, (step, scene) in enumerate(run):
                nxt = f"w{i + 1}" if i + 1 < len(run) else "end"
                for k, r in enumerate(replays.get(step, [])):  # what the scene sets that lasts (its clock)
                    nodes[f"r{i}_{k}"] = dict(r, next=nxt, new_actor=True)
                    nxt = f"r{i}_{k}"
                    rb.setdefault("replays", []).append([file, step, r["action"], r["params"]])
                nodes[f"w{i}"] = _flag(scene, nxt)
                if step in waits:  # the boot event's own wait for the load, then the screen back in
                    nodes[f"w{i}"]["next"] = f"load{i}"
                    nodes[f"load{i}"] = {"actor": "UISystemActor", "action": "EventWaitCloseLoadingFade",
                                         "params": {"IsWaitEnd": True}, "next": f"fade{i}"}
                    nodes[f"fade{i}"] = {"copy": sk["fade_in"][file], "next": nxt}
            for n in nodes.values():
                if n.get("next") == "end":
                    n["next"] = f"@{after}" if after else None
            h.pre_hook(file, first, nodes, GRAPH_START)
            if after:  # another part may stand in front of that step: go on wherever the last cut scene would have
                at = f"Rando_Extras_{first}_h{len(h.pre[(file, first)]) - 1}_"
                events += [{"file": file, "flowchart": d["hooks"][file]["flowchart"], "event": at + lab,
                            "next_of": run[-1][0]} for lab, n in nodes.items() if n.get("next") == f"@{after}"]
            rb["runs"].append({"file": file, "first": first, "scenes": [s for _, s in run], "after": after,
                               "last": run[-1][0]})
    for flag in [f"HavePlayedEvent.{owl}" for owl in sk["owls"]] + list(sk["new_file"]):
        defaults[flag] = True
        rb["owls"].append(flag)
    return rb


def lands(name, step):
    """A link to step `step`: the step, or the first step of a hook graph in front of it. The story plugin and this
    one each put hooks in front of steps, and a link to a step the other one hooks goes through those hooks
    (story.Plan.assemble)."""
    return name == step or (name or "").startswith((f"Rando_Story_{step}_", f"Rando_Extras_{step}_"))


def _walk(fc):
    """Indices of every step reachable from the flowchart's entry points (next, cases, forks and their joins)."""
    seen, todo = set(), [ep["main"] for ep in fc["entry_points"].values()]
    while todo:
        i = todo.pop()
        if i is None or i >= len(fc["events"]) or i in seen:
            continue
        seen.add(i)
        e = fc["events"][i]
        for k in ("next", "join"):
            if e.get(k) is not None:
                todo.append(e[k])
        todo += [c["next"] for c in e.get("cases") or []]
        todo += list(e.get("forks") or [])
    return seen


WAITS = ("EventWaitCloseLoadingFade", "EventTransition", "EventEventFadeIn", "EventWaitFrame")


def _unwaited(fc, start):
    """How many paths from a step reach a level change with nothing on the way that waits (a load wait, a scene, a
    fade-in, a call)."""
    count, todo, steps = 0, [(start, False, frozenset())], 0
    while todo and steps < 4000:
        i, waited, seen = todo.pop()
        steps += 1
        while i is not None and i < len(fc["events"]) and i not in seen:
            seen, e = seen | {i}, fc["events"][i]
            act = fc["actors"][e["actor"]]["actions"][e["action"]] if e["type"] == "action" else e["type"]
            waited = waited or act in WAITS or act == "subflow"
            if "ReserveBancChange" in act:
                count += not waited
                break
            if e["type"] == "switch":
                todo += [(c["next"], waited, seen) for c in e.get("cases") or []]
                break
            if e["type"] == "fork":
                todo += [(b, waited, seen) for b in e.get("forks") or []]
                i = e.get("join")
                continue
            i = e.get("next")
    return count


def _verify_dungeons(fs, rb, romfs):
    """The dungeon scenes' part of verify: each guard sits where the plan put it and leads where it should, the
    kidnapping scene plays from nowhere, and a new file starts with the scenes' state and the two fixed expressions."""
    from romtools import byml_load, murmur3_32
    from evfl import Evfl
    from parity._story_build import newest, flat
    bad = []

    def load(file):
        rel, _ = newest(romfs, file)
        return next(f for f in Evfl(fs.read(rel)).flowcharts if f["name"] == file)

    def at(fc, i):
        return fc["events"][i] if i is not None and i < len(fc["events"]) else None

    def what(fc, e):
        if e is None or e.get("actor") is None:
            return None, {}
        a = fc["actors"][e["actor"]]
        kind = a["actions"][e["action"]] if e["type"] == "action" else a["queries"][e["query"]]
        return f"{a['name']}.{kind}", flat(e.get("params"), {})

    def case(fc, e, v):  # a case that ends the flow goes to an empty end step the patcher adds
        got = at(fc, next((c["next"] for c in e.get("cases") or [] if c["value"] == v), None))
        return None if got is None or got["name"].startswith("Rando_CaseEnd") else got

    def guard(fc, e, exp, where):
        m, p = what(fc, e)
        if m != "GameDataActor.EventQueryIsGameDataBoolExp" or p.get("GameDataName") != exp:
            bad.append(f"story skip: {fc['name']}: {where} leads to {m} {p}, not the {exp} guard")
            return None
        return e

    def is_step(fc, e, quest, step):
        m, p = what(fc, e)
        return m == "ChallengeSystemActor.EventExecuteProgressChallengeStep" and             (p.get("ChallengeName"), p.get("StepName")) == (quest, step)
    s = rb["steps"]
    x = s["fire"]
    fc = load(x["file"])
    door = next((e for e in fc["events"] if e["type"] != "switch"
                 and what(fc, at(fc, e.get("next")))[1].get("GameDataName") == x["guard"]), None)
    g = guard(fc, at(fc, door.get("next")) if door else None, x["guard"], "Darunia's door")
    if g is not None and not (lands((case(fc, g, 0) or {}).get("name"), x["door"])
                              and lands((case(fc, g, 1) or {}).get("name"), x["step"])):
        bad.append(f"story skip: {x['file']}: Darunia's door guard doesn't lead to {x['door']} / {x['step']}")
    x = s["water"]
    fc = load(x["file"])
    by = {e["name"]: e for e in fc["events"]}
    for song in x["songs"]:
        g = guard(fc, at(fc, by[song].get("next")), x["guard"], song)
        if g is not None and (case(fc, g, 0) is not None or not is_step(fc, case(fc, g, 1), x["file"], "Step07")
                              or at(fc, case(fc, g, 1).get("next")) is not None):
            bad.append(f"story skip: {x['file']}: {song}'s guard doesn't ask for Step07 alone")
    x = s["spirit"]
    fc = load(x["file"])
    by = {e["name"]: e for e in fc["events"]}
    e = at(fc, by["Event64"].get("next"))  # the Silver Gauntlets chest's item scene
    for w in x["writes"]:
        if what(fc, e) != what(fc, by[w]):
            bad.append(f"story skip: {x['file']}: after the chest comes {what(fc, e)}, not {w}'s write")
            break
        e = at(fc, e.get("next"))
    else:
        g = guard(fc, e, x["guard"], "the chest's writes")
        if g is not None and (case(fc, g, 0) is not None or not lands((case(fc, g, 1) or {}).get("name"), x["step"])):
            bad.append(f"story skip: {x['file']}: the chest's guard doesn't lead to {x['step']} alone")
    scene = flat(by[x["scene"]].get("params"), {}).get("EventName")
    if any(what(fc, fc["events"][i]) == ("EventSystemActor.EventTransition", flat(by[x["scene"]].get("params"), {}))
           for i in _walk(fc)):
        bad.append(f"story skip: {x['file']} still plays {scene}")
    gd, _ = byml_load(fs.read("GameData/GameDataList.Product.110.byml.zs"), allow_big=True)
    index = {e["Hash"]: (t, e) for t, rows in gd["Data"].items() if t != "Bool64bitKey" for e in rows}
    bad += [f"story skip: {f} doesn't start {v} on a new file" for f, v in rb["new_file"].items()
            if index.get(murmur3_32(f), (None, {}))[1].get("DefaultValue") is not v]
    x = murmur3_32("Sequence_IsChildhood")
    for f, v in rb["always"].items():
        got = [[int(n) for n in step] for step in index.get(murmur3_32(f), (None, {}))[1].get("Values") or []]
        if got != [[0, x], [0, x], [5], [4 if v else 3]]:
            bad.append(f"story skip: {f} isn't always {v}")
    return bad


def verify(patch, rb, romfs):
    """Reads the story skip back from a built patch: no reachable step plays a cut scene, a reachable step writes each
    one's played flag, no entry reaches a level change without the wait the game's own had, and the owls' flags are on
    for a new file."""
    import sys
    sys.path.insert(0, os.path.join(HERE, "tools"))
    from romtools import Romfs, byml_load, murmur3_32
    from evfl import Evfl
    from parity._story_build import newest, flat
    fs, vanilla = Romfs(romfs, os.path.join(HERE, "original"), [patch]), Romfs(romfs, os.path.join(HERE, "original"))
    bad = []
    for file, cut in rb["files"].items():
        rel, _ = newest(romfs, file)
        if not os.path.exists(os.path.join(patch, rel)):
            bad.append(f"story skip: {rel} not in the patch")
            continue
        fc = next(f for f in Evfl(fs.read(rel)).flowcharts if f["name"] == file)
        own = next(f for f in Evfl(vanilla.read(rel)).flowcharts if f["name"] == file)
        bad += [f"story skip: {file}:{n} changes level without waiting for the load (Link would stand frozen)"
                for n, ep in fc["entry_points"].items() if n in own["entry_points"]
                and _unwaited(fc, ep["main"]) > _unwaited(own, own["entry_points"][n]["main"])]
        played, written, done = set(), set(), set()
        for i in _walk(fc):
            e = fc["events"][i]
            if e.get("actor") is None or "action" not in e:
                continue
            a = fc["actors"][e["actor"]]
            act, p = f"{a['name']}.{a['actions'][e['action']]}", flat(e.get("params"), {})
            if act == "EventSystemActor.EventTransition" and p.get("EventName") in cut.values():
                played.add(p["EventName"])
            if act == "GameDataActor.EventTriggerSetGameDataBool" and p.get("Value") is True:
                written.add(str(p.get("GameDataName")))
            done.add((act.split(".", 1)[1], json.dumps(p, sort_keys=True)))
        bad += [f"story skip: {file} still plays {s}" for s in sorted(played)]
        ev = {e["name"]: e for e in fc["events"]}
        for r in rb["runs"]:
            if r["file"] != file or not r["after"]:
                continue
            last = r["last"]
            ends = [e for n, e in ev.items() if n.startswith(f"Rando_Extras_{r['first']}_") and e.get("next") is not None
                    and e["next"] == ev[last].get("next")]
            if not ends:
                bad.append(f"story skip: {file}: the cut from {r['first']} doesn't go on where {last} does")
        bad += [f"story skip: {file}: nothing writes HavePlayedEvent.{s}" for s in sorted(cut.values())
                if f"HavePlayedEvent.{s}" not in written]
        for f, step, action, params in rb.get("replays") or []:
            if f == file and not any(a == action and all(json.loads(q).get(k) == v for k, v in params.items())
                                     for a, q in done):
                bad.append(f"story skip: {file}: {step}'s cut doesn't do {action} {params} again")
    for base, m in (rb.get("medals") or {}).items():
        _, versions = newest(romfs, base)
        for v in versions:
            rel = f"Event/EventFlow/{v}"
            if not os.path.exists(os.path.join(patch, rel)):
                bad.append(f"story skip: {rel} not in the patch")
                continue
            fc = next(f for f in Evfl(fs.read(rel)).flowcharts if f["name"] == m["flowchart"])
            e = next(x for x in fc["events"] if x["name"] == m["boots"])
            nxt = e.get("next")
            got = fc["events"][nxt]["name"] if nxt is not None and nxt < len(fc["events"]) else None
            if got != m["to"]:
                bad.append(f"story skip: {v} {m['boots']} leads to {got}, not {m['to']}")
    for base, t in (rb.get("talks") or {}).items():
        _, versions = newest(romfs, base)
        for v in versions:
            rel = f"Event/EventFlow/{v}"
            if not os.path.exists(os.path.join(patch, rel)):
                bad.append(f"story skip: {rel} not in the patch")
                continue
            fc = next(f for f in Evfl(fs.read(rel)).flowcharts if f["name"] == t["flowchart"])
            said = {fc["events"][i]["name"] for i in _walk(fc)}
            bad += [f"story skip: {v} still says {line} ({step})" for step, line in t["steps"] if step in said]
    if rb.get("dungeons"):
        bad += _verify_dungeons(fs, rb["dungeons"], romfs)
    if rb.get("owls"):
        gd, _ = byml_load(fs.read("GameData/GameDataList.Product.110.byml.zs"), allow_big=True)
        index = {e["Hash"]: e for t, rows in gd["Data"].items() if t == "Bool" for e in rows}
        bad += [f"story skip: {f} isn't on for a new file" for f in rb["owls"]
                if index.get(murmur3_32(f), {}).get("DefaultValue") is not True]
    return bad

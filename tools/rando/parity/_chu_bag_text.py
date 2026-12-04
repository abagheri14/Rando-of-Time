"""free_bombchu_drops' text (parity/_chu_bag.py runs it): the Bombchu Bag's own get window, and the bowling prize
lines naming a Purple Rupee while you don't have the bag.

usage: python tools/rando/parity/_chu_bag_text.py     every message, as markup, and whether it fits its window

The get window. OoTR's first Bombchu pack says "You found a Bombchu Bag! It has some Bombchus inside! Find more in
tall grass." We say the same, in every language the game ships. The sentences are mine, with the game's own words
for Bombchus in that language (Krabbelminen, missiles teigneux, bombuchus, radiomine...). With remake_limited_ammo
there are no Bombchu drops, so the "tall grass" sentence is left out.
How it's hooked: every way an item gets its window (chests through DisplayGetByActorName, held-up pickups, gifts,
shop buys) goes through GetPouchContent's OpenGetWindow. That asks EventQueryCheckUIMessageTargetActorName which
kind of window the item gets (Event60), and case 0 is the plain one, DefaultGetMessage (Event21: the item's
GetMessage, then its GetCaption). Case 0 now asks two things first: is the window for a Bombchu pack
(UI_MessageTargetActorName, the same name Event60 just read), and is IsGet.Item_Bombchu still false. Both yes: our
message, then the pack's own caption, then the window's own end (Event113). Anything else goes on to Event21. Every
vanilla path shows the window before it adds the item (_dungeons_text has the list), so "not owned yet" is the first
pack. A path that added the pack first would just show the plain "You got Bombchus!" window.

The bowling lines. With the bowling Bombchus unshuffled, the first win is a Purple Rupee until you have the bag
(_chu_bag.bowling_ops). The attendant's three lines about that prize (Talk_37 "the prize for winning will be...
Bombchus!", Talk_36 and Talk_73 "the Bombchu prize") get a twin each that says "The prize: Purple Rupee!" in honest
NPC rewards' own frame (parity/_prize_text.py), with the game's name for it. Each of the three talks asks
IsGet.Item_Bombchu first and says the twin without the bag. The vanilla text comes from data/rando/prize_text.json,
which first run builds from the player's game.
None of this has been tried in the game yet."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, os.path.join(HERE, "tools", "rando"))

SETTING = "free_bombchu_drops"
YES, NO = 0, 1
OWNED = "IsGet.Item_Bombchu"

# The get window
MSBT = "EventFlowMsg/Dm_SY_Get.msbt"
MSG = "EventFlowMsg/Dm_SY_Get:{}"
LABEL, LABEL_QUIET = "Rando_ChuBag_Get", "Rando_ChuBag_GetNoDrops"  # with and without the "tall grass" sentence
GET_FLOW, GET_SWITCH, GET_PLAIN, GET_END = "GetPouchContent", "Event60", "Event21", "Event113"
GET_TALK, GET_CAPTION = "Event16", "Event18"  # DefaultGetMessage's two talks
GRAPH_GET = "Rando_ChuBag_Window"
TARGET = "UI_MessageTargetActorName"
PACKS = ("Item_BombchuBundle_Small", "Item_BombchuBundle_Medium", "Item_BombchuBundle_Large", "Item_Bombchu") + tuple(
    f"Shop_BombchuBundle_0{i}" for i in range(1, 9))


def _ruby(kanji, reading):
    """A Japanese ruby tag (the reading over the kanji), the way the game writes them."""
    r = reading.encode("utf-8")
    return "{tag:0,0," + struct.pack("<HH", len(kanji), len(r)).hex() + r.hex() + "}" + kanji


_MI = _ruby("見", "み")
# "[...]" is the highlight and "|" starts a new line (OoTR's own breaks). Kinds: the bag, what's inside, where more are.
_EN = ("You found a [Bombchu Bag]!", "It has some [Bombchus] inside!", "Find more in tall grass.")
SENTENCES = {
    "USen": _EN, "EUen": _EN,
    "EUde": ("Du hast eine [Krabbelminen-Tasche] gefunden!", "Darin sind ein paar [Krabbelminen]!",
             "Mehr findest du im hohen Gras."),
    "EUfr": ("Vous avez trouvé un [sac de missiles teigneux] !", "Il contient quelques [missiles teigneux] !",
             "Vous en trouverez d'autres dans les hautes herbes."),
    "USfr": ("Vous avez trouvé un [sac de missiles bombchus]!", "Il contient quelques [missiles bombchus]!",
             "Vous en trouverez d'autres dans les hautes herbes."),
    "EUes": ("¡Has encontrado un [saco de bombuchus]!", "¡Lleva algunos [bombuchus] dentro!",
             "Encontrarás más entre la hierba alta."),
    "USes": ("¡Encontraste un [saco de bombchus]!", "¡Trae algunos [bombchus] adentro!",
             "Encontrarás más entre el pasto alto."),
    "EUit": ("Hai trovato un [portaradiomine]!", "Contiene alcune [radiomine]!", "Altre si trovano nell'erba alta."),
    "EUnl": ("Je hebt een [Bombchuzak] gevonden!", "Er zitten wat [Bombchu's] in!", "Je vindt er meer in het hoge gras."),
    "EUpl": ("Znalazłeś [sakwę na myszobomby]!", "Jest w niej kilka [myszobomb]!",
             "Więcej znajdziesz w wysokiej trawie."),
    "EUru": ("Вы нашли [мешок для бомбышей]!", "В нём есть несколько [бомбышей]!",
             "Ещё их можно найти в высокой траве."),
    "USpt": ("Você encontrou uma [bolsa de roebombas]!", "Ela tem algumas [roebombas] dentro!",
             "Encontre mais na grama alta."),
    "JPja": (f"[ボムチュウ{_ruby('袋', 'ぶくろ')}]を {_MI}つけた！",
             f"{_ruby('中', 'なか')}に [ボムチュウ]が {_ruby('入', 'はい')}っている！",
             f"{_ruby('高', 'たか')}い {_ruby('草', 'くさ')}むらで もっと {_MI}つかるぞ！"),
    "KRko": ("[찍폭탄 주머니]를 발견했다!", "안에 [찍폭탄]이 들어 있다!", "높은 풀숲에서 더 찾을 수 있다."),
    "CNzh": ("找到了[炸弹鼠袋]！", "里面装着一些[炸弹鼠]！", "在高高的草丛里还能找到更多。"),
    "TWzh": ("找到了[炸彈鼠袋]！", "裡面裝著一些[炸彈鼠]！", "在高高的草叢裡還能找到更多。"),
}

# The bowling lines (the Bombchus prize's three, parity/_prize_text.py ENTRIES)
BOWL_FLOW = "MiniGame_BombchuBowling"
BOWL_MSBT = "EventFlowMsg/Npc_Hylia_067_Shop_Child.msbt"
BOWL_LINES = ("Talk_37", "Talk_36", "Talk_73")
BOWL_PRIZE = "Rupees (50)"  # what the prize is without the bag (_chu_bag.BOWL_RUPEE, Obj_Rupee_Purple)
BOWL_ACTOR = "Obj_Rupee_Purple"


def bowl_label(label):
    return f"Rando_ChuBag_{label}"


def _dt():
    from parity import _dungeons_text
    return _dungeons_text


def langs():
    from parity import _archipelago_text as at
    if set(SENTENCES) != set(at.LANGS):
        raise RuntimeError(f"{SETTING}: the Bombchu Bag's message misses a language")
    return at.LANGS


def messages():
    """{label: {lang: markup}}: the Bombchu Bag's window with and without the drops sentence."""
    dt = _dt()
    out = {LABEL: {}, LABEL_QUIET: {}}
    for lang in langs():
        bag, inside, grass = SENTENCES[lang]
        out[LABEL][lang] = dt.layout(f"{bag}|{inside}|{grass}", lang)
        out[LABEL_QUIET][lang] = dt.layout(f"{bag}|{inside}", lang)
    return out


def window_ops(drops):
    """(text ops, event ops) for the Bombchu Bag's get window."""
    label = LABEL if drops else LABEL_QUIET
    text = [{"lang": lang, "file": MSBT, "label": label, "markup": m, "add": True, "note": SETTING}
            for lang, m in sorted(messages()[label].items())]
    nodes = {}
    for k, name in enumerate(PACKS):
        nodes[f"is{k}"] = {"actor": "GameDataActor", "query": "EventQueryIsGameDataString64", "new_actor": True,
                           "params": {"GameDataName": TARGET, "Index": -1, "Value": name},
                           "cases": {YES: "own", NO: f"is{k + 1}" if k + 1 < len(PACKS) else f"@{GET_PLAIN}"}}
    nodes["own"] = {"actor": "GameDataActor", "query": "EventQueryIsGameDataBool", "new_actor": True,
                    "params": {"GameDataName": OWNED, "Index": -1}, "cases": {YES: f"@{GET_PLAIN}", NO: "msg"}}
    nodes["msg"] = {"copy": GET_TALK, "params_over": {"MessageId": MSG.format(label)}, "next": "cap"}
    nodes["cap"] = {"copy": GET_CAPTION, "next": f"@{GET_END}"}
    events = [{"file": GET_FLOW, "flowchart": GET_FLOW, "add_graph": GRAPH_GET, "nodes": nodes, "start": "is0",
               "note": SETTING}]
    return text, events


def check_window(fc):
    """The vanilla get window is still what window_ops expects (raises if not)."""
    from parity import _chu_bag as cb
    sw = cb._event(fc, GET_SWITCH)
    case0 = next((c for c in sw.get("cases") or [] if c["value"] == 0), None)
    plain = cb._event(fc, GET_PLAIN)
    talk, cap = cb._event(fc, GET_TALK), cb._event(fc, GET_CAPTION)
    if cb._what(fc, sw) != "EventQueryCheckUIMessageTargetActorName" or case0 is None or \
            fc["events"][case0["next"]]["name"] != GET_PLAIN or plain.get("entry_point") != "DefaultGetMessage" or \
            fc["events"][plain["next"]]["name"] != GET_END or \
            cb._params(talk).get("MessageId") != MSG.format("GetMessage") or \
            cb._params(cap).get("MessageId") != MSG.format("GetCaption"):
        raise RuntimeError(f"{SETTING}: {GET_FLOW}'s plain get window isn't Event60 case 0 -> DefaultGetMessage "
                           "(game update?)")
    return sw


def bowl_texts():
    """{label of ours: {lang: markup}}: each Bombchu prize line as "The prize: Purple Rupee!" (_prize_text)."""
    from parity import _prize_text as pt, extras_hints
    X = pt._X()
    msgs = pt.data()["messages"]
    out = {}
    for lb in BOWL_LINES:
        rec = msgs[f"{BOWL_MSBT}:{lb}"]
        layout = [pt.F("prize")]
        out[bowl_label(lb)] = {
            lang: pt.compose(vanilla, rec["en_pages"], layout, layout,
                             lambda x, _l=lang: pt._page(pt._frame_text(
                                 x[0], None, X.LANG[_l], extras_hints.item_name(BOWL_PRIZE, _l, actor=BOWL_ACTOR)),
                                 _l))
            for lang, vanilla in sorted(rec["langs"].items())}
    return out


def bowl_ops(romfs):
    """(text ops, event ops): each of the attendant's Bombchu prize talks says its Purple Rupee twin without the bag."""
    from parity import _chu_bag as cb
    fc = cb._flow(romfs, BOWL_FLOW)
    want = {f"{BOWL_MSBT[:-5]}:{lb}": lb for lb in BOWL_LINES}
    talks = [e for e in fc["events"] if cb._what(fc, e) == "EventTalk" and cb._params(e).get("MessageId") in want]
    if sorted(want[cb._params(e)["MessageId"]] for e in talks) != sorted(BOWL_LINES):
        raise RuntimeError(f"{SETTING}: {BOWL_FLOW} doesn't say each of {', '.join(BOWL_LINES)} once (game update?)")
    events = []
    for e in sorted(talks, key=lambda x: x["name"]):
        lb = want[cb._params(e)["MessageId"]]
        nxt = fc["events"][e["next"]]["name"] if isinstance(e.get("next"), int) else None
        graph = f"Rando_ChuBag_{lb}"
        nodes = {"own": cb._owned(f"@{e['name']}", "say"),
                 "say": {"copy": e["name"], "params_over": {"MessageId": f"{BOWL_MSBT[:-5]}:{bowl_label(lb)}"},
                         "next": f"@{nxt}" if nxt else None}}
        events.append({"file": BOWL_FLOW, "flowchart": BOWL_FLOW, "add_graph": graph, "nodes": nodes, "start": "own",
                       "note": SETTING})
        events += cb._reroute(fc, BOWL_FLOW, e, f"{graph}_own")
    text = [{"lang": lang, "file": BOWL_MSBT, "label": lb, "markup": m, "add": True, "note": SETTING}
            for lb, per in sorted(bowl_texts().items()) for lang, m in sorted(per.items())]
    return text, events


def plan(romfs, drops, bowl):
    """(text ops, event ops) for a seed: the get window always, the bowling lines with the bowling swap."""
    from parity import _chu_bag as cb
    fc = cb._flow(romfs, GET_FLOW)
    check_window(fc)
    text, events = window_ops(drops)
    events += cb._reroute(fc, GET_FLOW, cb._event(fc, GET_PLAIN), f"{GRAPH_GET}_is0")
    if bowl:
        t, e = bowl_ops(romfs)
        text += t
        events += e
    return text, events


def verify(fs, fc_of, rb):
    """[problem] reading the text back: our labels in every language, word for word, fitting their window, and the
    steps that say them reached from the game's own."""
    import msbt
    from parity import _chu_bag as cb
    dt = _dt()
    bad = []
    label = LABEL if rb.get("drops") else LABEL_QUIET
    want = {(MSBT, label): messages()[label]}
    if rb.get("bowl"):
        want.update({(BOWL_MSBT, lb): per for lb, per in bowl_texts().items()})
    for lang in langs():
        files = msbt.read_archive(fs, lang)
        cache = {}
        for (f, lb), per in want.items():
            m = cache.setdefault(f, msbt.Msbt(files[f]))
            if lb not in m.labels:
                bad.append(f"{SETTING}: {lang} {f} has no {lb}")
            elif m.markup(lb) != per[lang]:
                bad.append(f"{SETTING}: {lang} {f}:{lb} isn't the planned text")
            elif f == MSBT:
                bad += [f"{SETTING}: {p}" for p in dt.box_problems(lb, lang, m.markup(lb))]
    get = fc_of(GET_FLOW)
    sw = next(e for e in get["events"] if e["name"] == GET_SWITCH)
    case0 = next(c for c in sw["cases"] if c["value"] == 0)
    if get["events"][case0["next"]]["name"] != f"{GRAPH_GET}_is0":
        bad.append(f"{SETTING}: {GET_FLOW} {GET_SWITCH}'s plain window doesn't check for the Bombchu Bag first")
    if rb.get("bowl"):
        bowl = fc_of(BOWL_FLOW)
        for lb in BOWL_LINES:
            if not cb._graph_runs(bowl, f"Rando_ChuBag_{lb}", "own"):
                bad.append(f"{SETTING}: the bowling attendant's {lb} doesn't check for the Bombchu Bag")
    return bad


def main():
    from parity import _archipelago_text as at
    dt = _dt()
    bad = []
    for lb, per in messages().items():
        for lang, m in sorted(per.items()):
            print(f"== {lb} {lang}\n{m}")
            bad += dt.box_problems(lb, lang, m)
    for lang in at.LANGS:
        for s in SENTENCES[lang]:
            if any(not at.drawable(c, lang) for c in dt.TAG.sub("", s).replace("[", "").replace("]", "")):
                bad.append(f"{lang}: {s!r} has a character the font can't draw")
    print("\n".join(bad) or "every message fits its window")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

"""free_bombchu_drops: OoTR's "Add Bombchu Bag and Drops", made for the remake.

OoTR's rule, from its own settings text: the first Bombchu pack you find is the Bombchu Bag, holding that pack's
Bombchus. After that Bombchus drop from grass, pots, crates and enemies, and you can buy them. The carpet merchant
only sells his (unshuffled) Bombchus once you have the bag, and Bombchu Bowling's Bombchu prize turns into a Purple
Rupee without it. In logic a Bombchus item works with no Bomb Bag (OoTR's has_bombchus / found_bombchus), and the
vendored OoTR already does that part.

The remake ties Bombchus to the bomb bag. Item_Bombchu's PouchContentParam (and its PouchActorInfo row) take their
limit from MaxNumGameData "Bomb", and every bomb bag's ExpansionMaxNumActor raises Item_Bomb and Item_Bombchu together.
It also fills your Bombchus when you get a bag while you have some (ActorFullOnlyIfIsGetWhenGetBag). So with no bomb
bag a Bombchus chest gave 0. With free_bombchu_drops on we change that:
- capacity: Bombchus get a limit of their own, OoTR's 50 (FixedMaxNum, the way Magic Beans get 10). That's in the 11
  packs holding Item_Bombchu's PouchContentParam and in the Item_Bombchu and Shop_BombchuBundle_03 rows. The six bomb
  bag files and rows only raise bombs now. "Has the Bombchu Bag" is IsGet.Item_Bombchu, which the engine sets on the
  first Bombchu pouch add, so the first pack is the bag.
- drops: the game's drop tables know a Bombchu kind already. Type is murmur3 "Bombchu", and main's drop enum lists
  Hp, Mp, ArrowOrDekuSeed, DekuStick, DekuNut, Bomb, Bombchu, Insect, Fairy... But no table uses it. In the three
  tables that drop bombs at random, half of the Bomb weight goes to Bombchus:
    - DropTable_ResourceSupply_00 (pots, grass, crates, small rocks and trees, 26 packs). Its unused Deku Stick entry
      (weight 0) becomes the Bombchu entry, so the file keeps its size.
    - DropTable_Enemy_Bomb_00 (Amos, Beamos) and DropTable_LowLevelEnemy_02 (Baby Dodongos, red Bubbles, Spikes, red
      Tektites). These get a Bombchu entry at the end.
  The puzzle supplies (DropTable_Obj_Bomb*) and the rooms before the bosses keep their bombs. I expect the game to
  skip a Bombchu drop until you have Bombchus, the way it skips bombs before a Bomb Bag, but nobody has seen it yet.
  With remake_limited_ammo the tables stay as they are: that turns bomb drops into green rupees, and a Bombchu drop
  would be one too. The logic then wants a Bombchu buy as well (extras_qol, STRICT_HELPER).
- shops: DisplayShop's SelectItem_CheckAvailable is where the game asks for the bullet bag before seeds and the
  quiver before arrows. When you pick a Shop_BombchuBundle_* shelf it asks IsGet.Item_Bombchu first. Without it, the
  shelf gets the game's own "I'd love to sell ya this, but..." (NotAvailableTalk). Deals never show those shelves
  (shops.DEAL_AVOID), so a shuffled Bombchus item in a deal still sells.
- carpet merchant: unshuffled (shuffle_expensive_merchants off), he only sells his Bombchus once you have the bag.
  Say yes to his pitch without it and he gives his own "you are lacking in the space to hold any more" line
  (Npc_Hylia_044_Adult Talk_06), the way he does when your Bombchus are full. Shuffled, he sells his item to anyone,
  like OoTR.
- Bombchu Bowling: with remake_shuffle_bowling_bombchus off, the first win's Bombchus (MiniGame_BombchuBowling
  Event309) are a Purple Rupee if you don't have the bag. remake_bombchu_bowling has two modes for this:
    - bomb_bag: opens with either bag (OoTR's in-game rule)
    - bombchu_bag: opens with the Bombchu Bag only
  Both are in parity/_bombchu.py. The remake has no bowling Bomb prize (its later wins are the bomb bags, the heart
  piece and red rupees), so OoTR's 4th-prize Purple Rupee has nothing to change.
- text (parity/_chu_bag_text.py): the first pack's get window says it's the Bombchu Bag, in OoTR's words, and the
  bowling attendant's Bombchu prize lines say "The prize: Purple Rupee!" while you don't have the bag.
"""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))

SETTING = "free_bombchu_drops"
CAPACITY = 50  # OoTR's Bombchu limit
CHU = "Item_Bombchu"
OWNED = f"IsGet.{CHU}"
SHARED = "Bomb"
POUCH_INFO = "RSDB/PouchActorInfo.Product.111.rstbl.byml.zs"
CHU_PARAM = "Component/PouchContentParam/Item_Bombchu.game__component__PouchContentParam.bgyml"
CHU_ROWS = ("Item_Bombchu", "Shop_BombchuBundle_03")
LIMIT_KEYS = ("MaxNumGameData", "SmallBagActor")
BAG_FILE = "GameParameter/ExpansionMaxNumActor/Item_BombBag_{}.game__actor__ExpansionMaxNumActor.bgyml"
BAG_TIERS = ("Small", "Medium", "Large")
BAG_ROWS = tuple(f"{k}_BombBag_{t}" for t in BAG_TIERS for k in ("Item", "Pouch"))
FILL = "ActorFullOnlyIfIsGetWhenGetBag"

BOMB_T, CHU_T, STICK_T = 3237216321, 2565786591, 4192551701  # murmur3 "Bomb", "Bombchu", "DekuStick"
TABLE = "Drop/DropSubTable/{}.game__drop__DropSubTable.bgyml"
SPARE = "DropTable_ResourceSupply_00"  # its Deku Stick entry has weight 0
APPEND = ("DropTable_Enemy_Bomb_00", "DropTable_LowLevelEnemy_02")

SHOP_FLOW, SHOP_ENTRY, SHOP_NO = "DisplayShop", "SelectItem_CheckAvailable", "Event333"
SHELVES = tuple(f"Shop_BombchuBundle_0{i}" for i in range(1, 9))
SELECTED = "Shop_SelectItemName"
MERCHANT = "Npc_Hylia_044_Adult"
MERCHANT_SALE, MERCHANT_TALK = "Event3", "Event16"
MERCHANT_FULL = "EventFlowMsg/Npc_Hylia_044_Adult:Talk_06"
BOWL_FLOW, BOWL_PRIZE, BOWL_CHUS, BOWL_RUPEE = ("MiniGame_BombchuBowling", "Event309", "Item_BombchuBundle_Medium",
                                                "Obj_Rupee_Purple")
GRAPH_SHOP, GRAPH_MERCHANT, GRAPH_BOWL = "Rando_ChuBag_Shop", "Rando_ChuBag_Merchant", "Rando_ChuBag_Bowl"
YES, NO = 0, 1
NOTE = SETTING
# remake_limited_ammo with this on: no Bombchu drops, so like bombs (extras_qol's buys) a refill needs a buy too
HELPER = "has_bombchus"
HELPER_WAS = ("(free_bombchu_drops and found_bombchus) or (not free_bombchu_drops and can_refill_bombchus and "
              "Bomb_Bag)")
STRICT_HELPER = ("(free_bombchu_drops and found_bombchus and can_refill_bombchus) or (not free_bombchu_drops and "
                 "can_refill_bombchus and Bomb_Bag)")


def on(settings):
    return bool(getattr(settings, SETTING, False))


def _work(actor):
    return f"Work/Actor/{actor}.engine__actor__ActorParam.gyml"


def _fs(romfs, patch=None):
    import romtools
    return romtools.Romfs(romfs, os.path.join(HERE, "original"), [patch] if patch else [])


def _file(fs, pack, inner):
    import romtools
    files = romtools.sarc_files(fs.read(pack))
    if inner not in files:
        raise RuntimeError(f"{SETTING}: {pack} has no {inner}")
    return romtools.byml_load(files[inner], allow_big=True)[0]


def _packs(romfs, inner, want=None):
    import packpaths
    packs = list(packpaths.index(romfs).get(inner) or [])
    if not packs or (want is not None and len(packs) != want):
        raise RuntimeError(f"{SETTING}: {len(packs)} packs hold {inner}, not {want or 'any'}")
    return packs


def capacity_ops(romfs):
    """(packs ops, byml ops): Bombchus get their own limit and the bomb bags stop raising them."""
    import romtools
    fs = _fs(romfs)
    packs = []
    chu_packs = _packs(romfs, CHU_PARAM, 11)
    p = _file(fs, chu_packs[0], CHU_PARAM)
    if p.get("MaxNumGameData") != SHARED or not p.get("SmallBagActor") or "FixedMaxNum" in p:
        raise RuntimeError(f"{SETTING}: {CHU_PARAM} doesn't share the {SHARED} limit any more (game update?)")
    packs.append({"pack": chu_packs, "file": CHU_PARAM, "remove": list(LIMIT_KEYS), "set": {"FixedMaxNum": CAPACITY},
                  "note": f"{SETTING}: Bombchus hold {CAPACITY} of their own"})
    for t in BAG_TIERS:
        f = BAG_FILE.format(t)
        bag_packs = _packs(romfs, f, 2)
        b = _file(fs, bag_packs[0], f)
        if b.get("Actor") != [_work("Item_Bomb"), _work(CHU)] or b.get(FILL) != _work(CHU):
            raise RuntimeError(f"{SETTING}: {f} doesn't raise bombs and Bombchus together (game update?)")
        packs.append({"pack": bag_packs, "file": f, "set": {"Actor": [_work("Item_Bomb")]}, "remove": [FILL],
                      "note": f"{SETTING}: the Bomb Bag ({t}) raises bombs only"})
    rows = {r.get("__RowId"): r for r in romtools.byml_load(fs.read(POUCH_INFO))[0]}
    delete, sets = [], {}
    for r in CHU_ROWS:
        row = rows.get(r) or {}
        if row.get("MaxNumGameData") != SHARED or not row.get("SmallBagActor"):
            raise RuntimeError(f"{SETTING}: {POUCH_INFO} row {r} doesn't share the {SHARED} limit (game update?)")
        delete += [f"[__RowId={r}].{k}" for k in LIMIT_KEYS]
        sets[f"[__RowId={r}].FixedMaxNum"] = CAPACITY
    for r in BAG_ROWS:
        row = rows.get(r) or {}
        if row.get("ExpansionMaxNumActor") != f"{_work('Item_Bomb')},{_work(CHU)}" or row.get(FILL) != _work(CHU):
            raise RuntimeError(f"{SETTING}: {POUCH_INFO} row {r} doesn't raise bombs and Bombchus (game update?)")
        delete.append(f"[__RowId={r}].{FILL}")
        sets[f"[__RowId={r}].ExpansionMaxNumActor"] = _work("Item_Bomb")
    byml = [{"file": POUCH_INFO, "delete_keys": delete, "set": sets, "note": f"{SETTING}: the Bombchu Bag"}]
    return packs, byml


def _halves(w):
    """(what stays Bomb, what goes to Bombchus) of a Bomb weight."""
    return w - w // 2, w // 2


def drop_ops(romfs, hero=False):
    """Packs ops moving half of the random Bomb weight to Bombchus (module doc). With hero (no_collectible_hearts) the
    lists we write keep that setting's green rupees in place of hearts. Its own edits come first in the plan
    (_drops_hearts.py) and our whole-list sets would put the hearts back."""
    fs = _fs(romfs)
    ops = []
    f = TABLE.format(SPARE)
    packs = _packs(romfs, f)
    items = _file(fs, packs[0], f)["Items"]
    bomb = [i for i, e in enumerate(items) if e.get("Type") == BOMB_T]
    spare = [i for i, e in enumerate(items) if e.get("Type") == STICK_T and e.get("DropProbability") == 0]
    if len(bomb) != 1 or len(spare) != 1 or any(e.get("Type") == CHU_T for e in items):
        raise RuntimeError(f"{SETTING}: {SPARE} isn't one Bomb entry and an unused Deku Stick entry (game update?)")
    stay, chus = _halves(items[bomb[0]]["DropProbability"])
    ops.append({"pack": packs, "file": f, "note": f"{SETTING}: Bombchu drops",
                "set": {f"Items.{bomb[0]}.DropProbability": stay, f"Items.{spare[0]}.Type": CHU_T,
                        f"Items.{spare[0]}.DropProbability": chus}})
    for t in APPEND:
        f = TABLE.format(t)
        packs = _packs(romfs, f)
        items = _file(fs, packs[0], f)["Items"]
        bomb = [i for i, e in enumerate(items) if e.get("Type") == BOMB_T]
        if len(bomb) != 1 or any(e.get("Type") == CHU_T for e in items) or not items[bomb[0]]["DropProbability"]:
            raise RuntimeError(f"{SETTING}: {t} doesn't drop bombs once (game update?)")
        stay, chus = _halves(items[bomb[0]]["DropProbability"])
        new = [dict(e) for e in items]
        new[bomb[0]]["DropProbability"] = stay
        new.append(dict(items[bomb[0]], Type=CHU_T, DropProbability=chus))
        if hero:
            from parity import _drops_hearts
            for path, actor in _drops_hearts.table_sets({"Items": items}).items():
                _, i, key = path.split(".")
                new[int(i)][key] = actor
        ops.append({"pack": packs, "file": f, "set": {"Items": new}, "note": f"{SETTING}: Bombchu drops"})
    return ops


def _flow(romfs, base):
    from evfl import Evfl
    from parity._story_build import newest
    rel, _ = newest(romfs, base)
    return next(f for f in Evfl(_fs(romfs).read(rel)).flowcharts if f["name"] == base)


def _event(fc, name):
    e = next((x for x in fc["events"] if x["name"] == name), None)
    if e is None:
        raise RuntimeError(f"{SETTING}: {fc['name']} has no {name}")
    return e


def _params(e):
    from parity._story_build import flat
    return flat(e.get("params"), {})


def _what(fc, e):
    a = fc["actors"][e["actor"]] if "actor" in e else None
    if a is None:
        return None
    return a["actions"][e["action"]] if e["type"] == "action" else a["queries"][e["query"]] if e["type"] == "switch" \
        else None


def _owned(yes, no):
    return {"actor": "GameDataActor", "query": "EventQueryIsGameDataBool", "new_actor": True,
            "params": {"GameDataName": OWNED, "Index": -1}, "cases": {YES: yes, NO: no}}


def _reroute(fc, base, event, to):
    """Ops pointing everything that leads to `event` at `to`."""
    import progressive
    out = []
    for kind, where, k in progressive.predecessors(fc, event):
        op = {"file": base, "flowchart": base, "next": to, "note": SETTING}
        if kind == "entry":
            op["entry"] = where
        else:
            op["event"] = where
            if kind in ("case", "fork"):
                op[kind] = k
        out.append(op)
    if not out:
        raise RuntimeError(f"{SETTING}: nothing leads to {base} {event['name']}")
    return out


def shop_ops(romfs):
    """A Bombchu shelf asks for the Bombchu Bag first (module doc)."""
    fc = _flow(romfs, SHOP_FLOW)
    ep = fc["entry_points"].get(SHOP_ENTRY)
    if ep is None:
        raise RuntimeError(f"{SETTING}: {SHOP_FLOW} has no {SHOP_ENTRY}")
    first = fc["events"][ep["main"]]
    no = _event(fc, SHOP_NO)
    nxt = fc["events"][no["next"]] if isinstance(no.get("next"), int) else None
    if _what(fc, first) != "EventQueryCheckShopSelectItemName" or _what(fc, no) != "EventTriggerShopItemSelect" \
            or nxt is None or nxt.get("entry_point") != "NotAvailableTalk":
        raise RuntimeError(f"{SETTING}: {SHOP_FLOW} {SHOP_ENTRY} isn't the item check with a not-available end")
    nodes = {}
    for k, name in enumerate(SHELVES):
        nodes[f"is{k}"] = {"actor": "GameDataActor", "query": "EventQueryIsGameDataString64", "new_actor": True,
                           "params": {"GameDataName": SELECTED, "Index": -1, "Value": name},
                           "cases": {YES: "own", NO: f"is{k + 1}" if k + 1 < len(SHELVES) else f"@{first['name']}"}}
    nodes["own"] = _owned(f"@{first['name']}", f"@{SHOP_NO}")
    return [{"file": SHOP_FLOW, "flowchart": SHOP_FLOW, "add_graph": GRAPH_SHOP, "nodes": nodes, "start": "is0",
             "note": SETTING},
            {"file": SHOP_FLOW, "flowchart": SHOP_FLOW, "entry": SHOP_ENTRY, "next": f"{GRAPH_SHOP}_is0",
             "note": SETTING}]


def merchant_ops(romfs):
    """The unshuffled carpet merchant sells his Bombchus with the bag only (module doc)."""
    fc = _flow(romfs, MERCHANT)
    sale, talk = _event(fc, MERCHANT_SALE), _event(fc, MERCHANT_TALK)
    p = _params(sale)
    if sale["type"] != "subflow" or sale.get("entry_point") != "SimpleShopRoot" or \
            p.get("ActorName") != "Shop_BombchuBundle_01" or p.get("FullofPouche_MessageId") != MERCHANT_FULL:
        raise RuntimeError(f"{SETTING}: {MERCHANT} {MERCHANT_SALE} isn't his Bombchu sale")
    if _what(fc, talk) != "EventTalk" or _params(talk).get("ChoiceNumber") != 2:
        raise RuntimeError(f"{SETTING}: {MERCHANT} {MERCHANT_TALK} isn't his yes/no pitch")
    # His pitch is a yes/no. "No" goes on to his own sale, which says his "no" line. "Yes" without the bag plays the
    # same steps as SimpleShopRoot's full-pouch path: Link's nod, then Sub_ShopCancel with his Talk_06.
    nodes = {"ask": {"actor": "GameSystemActor", "query": "EventQueryTalkChoice2", "new_actor": True,
                     "cases": {0: "own", 1: f"@{MERCHANT_SALE}"}},
             "own": _owned(f"@{MERCHANT_SALE}", "nod"),
             "nod": {"actor": "Player_Event", "action": "EventPlayerPlayASForFlowchart", "next": "full",
                     "params": {"ASCommand": "EvtTalkYes", "IsWaitEnd": True, "UseAnmDriven": False, "IsAllSlot": False,
                                "KeepOneTimeAnm": False, "ForceFadeFrame": -1.0, "ClothWarpMode": 0}},
             "full": {"call": "SimpleShop:Sub_ShopCancel", "params": {"MessageId": MERCHANT_FULL}, "next": None}}
    return [{"file": MERCHANT, "flowchart": MERCHANT, "add_graph": GRAPH_MERCHANT, "nodes": nodes, "start": "ask",
             "note": SETTING}] + _reroute(fc, MERCHANT, sale, f"{GRAPH_MERCHANT}_ask")


def bowling_ops(romfs):
    """The unshuffled first bowling win is a Purple Rupee without the bag (module doc)."""
    fc = _flow(romfs, BOWL_FLOW)
    prize = _event(fc, BOWL_PRIZE)
    if prize["type"] != "subflow" or _params(prize).get("ReveiveItem") != BOWL_CHUS \
            or not isinstance(prize.get("next"), int):
        raise RuntimeError(f"{SETTING}: {BOWL_FLOW} {BOWL_PRIZE} isn't the Bombchus hand-over")
    after = fc["events"][prize["next"]]["name"]
    nodes = {"own": _owned(f"@{BOWL_PRIZE}", "rupee"),
             "rupee": {"copy": BOWL_PRIZE, "params_over": {"ReveiveItem": BOWL_RUPEE}, "next": f"@{after}"}}
    return [{"file": BOWL_FLOW, "flowchart": BOWL_FLOW, "add_graph": GRAPH_BOWL, "nodes": nodes, "start": "own",
             "note": SETTING}] + _reroute(fc, BOWL_FLOW, prize, f"{GRAPH_BOWL}_own")


def plan(settings, romfs):
    """(plan sections, read-back) for a seed with free_bombchu_drops on."""
    from parity import shops
    remake = getattr(settings, "remake", None) or {}
    packs, byml = capacity_ops(romfs)
    drops = not remake.get("remake_limited_ammo", False)
    if drops:
        packs += drop_ops(romfs, bool(getattr(settings, "no_collectible_hearts", False)))
    events = shop_ops(romfs)
    merchant = not getattr(settings, "shuffle_expensive_merchants", False)
    if merchant:
        events += merchant_ops(romfs)
    bowl = not shops.shuffle_bowling(settings)
    if bowl:
        events += bowling_ops(romfs)
    from parity import _chu_bag_text
    text, more = _chu_bag_text.plan(romfs, drops, bowl)  # the bag's get window, the bowling's Purple Rupee lines
    rb = {"drops": drops, "merchant": merchant, "bowl": bowl}
    return {"packs": packs, "byml": byml, "events": events + more, "text": text}, rb


def _graph_runs(fc, graph, first):
    """Whether the flowchart holds `graph`'s first step and a step of the game leads to it (the graph's own entry
    point doesn't count)."""
    import progressive
    hit = next((e for e in fc["events"] if e["name"] == f"{graph}_{first}"), None)
    return hit is not None and any(not (kind == "entry" and where == graph)
                                   for kind, where, _k in progressive.predecessors(fc, hit))


def verify(patch, rb, romfs):
    """[problem] reading free_bombchu_drops back from a built patch."""
    import romtools
    from evfl import Evfl
    from parity._story_build import newest
    bad = []
    fs = _fs(romfs, patch)
    for pk in _packs(romfs, CHU_PARAM, 11):
        p = _file(fs, pk, CHU_PARAM)
        if p.get("FixedMaxNum") != CAPACITY or any(p.get(k) for k in LIMIT_KEYS):
            bad.append(f"{SETTING}: {pk} {CHU_PARAM} has no limit of its own")
    for t in BAG_TIERS:
        f = BAG_FILE.format(t)
        for pk in _packs(romfs, f, 2):
            b = _file(fs, pk, f)
            if b.get("Actor") != [_work("Item_Bomb")] or FILL in b:
                bad.append(f"{SETTING}: {pk} {f} still raises Bombchus")
    rows = {r.get("__RowId"): r for r in romtools.byml_load(fs.read(POUCH_INFO))[0]}
    for r in CHU_ROWS:
        if rows[r].get("FixedMaxNum") != CAPACITY or any(k in rows[r] for k in LIMIT_KEYS):
            bad.append(f"{SETTING}: {POUCH_INFO} row {r} has no limit of its own")
    for r in BAG_ROWS:
        if rows[r].get("ExpansionMaxNumActor") != _work("Item_Bomb") or FILL in rows[r]:
            bad.append(f"{SETTING}: {POUCH_INFO} row {r} still raises Bombchus")
    for t in (SPARE,) + APPEND:
        f = TABLE.format(t)
        for pk in _packs(romfs, f):
            items = _file(fs, pk, f)["Items"]
            n = sum(1 for e in items if e.get("Type") == CHU_T and e.get("DropProbability"))
            if n != (1 if rb["drops"] else 0):
                bad.append(f"{SETTING}: {pk} {t} has {n} Bombchu drop entries")
    def fc(base):
        rel, _ = newest(romfs, base)
        return next(f for f in Evfl(fs.read(rel)).flowcharts if f["name"] == base)
    shop = fc(SHOP_FLOW)
    if shop["events"][shop["entry_points"][SHOP_ENTRY]["main"]]["name"] != f"{GRAPH_SHOP}_is0":
        bad.append(f"{SETTING}: {SHOP_FLOW} {SHOP_ENTRY} doesn't ask for the Bombchu Bag")
    if rb["merchant"] and not _graph_runs(fc(MERCHANT), GRAPH_MERCHANT, "ask"):
        bad.append(f"{SETTING}: the carpet merchant sells without the Bombchu Bag")
    if rb["bowl"] and not _graph_runs(fc(BOWL_FLOW), GRAPH_BOWL, "own"):
        bad.append(f"{SETTING}: the bowling's Bombchus come without the Bombchu Bag")
    from parity import _chu_bag_text
    bad += _chu_bag_text.verify(fs, fc, rb)
    return bad


UNTESTED_TEXT = ("free_bombchu_drops (Bombchus hold 50 of their own, Bombchu drops from pots, grass, crates and some "
                 "enemies, chu shelves and the carpet merchant want the bag, the bowling's Bombchus are a Purple "
                 "Rupee without it and the attendant says so, the first pack's window says Bombchu Bag)")

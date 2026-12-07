"""Map icons only for the checks you can get right now.

The map tracker (native_tracker.py) shows a check's icon while its expression flag is true. This adds "and it's in
logic" to that expression: the seed's own logic, worked out when the seed is made and written as expression flags
over what the game saves (each check's got flag, the Gold Skulltula token count, max hearts, Triforce Pieces). Get
what a check needs and its icon shows up. The game works that out itself, there's no code per check.

How it's worked out: every rule of the seed's world (OoTR's logic, parsed by RuleParser) runs once on symbolic
items. "Has the Hookshot" turns into "a check holding a Progressive Hookshot is got", ands and ors build on that,
and a fixpoint over the regions (both ages, day and night, like OoTR's Search) gives each region its reach and each
check its own rule. Getting more never takes a check out of logic, so the formulas are kept as one shared decision
graph (a monotone BDD, each node "lo or (atom and hi)"). A check is "its room's reach and its own rule", so a room's
reach is written once for all its checks. A couple thousand checks come to a few thousand short expressions that
point at each other (opcode 10), children before parents.
Items count the way the tracker's logic server counts them (tools/tracker/logic_server.py, the same object): the
starting items, the items at got checks, and the world's fixed contents (events, drops, shop stock) wherever
they can be reached. Things the game counts itself (Gold Skulltula tokens, hearts, Triforce Pieces) are the game's
count, what you've actually picked up. So the map and the tracker app agree.

  python tools/rando/logic_map.py SEED_FOLDER [samples]   check a generated seed's map logic against the logic server
"""
import ast
import collections
import contextlib
import copy
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXP_NAME = "RandoLogic_{:04d}"
INLINE = 6  # a node this short (expression steps) goes into the expressions that use it instead of one of its own
AGES = ("child", "adult")
# BoolExp opcodes (make_patch "add_boolexp")
BOOL, AND, OR, NOT, ARRAY, EXP, INT_GT, INT_CONST = 0, 3, 4, 5, 8, 10, 19, 16
# Our references to the logic's parts: an expression like EXP, with its slot in the map code's memory as a third
# value, so the game works each part out once every few frames instead of once for every way down to it
# (parity/_native_tracker_code.MEMO). The game's own expressions never use 13.
MEMO_EXP = 13
MEMO_SLOTS = 4095  # _native_tracker_code.MEMO_SLOTS


class LogicError(Exception):
    pass


def install():
    """Makes OoTR's rule parser keep each rule's tree on the rule (rule._tree), so this can run it symbolically.
    Needs to be in before the world's rules are parsed. Nothing else changes."""
    import RuleParser
    cls = RuleParser.Rule_AST_Transformer
    if getattr(cls.make_access_rule, "keeps_tree", False):
        return
    original = cls.make_access_rule

    def make_access_rule(self, body):
        rule = original(self, body)
        if getattr(rule, "_tree", None) is None:
            rule._tree = body
        return rule
    make_access_rule.keeps_tree = True
    cls.make_access_rule = make_access_rule


def snapshot(world):
    """Keeps the world's rules and placed items as they are before the fill, which is as far as the tracker's logic
    server rebuilds a seed. Later, OoTR's hints add rules that aren't logic (a hinted location "needs" its Gossip
    Stone read, so the hints can't lock you out) and put events on the stones."""
    rules = {("Location", loc.name): (loc.access_rule, list(loc.access_rules)) for loc in world.get_locations()}
    for region in world.regions:
        for ex in region.exits:
            rules[("Entrance", ex.name)] = (ex.access_rule, list(ex.access_rules))
    world.remake_logic_snapshot = {"rules": rules,
                                   "items": {loc.name: loc.item for loc in world.get_locations() if loc.item}}


def wanted(settings, cfg):
    """Whether the map shows only in-logic checks. Not with No Logic (everything is), and not in a multiworld,
    where items come from other games."""
    return getattr(settings, "logic_rules", None) != "none" and not cfg.get("remake_archipelago")


# The decision graph
class Graph:
    """Monotone BDD. Node 0 is false, 1 true, any other n is "lo[n] or (atom var[n] and hi[n])". var is the atom's
    position in the order (smaller is nearer the top); atoms[pos] is its key."""

    def __init__(self, atoms=()):
        self.var, self.lo, self.hi = [1 << 30, 1 << 30], [0, 1], [0, 1]
        self.uniq, self.memo = {}, {}
        self.atoms, self.pos = [], {}
        for a in atoms:
            self.atom(a)

    def atom(self, key):
        """The node "atom key is true"."""
        p = self.pos.get(key)
        if p is None:
            p = self.pos[key] = len(self.atoms)
            self.atoms.append(key)
        return self.mk(p, 0, 1)

    def mk(self, v, lo, hi):
        if lo == hi:
            return lo
        k = (v, lo, hi)
        n = self.uniq.get(k)
        if n is None:
            n = self.uniq[k] = len(self.var)
            self.var.append(v)
            self.lo.append(lo)
            self.hi.append(hi)
        return n

    @staticmethod
    def _quick(op, a, b):
        if op == AND:
            if a == 0 or b == 0:
                return 0
            if a == 1:
                return b
            if b == 1 or a == b:
                return a
        else:
            if a == 1 or b == 1:
                return 1
            if a == 0:
                return b
            if b == 0 or a == b:
                return a
        return None

    def apply(self, op, a, b):
        """a AND b / a OR b (op AND or OR). Iterative, a path can be as long as there are atoms."""
        var, lo, hi, memo = self.var, self.lo, self.hi, self.memo
        out, todo = [], [(0, a, b)]
        while todo:
            step, x, y = todo.pop()
            if step == 0:
                r = self._quick(op, x, y)
                if r is None:
                    if x > y:
                        x, y = y, x
                    r = memo.get((op, x, y))
                if r is not None:
                    out.append(r)
                    continue
                vx, vy = var[x], var[y]
                v = vx if vx < vy else vy
                todo.append((1, x, y))
                todo.append((0, hi[x] if vx == v else x, hi[y] if vy == v else y))
                todo.append((0, lo[x] if vx == v else x, lo[y] if vy == v else y))
            else:
                h, lw = out.pop(), out.pop()
                v = min(var[x], var[y])
                r = memo[(op, x, y)] = self.mk(v, lw, h)
                out.append(r)
        return out[0]

    def nodes(self, roots):
        """The nodes under roots, children before parents."""
        seen, order = set(), []
        for r in roots:
            todo = [(r, False)]
            while todo:
                n, done = todo.pop()
                if n <= 1 or (n in seen and not done):
                    continue
                if done:
                    order.append(n)
                    continue
                seen.add(n)
                todo.append((n, True))
                todo.append((self.hi[n], False))
                todo.append((self.lo[n], False))
        return order

    def support(self, n, memo):
        """The atoms (positions) node n depends on."""
        for m in self.nodes([n]):
            if m not in memo:
                memo[m] = memo.get(self.lo[m], frozenset()) | memo.get(self.hi[m], frozenset()) | {self.var[m]}
        return memo.get(n, frozenset())

    def copy_into(self, other, roots):
        """{node: node in other} for roots and everything under them (other may order the atoms differently)."""
        out = {0: 0, 1: 1}
        for n in self.nodes(roots):
            x = other.atom(self.atoms[self.var[n]])
            out[n] = other.apply(OR, out[self.lo[n]], other.apply(AND, x, out[self.hi[n]]))
        return out

    def compose(self, n, sub, memo):
        """Node n with the atoms at the positions in sub swapped for those nodes (memo: one per sub)."""
        if n <= 1:
            return n
        memo.setdefault(0, 0)
        memo.setdefault(1, 1)
        for m in self.nodes([n]):
            if m not in memo:
                x = sub.get(self.var[m])
                x = self.mk(self.var[m], 0, 1) if x is None else x
                memo[m] = self.apply(OR, memo[self.lo[m]], self.apply(AND, x, memo[self.hi[m]]))
        return memo[n]

    def truth(self, n, value):
        """Node n's value with value(atom key) for each atom."""
        seen = {}
        while n > 1:
            v = self.var[n]
            if v not in seen:
                seen[v] = bool(value(self.atoms[v]))
            n = self.hi[n] if seen[v] else self.lo[n]
        return n == 1


class NonMonotone(LogicError):
    pass


class _F:
    """A formula that isn't a plain true or false (a node of the compiler's graph). Using it as a Python bool is an
    error: the rule would need to be run on every inventory instead."""
    __slots__ = ("n",)

    def __init__(self, n):
        self.n = n

    def __bool__(self):
        raise NonMonotone("a rule used an item formula as a plain true/false")

    def __eq__(self, other):
        raise NonMonotone("a rule compared an item formula")

    __hash__ = None


NOARGS = dict(posonlyargs=[], args=[], vararg=None, kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[])


def _thunk(v):
    return ast.Lambda(args=ast.arguments(**NOARGS), body=v)


class _Symbolic(ast.NodeTransformer):
    """A rule's tree with and / or / not / if-else as calls, so they work on formulas (and stay lazy)."""

    def visit_BoolOp(self, node):
        self.generic_visit(node)
        name = "_AND" if isinstance(node.op, ast.And) else "_OR"
        return ast.Call(func=ast.Name(id=name, ctx=ast.Load()), args=[_thunk(v) for v in node.values], keywords=[])

    def visit_UnaryOp(self, node):
        self.generic_visit(node)
        if isinstance(node.op, ast.Not):
            return ast.Call(func=ast.Name(id="_NOT", ctx=ast.Load()), args=[node.operand], keywords=[])
        return node

    def visit_IfExp(self, node):
        self.generic_visit(node)
        return ast.Call(func=ast.Name(id="_IF", ctx=ast.Load()),
                        args=[node.test, _thunk(node.body), _thunk(node.orelse)], keywords=[])


# The compiler
class Compiler:
    """The seed's logic per check: self.check[name], [(reach, rule)] per age it can be got as, its room's reach and
    its own rule (nodes of self.g; any term true means in logic). Kept apart so a room's reach is one formula that
    all its checks share instead of being written into each one. And per drop atom the formulas use, its formula
    (self.fixdefs[atom], a node). srv is a tools/tracker/logic_server.LogicServer: its world, starting items, placed
    items and fixed contents. extra: names of other spots to work out too, the Gossip Stones the map shows (their
    hint needs reading, OoTR's guarantee_hint, on top of their own rule)."""

    def __init__(self, srv, extra=()):
        import RuleParser
        import State
        import world_settings
        from Item import ItemInfo
        from Region import TimeOfDay
        self.srv, self.world, self.State, self.TimeOfDay = srv, srv.world, State.State, TimeOfDay
        self.ItemInfo = ItemInfo
        self.g = Graph()
        self.deficit = world_settings.heart_deficit(self.world.settings)
        sid = ItemInfo.solver_ids
        self.heart_sid = sid.get("Piece_of_Heart")
        # items the game keeps a count of: Gold Skulltula Tokens, Triforce Pieces, and hearts (Pieces of Heart, a
        # container counting 4, read from the max life)
        self.counter = {sid.get("Gold_Skulltula_Token"): "tokens", sid.get("Triforce_Piece"): "triforce",
                        self.heart_sid: "hearts"}
        self.counter.pop(None, None)
        self.souls = getattr(self.world, "remake_enemy_souls", None) or {}
        self.snap = getattr(self.world, "remake_logic_snapshot", None)  # (a filled world: its rules before the fill)
        self.glob = dict(RuleParser.allowed_globals, _AND=self._and, _OR=self._or, _NOT=self._not, _IF=self._if)
        self.kw = RuleParser.kwarg_defaults
        self.sym, self.cache = {}, {}
        self.state = _SymState(self)
        self.fairy = self.world.parser.parse_rule("Fairy")
        self.guarantee = self.world.parser.parse_rule("guarantee_hint")
        self._sources()
        self._fixpoint()
        self.check = {}
        for name, loc in srv.checks:
            self.check[name] = [(1, 1)] if loc is None else self._terms(loc)
        if extra:
            locs = {loc.name: loc for loc in self.world.get_locations()}
            readable = self.call(self.guarantee, None, None, 0)
            for name in extra:
                self.check[name] = [] if name not in locs else self._terms(locs[name], readable)
        self._definitions()

    # formulas
    def node(self, v):
        if isinstance(v, _F):
            return v.n
        return 1 if v else 0

    def norm(self, v):
        if isinstance(v, _F):
            return True if v.n == 1 else False if v.n == 0 else v
        return bool(v)

    def wrap(self, n):
        return True if n == 1 else False if n == 0 else _F(n)

    def f_or(self, a, b):
        return self.wrap(self.g.apply(OR, self.node(self.norm(a)), self.node(self.norm(b))))

    def f_and(self, a, b):
        return self.wrap(self.g.apply(AND, self.node(self.norm(a)), self.node(self.norm(b))))

    def _and(self, *thunks):
        acc = True
        for th in thunks:
            v = self.norm(th())
            if v is False:
                return False
            if v is not True:
                acc = self.f_and(acc, v)
                if acc is False:
                    return False
        return acc

    def _or(self, *thunks):
        acc = False
        for th in thunks:
            v = self.norm(th())
            if v is True:
                return True
            if v is not False:
                acc = self.f_or(acc, v)
                if acc is True:
                    return True
        return acc

    def _not(self, v):
        v = self.norm(v)
        if isinstance(v, _F):
            raise NonMonotone("a rule says 'not' of an item formula")
        return not v

    def _if(self, test, a, b):
        t = self.norm(test)
        if isinstance(t, _F):
            raise NonMonotone("a rule branches on an item formula")
        return a() if t else b()

    def threshold(self, sources, n):
        """At least n from sources [(formula, weight)]."""
        if n <= 0:
            return True
        dp = [True] + [False] * n
        for f, w in sources:
            f = self.norm(f)
            if f is False:
                continue
            new = dp[:]
            for k in range(1, n + 1):
                new[k] = self.f_or(dp[k], self.f_and(dp[max(0, k - w)], f))
            dp = new
        return dp[n]

    def atom(self, key):
        return self.wrap(self.g.atom(key))

    # items
    def _sources(self):
        srv = self.srv
        self.start = collections.Counter({i: v for i, v in enumerate(srv.base) if v})
        self.holders = collections.defaultdict(list)  # solver id -> [(check name, weight)]
        self.fixed = collections.defaultdict(list)  # solver id -> [(location, weight)]
        self.loose = collections.defaultdict(list)  # the game's counted things left where they are (just their most)
        shop = {loc.name for loc in srv.buyable}
        for name in srv.check_names:
            if name in srv.skipped or name in shop:
                continue
            item = srv.placed.get(name)
            if item:
                self._add(self.holders, srv._item(item), name)
        for loc in srv.auto:
            if self.snap is None:
                self._add(self.fixed, loc.item, loc)
            elif loc.name in self.snap["items"]:
                self._add(self.fixed, self.snap["items"][loc.name], loc)
        for loc in srv.buyable:
            self._add(self.fixed, loc.item, loc)
        for loc in srv.counted:
            self._add(self.loose, self.snap["items"].get(loc.name, loc.item) if self.snap else loc.item, loc)
        self.drops = {sid for sid, spots in self.fixed.items() if all(loc.type == "Drop" for loc, _w in spots)}

    def _add(self, table, item, who):
        """Where State.collect puts an item: its own count, its alias (a key ring's keys, a heart container's
        pieces) and a key ring's boss key."""
        if item is None or item.solver_id is None:
            return
        table[item.solver_id].append((who, 1))
        if item.alias and item.alias_id is not None:
            table[item.alias_id].append((who, item.alias[1]))
        if "Small Key Ring" in item.name:
            dungeon = item.name[:-1].split(" (", 1)[1]
            if self.world.keyring_give_bk(dungeon):
                from RulesCommon import escape_name
                table[self.ItemInfo.solver_ids[escape_name(f"Boss Key ({dungeon})")]].append((who, 1))

    def _most(self, sid):
        return self.start[sid] + sum(w for _, w in self.holders.get(sid, [])) + \
            sum(w for _, w in self.fixed.get(sid, [])) + sum(w for _, w in self.loose.get(sid, []))

    def item(self, sid, n=1):
        """Formula: at least n of solver id sid. Items only checks hold are atoms (the map reads them from the
        checks' got flags). Ones also at fixed spots (events, vanilla keys, silver rupees) count wherever those can
        be reached, like OoTR. Drops (a Fairy, Bugs, Nuts...) are an atom of their own, worked out once
        (_definitions): they're wanted all over (a Fairy, everywhere with one-hit KO) and come from dozens of spots,
        so written out in every rule they'd make the map's logic a lot bigger. Things the game counts itself
        (tokens, hearts, Triforce pieces) are its count: the ones you've picked up, like the tracker app
        (logic_server.COUNTED)."""
        if n <= self.start[sid]:
            return True
        if n > self._most(sid):
            return False
        if sid in self.drops:
            return self.atom(("fix", sid, n))  # (what it takes: _definitions)
        if sid in self.fixed:
            self._dep(("D", sid))
            key = (sid, n)
            c = self.cache.get(key)
            if c is not None and c[0] == self.ver[("D", sid)]:
                return c[1]
            f = self.threshold(self._sources_of(sid), n)
            self.cache[key] = (self.ver[("D", sid)], f)
            return f
        if sid in self.counter:
            return self.atom(("count", self.counter[sid], n))
        return self.atom(("item", sid, n))

    def _sources_of(self, sid):
        """[(formula, weight)] an item comes from: starting ones, the checks holding it, its fixed spots (where
        they're in logic so far)."""
        return [(True, 1)] * self.start[sid] + \
            [(self.atom(("got", h)), w) for h, w in self.holders.get(sid, [])] + \
            [(self.loc_f.get(loc.name, False), w) for loc, w in self.fixed[sid]]

    def hearts(self, count):
        """OoTR's heart count: Pieces of Heart // 4 + 3, less the hearts a lower start takes away."""
        return self.item(self.heart_sid, 4 * (count - (3 - self.deficit)))

    # reaching regions
    def _dep(self, key):
        if self.deps is not None:
            self.deps.add(key)

    def reach(self, region, age, tod=0):
        name = region if isinstance(region, str) else region.name
        if age not in AGES:
            a, c = self.reach(name, "adult", tod), self.reach(name, "child", tod)
            return self.f_and(a, c) if age == "both" else self.f_or(a, c)
        if tod:
            self._dep(("T", name, age, tod))
            return self.reach_t.get((name, age, tod), False)
        self._dep(("R", name, age))
        return self.reach_r.get((name, age), False)

    def _symbolic(self, rule):
        k = id(rule)
        if k not in self.sym:
            body = _Symbolic().visit(copy.deepcopy(rule._tree))
            lam = ast.Expression(ast.Lambda(args=ast.arguments(
                posonlyargs=[], args=[ast.arg(arg="state")], vararg=None, kwarg=None, defaults=[],
                kwonlyargs=[ast.arg(arg=a) for a in self.kw],
                kw_defaults=[ast.Constant(v) for v in self.kw.values()]), body=body))
            self.sym[k] = (rule, eval(compile(ast.fix_missing_locations(lam), "<logic_map>", "eval"), self.glob))
        return self.sym[k][1]

    def call(self, rule, spot, age, tod):
        if getattr(rule, "_tree", None) is not None:
            return self._symbolic(rule)(self.state, spot=spot, age=age, tod=tod)
        q = getattr(rule, "__qualname__", "")
        if q.startswith("State."):
            return getattr(self.state, rule.__name__)(spot=spot, age=age, tod=tod)
        try:
            v = rule(self.state, spot=spot, age=age, tod=tod)
        except (TypeError, AttributeError) as e:
            raise LogicError(f"rule {q or rule!r} at {getattr(spot, 'name', spot)} can't be worked out: {e}")
        return v if isinstance(v, _F) else bool(v)

    def rules(self, spot):
        rule, rules = spot.access_rule, spot.access_rules
        if self.snap is not None:
            rule, rules = self.snap["rules"][(type(spot).__name__, spot.name)]
        if getattr(rule, "__qualname__", "") in ("Location._run_rules", "Entrance.add_rule.<locals>.<lambda>"):
            return list(rules)  # (all of them)
        return [rule]

    def spot(self, spot, age, tod=0):
        """A location's or exit's rules for age (and time of day), cached until something they read changes."""
        key = (spot.name, type(spot).__name__, age, tod)
        c = self.ev.get(key)
        if c is not None and all(self.ver[d] == v for d, v in c[1]):
            return c[0]
        outer, self.deps = self.deps, set()
        try:
            f = self._and(*[(lambda r=r: self.call(r, spot, age, tod)) for r in self.rules(spot)])
            deps = self.deps
        finally:
            self.deps = outer
        if outer is not None:
            outer |= deps
        self.ev[key] = (f, [(d, self.ver[d]) for d in deps])
        return f

    def _terms(self, loc, also=True):
        out = []
        for a in AGES:
            r = self.node(self.norm(self.reach_r.get((loc.parent_region.name, a), False)))
            if r:
                rule = self.spot(loc, a)
                s = self.node(self.norm(rule if also is True else self.f_and(rule, also)))
                if s:
                    out.append((r, s))
        return out

    def _located(self, loc):
        return self._or(*[(lambda a=a: self.f_and(self.reach_r.get((loc.parent_region.name, a), False),
                                                  self.spot(loc, a))) for a in AGES])

    def _grow(self, table, key, vkey, f):
        old = table.get(key, False)
        new = self.f_or(old, f)
        if self.node(self.norm(old)) == self.node(self.norm(new)):
            return False
        table[key] = new
        self.ver[vkey] += 1
        return True

    def _fixpoint(self):
        """Region reach per age (any time, then day and Dampe's night from the regions that provide them) and the
        fixed contents' locations, round after round until nothing grows. Drops stay atoms here."""
        TOD = self.TimeOfDay
        self.ver, self.deps, self.ev = collections.Counter(), None, {}
        self.reach_r, self.reach_t, self.loc_f = {}, {}, {}
        regions = list(self.world.regions)
        spots = {}  # fixed location name -> (location, the items it gives: its own and its alias)
        for sid, sources in self.fixed.items():
            for loc, _w in sources:
                spots.setdefault(loc.name, (loc, set()))[1].add(sid)
        for age in AGES:
            self.reach_r[("Root", age)] = True
            self.ver[("R", "Root", age)] += 1
        for _round in range(1000):
            changed = False
            for age in AGES:
                moved = True
                while moved:
                    moved = False
                    for region in regions:
                        src = self.reach_r.get((region.name, age), False)
                        if src is False:
                            continue
                        for ex in region.exits:
                            dst = ex.connected_region
                            if dst is None:
                                continue
                            f = self.f_and(src, self.spot(ex, age))
                            if f is not False and self._grow(self.reach_r, (dst.name, age), ("R", dst.name, age), f):
                                moved = changed = True
            for age in AGES:
                for tod in (TOD.DAY, TOD.DAMPE):
                    root = False
                    for region in regions:
                        if region.provides_time & tod:
                            here = self.reach_r.get((region.name, age), False)
                            root = self.f_or(root, here)
                            if self._grow(self.reach_t, (region.name, age, tod), ("T", region.name, age, tod), here):
                                changed = True
                    if self._grow(self.reach_t, ("Root", age, tod), ("T", "Root", age, tod), root):
                        changed = True
                    moved = True
                    while moved:
                        moved = False
                        for region in regions:
                            src = self.reach_t.get((region.name, age, tod), False)
                            if src is False:
                                continue
                            for ex in region.exits:
                                dst = ex.connected_region
                                if dst is None:
                                    continue
                                base = self.reach_r.get((dst.name, age), False)
                                if base is False:
                                    continue
                                f = self.f_and(self.f_and(src, self.spot(ex, age, tod)), base)
                                if f is not False and self._grow(self.reach_t, (dst.name, age, tod),
                                                                 ("T", dst.name, age, tod), f):
                                    moved = changed = True
            for name, (loc, sids) in spots.items():
                if self._grow(self.loc_f, name, ("L", name), self._located(loc)):
                    for sid in sids:
                        self.ver[("D", sid)] += 1
                    changed = True
            if not changed:
                return
        raise LogicError("the logic didn't settle in 1000 rounds")

    def _definitions(self):
        """Each drop atom's formula: at least n from its spots wherever they can be reached (and any starting ones
        or checks holding it). Those can use drop atoms too (a Fairy fountain past a fall with one-hit KO wants a
        Fairy), even in a circle. A circle is worked out on its own, from nothing up until it stops growing (the least
        fixpoint, what OoTR's search finds), so no formula ends up needing itself. Atoms that come out always or never
        true are swapped for that everywhere."""
        g = self.g
        defs = {key: self.node(self.norm(self.threshold(self._sources_of(key[1]), key[2])))
                for key in [a for a in g.atoms if a[0] == "fix"]}
        memo = {}
        uses = {key: {g.atoms[p] for p in g.support(d, memo)} & defs.keys() for key, d in defs.items()}
        for group in _circles(uses):
            if len(group) == 1 and group[0] not in uses[group[0]]:
                continue
            x = {key: 0 for key in group}
            while True:
                memo = {}
                new = {key: g.compose(defs[key], {g.pos[a]: x[a] for a in group}, memo) for key in group}
                if new == x:
                    break
                x = new
            defs.update(x)
        fixed = {}
        while True:
            sub = {g.pos[key]: d for key, d in defs.items() if d <= 1 and g.pos[key] not in fixed}
            if not sub:
                break
            fixed.update(sub)
            memo = {}
            defs = {key: g.compose(d, sub, memo) for key, d in defs.items()}
        memo = {}
        self.check = {name: [(g.compose(r, fixed, memo), g.compose(s, fixed, memo)) for r, s in terms]
                      for name, terms in self.check.items()}
        self.fixdefs = {key: d for key, d in defs.items() if g.pos[key] not in fixed}


def _circles(uses):
    """The strongly connected groups of {atom: atoms its formula uses} (Tarjan's, without recursion)."""
    index, low, on, stack, out, n = {}, {}, set(), [], [], 0
    for root in uses:
        if root in index:
            continue
        work = [(root, iter(sorted(uses[root], key=repr)))]
        index[root] = low[root] = n
        n += 1
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            w = next(it, None)
            if w is not None:
                if w not in index:
                    index[w] = low[w] = n
                    n += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(sorted(uses[w], key=repr))))
                elif w in on:
                    low[v] = min(low[v], index[w])
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[v])
            if low[v] == index[v]:
                group = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    group.append(w)
                    if w == v:
                        break
                out.append(group)
    return out


class _SymState:
    """OoTR's State for rules, answering with formulas."""

    def __init__(self, c):
        self.c, self.world = c, c.world
        self.search = _SymSearch(c)

    def __getattr__(self, name):
        raise LogicError(f"a rule uses State.{name}, which the map logic doesn't know yet")

    def has(self, item, count=1):
        return self.c.item(item, count)

    def has_any_of(self, items):
        return self.c._or(*[(lambda i=i: self.c.item(i)) for i in items])

    def has_all_of(self, items):
        return self.c._and(*[(lambda i=i: self.c.item(i)) for i in items])

    def _distinct(self, ids, n):
        return self.c.threshold([(self.c.item(i), 1) for i in ids], n)

    def has_bottle(self, **kwargs):
        return self.c._or(lambda: self.has_any_of(self.c.ItemInfo.bottle_ids),
                          lambda: self.c.item(self.c.ItemInfo.solver_ids["Rutos_Letter"], 2))

    def has_hearts(self, count):
        return self.c.hearts(count)

    def has_medallions(self, n):
        return self._distinct(self.c.ItemInfo.medallion_ids, n)

    def has_stones(self, n):
        return self._distinct(self.c.ItemInfo.stone_ids, n)

    def has_dungeon_rewards(self, n):
        return self._distinct(list(self.c.ItemInfo.medallion_ids) + list(self.c.ItemInfo.stone_ids), n)

    def has_ocarina_buttons(self, n):
        return self._distinct(self.c.ItemInfo.ocarina_buttons_ids, n)

    def had_night_start(self):
        return self.c.State.had_night_start(self)

    def can_live_dmg(self, hearts, allow_revive=True, allow_nayrus=True, **kwargs):
        c, sid = self.c, self.c.ItemInfo.solver_ids
        limit = {"ohko": -1, "quad": 0.75, "double": 1.5, "normal": 3, "half": 6}.get(
            self.world.settings.damage_multiplier)
        if limit is None:
            return False
        nl = (lambda: c._and(lambda: c.item(sid["Nayrus_Love"]), lambda: c.item(sid["Magic_Meter"]))) \
            if allow_nayrus else (lambda: False)
        fairy = (lambda: c.call(c.fairy, None, kwargs.get("age"), kwargs.get("tod", 0))) if allow_revive \
            else (lambda: False)
        return c._or(lambda: hearts < limit, fairy, nl)

    def guarantee_hint(self):
        return self.c.call(self.c.guarantee, None, None, 0)

    def has_soul(self, enemy, **kwargs):
        sid = self.c.souls.get(enemy)
        return True if sid is None else self.c.item(sid)

    def region_has_shortcuts(self, name):
        return self.world.region_has_shortcuts(name)

    def has_all_notes_for_song(self, song):
        if song == "Scarecrow Song":
            return True if self.world.settings.scarecrow_behavior == "free" else self.has_ocarina_buttons(2)
        notes = str(self.world.song_notes[song])
        buttons = {"A": "Ocarina_A_Button", "<": "Ocarina_C_left_Button", "^": "Ocarina_C_up_Button",
                   "v": "Ocarina_C_down_Button", ">": "Ocarina_C_right_Button"}
        sid = self.c.ItemInfo.solver_ids
        return self.c._and(*[(lambda b=b: self.c.item(sid[buttons[b]])) for b in buttons if b in notes])

    def remake_water_longshot_inside(self):
        return self.c.State.remake_water_longshot_inside(self)

    def remake_spirit_gauntlets_inside(self):
        return self.c.State.remake_spirit_gauntlets_inside(self)


class _SymSearch:
    def __init__(self, c):
        self.c = c

    def can_reach(self, region, age=None, tod=0):
        return self.c.reach(region, age, tod)

    def __getattr__(self, name):
        raise LogicError(f"a rule uses Search.{name}, which the map logic doesn't know yet")


# Expressions
MAX_STEPS = 26  # an expression of ours stays as long as the game's longest (26 steps)
MAX_STACK = 8  # and holds no more values at once than the game's own do (9)


def stack_of(steps):
    """The most values an expression's steps hold at once."""
    d = top = 0
    for st in steps:
        if st[0] in (BOOL, ARRAY, EXP, MEMO_EXP, INT_GT):
            d += 1
        elif st[0] in (AND, OR):
            d -= 1
        top = max(top, d)
    return top


class LogicMap:
    """A seed's check formulas, ready to go into map icon expressions. Before finish(), set
    got: {check name: expression steps true once it's got} (native_tracker._got_steps of tracker.json's flags), and
    taken: murmur3 hashes no new expression may have (the game's save data, the plan's own new rows, the icons')."""

    def __init__(self, compiler):
        self.got, self.taken = {}, set()
        c = compiler
        self.start, self.holders, self.deficit = c.start, c.holders, c.deficit
        # the final graph: atoms that fewer checks depend on nearer the top (it comes out about a third smaller)
        memo, uses = {}, collections.Counter()
        every = sorted({n for terms in c.check.values() for t in terms for n in t} | set(c.fixdefs.values()))
        for r in every:
            uses.update(c.g.support(r, memo))
        order = sorted(range(len(c.g.atoms)), key=lambda p: (uses[p], p))
        self.g = Graph(c.g.atoms[p] for p in order)
        moved = c.g.copy_into(self.g, every)
        self.terms = {name: [(moved[r], moved[s]) for r, s in terms] for name, terms in c.check.items()}
        self.fixdefs = {key: moved[d] for key, d in c.fixdefs.items()}  # ("fix", sid, n) atom -> its node
        self.defs = {}  # ("item", sid, n) atom -> its node (over got atoms)
        self.body, self.names, self.exps, self.k = {}, {}, {}, 0

    def terms_of(self, checks):
        """"Any of these checks is in logic": True always, [] never, else its [(reach, rule)] terms (nodes, any
        term with both true means in logic)."""
        out = []
        for name in checks:
            for t in self.terms.get(name, [(1, 1)]):
                if t == (1, 1):
                    return True
                if 0 not in t and t not in out:
                    out.append(t)
        return out

    def unreadable(self):
        """Checks the logic counts an item from but whose got flag the game can't read (so the map can't)."""
        out = set()
        for key in self.g.atoms:
            if key[0] == "got" and self.got.get(key[1]) is None:
                out.add(key[1])
            elif key[0] == "item":
                out |= {h for h, _ in self.holders.get(key[1], []) if self.got.get(h) is None}
        return sorted(out)

    def _def(self, key):
        """An item atom's node: its holders' got flags, at least as many as it needs past the starting ones."""
        if key not in self.defs:
            _, sid, n = key
            dp = [1] + [0] * (n - self.start[sid])
            for h, w in self.holders[sid]:
                x, new = self.g.atom(("got", h)), dp[:]
                for k in range(1, len(dp)):
                    new[k] = self.g.apply(OR, dp[k], self.g.apply(AND, dp[max(0, k - w)], x))
                dp = new
            self.defs[key] = dp[-1]
        return self.defs[key]

    def _children(self, m):
        key = self.g.atoms[self.g.var[m]]
        out = [c for c in (self.g.lo[m], self.g.hi[m]) if c > 1]
        d = self._def(key) if key[0] == "item" else self.fixdefs[key] if key[0] == "fix" else 0
        if d > 1:
            out.append(d)
        return out

    def _fresh(self):
        from romtools import murmur3_32
        while True:
            name = EXP_NAME.format(self.k)
            self.k += 1
            h = murmur3_32(name)
            if h not in self.taken:
                self.taken.add(h)
                return name

    @staticmethod
    def _reading(name):
        """The step that reads expression `name` of ours: the remembered kind with its slot (MEMO_EXP), while there's
        a slot for it."""
        slot = int(name.rsplit("_", 1)[1]) + 1
        return [[MEMO_EXP, name, slot]] if slot <= MEMO_SLOTS else [[EXP, name]]

    def _ref(self, m):
        """The step reading node m's own expression (added now if it's new: after everything it references)."""
        if m not in self.names:
            name = self.names[m] = self._fresh()
            self.exps[name] = self.body[m]
        return self._reading(self.names[m])

    def _use(self, m, room):
        """Steps for node m in an expression with `room` steps left: its body written out if only one expression
        uses it (or it's short) and it fits, else a reference."""
        if m == 1:
            return True
        if m == 0:
            return False
        body = self.body[m]
        if body is True or body is False:
            return body
        if m in self.names:
            return self._ref(m)
        if (self.refs[m] == 1 or len(body) <= INLINE) and len(body) <= room and stack_of(body) <= MAX_STACK - 2:
            return body
        return self._ref(m)

    def _leaf(self, key, room):
        if key[0] == "got":
            steps = self.got.get(key[1])
            return False if steps is None else steps  # (a got flag the game can't read: never true)
        if key[0] == "count":
            kind, n = key[1], key[2]
            from parity import _story_conditions as sc
            name, least = {"tokens": (sc.TOKENS, n), "triforce": (sc.TRIFORCE_COUNT, n),
                           "hearts": (sc.MAX_LIFE, 4 * (3 - self.deficit) + n)}[kind]
            return [[INT_GT, name], [INT_CONST, least - 1]]
        if key[0] in ("item", "fix"):
            d = self._def(key) if key[0] == "item" else self.fixdefs[key]
            return self._use(d, room) if d > 1 else d == 1
        raise LogicError(f"unknown atom {key!r}")

    @staticmethod
    def _join(a, b, op):
        """a op b, each steps or True / False."""
        if op == AND:
            if a is False or b is False:
                return False
            if a is True:
                return b
            if b is True:
                return a
        else:
            if a is True or b is True:
                return True
            if a is False:
                return b
            if b is False:
                return a
        return a + b + [[op]]

    def _assemble(self, m):
        g = self.g
        key, lo, hi = g.atoms[g.var[m]], g.lo[m], g.hi[m]
        room = MAX_STEPS
        for attempt in range(4):  # write children out, and if it's too long, refer to more of them instead
            parts = [self._use(lo, room) if lo > 1 else lo == 1, self._leaf(key, room),
                     self._use(hi, room) if hi > 1 else hi == 1]
            body = self._join(parts[0], self._join(parts[1], parts[2], AND), OR)
            if body is True or body is False or (len(body) <= MAX_STEPS and stack_of(body) <= MAX_STACK):
                return body
            room = max(1, room // 3)
        raise LogicError(f"an expression doesn't fit in {MAX_STEPS} steps")

    def _part(self, steps, room):
        """steps as they are if they fit in room, else as a reference to an expression of their own."""
        if steps is True or steps is False or (len(steps) <= room and stack_of(steps) <= MAX_STACK - 2):
            return steps
        name = self._fresh()
        self.exps[name] = steps
        return self._reading(name)

    def _terms(self, terms, room):
        """Steps for "any of these (reach, rule) terms", in room steps."""
        parts = []
        for r, s in terms:
            a, b = [self._use(n, room) if n > 1 else n == 1 for n in (r, s)]
            p = self._join(a, b, AND)
            if p is True:
                return True
            if p is not False:
                parts.append(self._part(p, MAX_STEPS))
        while len(parts) > 1:  # an or of them all, in expressions of their own while it's too long
            chunks, cur = [], None
            for p in parts:
                nxt = p if cur is None else self._join(cur, p, OR)
                if cur is not None and (len(nxt) > MAX_STEPS or stack_of(nxt) > MAX_STACK - 2):
                    chunks.append(cur)
                    nxt = p
                cur = nxt
            chunks.append(cur)
            if len(chunks) == 1:
                parts = chunks
                break
            parts = [self._part(ch, 1) for ch in chunks]
        return self._part(parts[0], room) if parts else False

    def finish(self, uses):
        """uses {key: (terms, room)}, room being the steps the user has left: {key: steps} for each, None meaning
        always true. Fills self.exps (children first)."""
        need, order = set(), []
        todo = [(n, False) for terms, _ in uses.values() if terms is not True for t in terms for n in t if n > 1]
        while todo:  # every node used, children first (an item atom's definition counts as a child)
            m, done = todo.pop()
            if done:
                order.append(m)
                continue
            if m in need:
                continue
            need.add(m)
            todo.append((m, True))
            todo += [(c, False) for c in self._children(m) if c not in need]
        self.refs = collections.Counter(c for m in need for c in self._children(m))
        self.refs.update(n for terms, _ in uses.values() if terms is not True for t in terms for n in t)
        for m in order:
            self.body[m] = self._assemble(m)
        out = {}
        for key, (terms, room) in uses.items():
            s = True if terms is True else self._terms(terms, room)
            out[key] = None if s is True else s
        return out


def for_seed(out_dir, settings, world, extra=()):
    """A LogicMap for the seed being generated into out_dir (its tracker.json, spoiler.json and settings_used.json
    written, the filled world in memory). extra: Compiler's other spots (the map's Gossip Stones)."""
    sys.path.insert(0, os.path.join(HERE, "tools", "tracker"))
    import logic_server
    with contextlib.redirect_stdout(sys.stderr):
        srv = logic_server.LogicServer(out_dir, log=lambda m: None, built=(settings, world))
    return LogicMap(Compiler(srv, extra))


# Checking a seed's map logic
class Evaluator:
    """BoolExp values over saved Bools `flags` (a set of true names), Ints `ints` and BoolArrays `arrays` ({name:
    set of true indices}), expressions by name from `exps`. The opcodes the map uses."""

    def __init__(self, exps, flags, ints, arrays):
        self.exps, self.flags, self.ints, self.arrays, self.memo = exps, flags, ints, arrays, {}

    def value(self, name):
        if name not in self.memo:
            self.memo[name] = self.run(self.exps[name])
        return self.memo[name]

    def run(self, st):
        stack, i = [], 0
        while i < len(st):
            op = st[i][0]
            if op == BOOL:
                stack.append(st[i][1] in self.flags)
            elif op == ARRAY:
                stack.append(int(st[i][2]) in self.arrays.get(st[i][1], ()))
            elif op in (EXP, MEMO_EXP):
                stack.append(self.value(st[i][1]))
            elif op == INT_GT:
                stack.append(self.ints.get(st[i][1], 0) > st[i + 1][1])
                i += 1
            elif op in (AND, OR):
                b, a = stack.pop(), stack.pop()
                stack.append((a and b) if op == AND else (a or b))
            elif op == NOT:
                stack.append(not stack.pop())
            else:
                raise LogicError(f"opcode {op} isn't one the map uses")
            i += 1
        if len(stack) != 1:
            raise LogicError(f"an expression leaves {len(stack)} values")
        return stack[0]


def check(folder, samples=30, seed=7, log=print):
    """Plays a generated seed's map against the logic server (rebuilt from the seed's files, like the tracker app
    does): random sets of got checks (mostly ones the map shows, some anywhere), the flags the game would have for
    them, and the icons the map would show vs the ones whose checks the server says are available. Returns the
    number of sets that disagree."""
    sys.path.insert(0, os.path.join(HERE, "tools", "tracker"))
    import logic_server
    import native_tracker
    import world_settings
    from parity import _story_conditions as sc
    install()
    with contextlib.redirect_stdout(sys.stderr):
        srv = logic_server.LogicServer(folder, log=lambda m: None)
    from Item import ItemInfo
    sid = ItemInfo.solver_ids
    plan = json.load(open(os.path.join(folder, "plan.json"), encoding="utf-8"))
    exps = {}
    for op in plan.get("gamedata") or []:
        for o in (op if isinstance(op, list) else [op]):
            exps.update(o.get("add_boolexp") or {})
    icons = {e["GameDataHashName"] for op in plan.get("byml") or [] if op.get("file") == native_tracker.MAPPARAM
             for v in op["add_entries"].values() for e in v["values"]}
    tracker = json.load(open(os.path.join(folder, "tracker.json"), encoding="utf-8"))
    flags_of = {c["name"]: c.get("flags") or [] for c in tracker["checks"]}
    same = collections.defaultdict(set)  # checks given together (the same flags): getting one gets them all
    for name, fl in flags_of.items():
        if fl:
            same[json.dumps(fl, sort_keys=True)].add(name)
    group = {name: same.get(json.dumps(fl, sort_keys=True), {name}) | {name} for name, fl in flags_of.items()}
    counted = collections.defaultdict(list)  # counter slots (the Mask Shop's): the game's count says the ones below
    for name, fl in flags_of.items():       # a got one are got too
        for f in fl:
            if f.get("t") == "count":
                counted[tuple(f["bits"])].append((int(f["min"]), name))
    below = {name: {n for m2, n in counted[tuple(f["bits"])] if m2 <= int(f["min"])}
             for name, fl in flags_of.items() for f in fl if f.get("t") == "count"}
    icon_of = {native_tracker.EXP_NAME.format(n): c["name"] for n, c in enumerate(tracker["checks"])}
    icon_of = {k: v for k, v in icon_of.items() if k in icons}
    gate_of = {icon: x[1] for icon in icon_of for x in exps[icon]  # (the compass option: its dungeon's compass)
               if x[0] == BOOL and str(x[1]).endswith(".IsGetCompass")}
    deficit = world_settings.heart_deficit(srv.world.settings)
    in_stock = {f["n"] for fl in flags_of.values() for f in fl if f.get("t") == "nbool"}

    loose = sum(1 for loc in srv.counted if loc.item.name == "Gold Skulltula Token")

    def game(done, inv, compasses):
        """The game's flags with the checks in done got (and the counters of the items they gave, or the inventory's
        tokens: the ones of Gold Skulltulas left where they are) and those compasses."""
        flags, arrays, counts, bought = set(compasses), collections.defaultdict(set), {}, set()
        for name in done:
            for f in flags_of.get(name, []):
                t = f.get("t")
                if t == "bool":
                    flags.add(f["n"])
                elif t == "nbool":
                    bought.add(f["n"])
                elif t == "bit":
                    arrays[f["a"]].add(int(f["i"]))
                elif t == "count":
                    k = tuple(f["bits"])
                    counts[k] = max(counts.get(k, 0), int(f["min"]))
        for bits, v in counts.items():
            flags |= {b for i, b in enumerate(bits) if (v >> i) & 1}
        flags |= in_stock - bought
        st = srv.State(srv.world)
        st.solv_items[:len(srv.base)] = srv.base
        for item, n in srv.have(done, inv).items():
            srv._collect(st, item, n - srv.start.get(item, 0))
        ints = {sc.TOKENS: st.solv_items[sid["Gold_Skulltula_Token"]],
                sc.MAX_LIFE: 4 * (3 - deficit) + st.solv_items[sid["Piece_of_Heart"]]}
        if "Triforce_Piece" in sid:
            ints[sc.TRIFORCE_COUNT] = st.solv_items[sid["Triforce_Piece"]]
        ev = Evaluator(exps, flags, ints, arrays)
        return {icon for icon in icon_of if ev.value(icon)}

    rng = random.Random(seed)
    # the checks a set can get anywhere: not a shop's renewable buy (Bugs, a shield, a potion...), which you only get
    # by meeting its own rule (getting there, an empty bottle for Bugs), so the map counts it from the shop and the
    # server from having it
    shop = {loc.name for loc in srv.buyable}
    names = [n for n, _ in srv.checks if n not in shop]
    bad = 0
    for s in range(samples):
        done = set()
        inv = {"Gold Skulltula Tokens": rng.randint(0, loose)} if loose and rng.random() < 0.7 else None
        compasses = {f for f in sorted(set(gate_of.values())) if rng.random() < 0.6}
        for _ in range(rng.randint(0, 60)):
            shown = game(done, inv, compasses)
            for _ in range(rng.randint(1, 6)):
                pick = rng.choice(names) if rng.random() < 0.15 or not shown else icon_of[rng.choice(sorted(shown))]
                for n in group.get(pick, {pick}):
                    done |= below.get(n, set()) | {n}
        with contextlib.redirect_stdout(sys.stderr):
            avail = set(srv.available(srv.search(srv.have(done, inv), True), done))
        want = {icon for icon, name in icon_of.items()
                if group[name] & avail and (icon not in gate_of or gate_of[icon] in compasses)}
        shown = game(done, inv, compasses)
        if want != shown:
            bad += 1
            log(f"set {s} ({len(done)} got): only the server {sorted(icon_of[i] for i in want - shown)[:5]} "
                f"({len(want - shown)}), only the map {sorted(icon_of[i] for i in shown - want)[:5]} "
                f"({len(shown - want)})")
    log(f"{samples - bad}/{samples} sets agree")
    return bad


if __name__ == "__main__":
    sys.path[:0] = [os.path.join(HERE, "vendor", "ootr"), os.path.join(HERE, "tools"),
                    os.path.dirname(os.path.abspath(__file__))]
    sys.exit(1 if check(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 30) else 0)

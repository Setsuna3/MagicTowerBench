"""Revised NE event rules, with individual F40 enemies and local F45 movement."""

from heapq import heappop, heappush

import mt50 as base
from mt50 import p, coord, fmt, E, M, shops, ratios, trade, battles, unlocks

B = base.B.copy()
G = base.G.copy()
B40, B49 = p(40, 6, 7), p(49, 6, 6)
STAIR = p(40, 6, 1)
NEXT = p(41, 6, 1)
G[STAIR] = [u for u in G[STAIR] if u != NEXT]
AFTER_BATTLE = {
    p(15, 6, 6): [p(15, x, y) for x in (5, 7) for y in (4, 5, 6)]
    + [p(15, 6, 4), p(15, 6, 3)],
}
FORMATION = {}
for y, start, enemy in ((4, 3, 212), (4, 7, 225), (2, 2, 224), (2, 8, 227)):
    for x in range(start, start + 3):
        FORMATION[p(40, x, y)] = enemy
FORMATION[STAIR] = 226
for u, enemy in FORMATION.items():
    B[u] = enemy

STAIRS45 = (p(45, 1, 1), p(45, 11, 1))
START45, END45 = 45 * 169, 46 * 169
ZONES = {219: 100, 220: 200}


class State(base.State):
    B, G = B, G

    def __init__(s):
        super().__init__()
        s.bottles40 = 0
        s.pos45 = None

    def enemies40(s):
        return [e for u, e in FORMATION.items() if u not in s.done]

    def dmg(s, t):
        if t == 840:
            return sum(s.hit(e, 1) for e in s.enemies40())
        return super().dmg(t)

    def take(s, u):
        if u != B40:
            super().take(u)
            for v in AFTER_BATTLE.get(u, ()):
                s.remove(v)
            return
        assert u in s.fr
        s.hp -= s.dmg(840)
        assert s.hp > 0
        s.gold += sum(E[e]["money"] for e in s.enemies40()) * (2 if 53 in s.bag else 1)
        s.y += 3
        s.atk += 12
        s.d += 12
        s.bottles40 = 3
        s.remove(B40)
        for v in FORMATION:
            if v not in s.done:
                s.remove(v)
        s.discover(NEXT)

    def _walk45(s, a):
        # Outside F45 we still merge reachable positions. On F45, choose a
        # minimum-damage path to the interaction or to either staircase.
        u = a % 10000 if a >= 40000 else a
        local = START45 <= u < END45
        if not local and s.pos45 is None:
            return 0, None
        if a in (20045, 30045):
            return 0, s.pos45
        if local:
            targets = {u} if a >= 40000 else {v for v in G[u] if START45 <= v < END45}
        else:
            targets = STAIRSET
        origins = (
            [s.pos45] if s.pos45 is not None else [v for v in STAIRS45 if s.open(v)]
        )
        dist = {v: 0 for v in origins}
        queue = [(0, v) for v in origins]
        while queue:
            cost, v = heappop(queue)
            if cost != dist[v]:
                continue
            if v in targets:
                return cost, v if local else None
            for k in G[v]:
                if not START45 <= k < END45 or not s.open(k):
                    continue
                fee = (
                    0
                    if 44 in s.bag
                    else sum(ZONES.get(B[z], 0) for z in G[k] if z not in s.done)
                )
                if cost + fee < dist.get(k, 10**12):
                    dist[k] = cost + fee
                    heappush(queue, (cost + fee, k))
        return 10**12, None

    def legal(s, tools=True):
        if s.top == 50:
            return
        actions = super().legal(tools)
        for a in actions:
            if s.pos45 is not None or START45 <= a % 10000 < END45:
                cost, _ = s._walk45(a)
                loss = 0
                if a < 10000 and B[a] in E:
                    loss = s.dmg(B[a])
                elif a == 10012:
                    loss = s.final_damage()
                elif a == 10010:
                    loss = s.hit(220)
                elif a < 10000 and B[a] in battles:
                    loss = s.dmg(B[a])
                if s.hp <= cost + loss:
                    continue
            yield a
        if s.bottles40 and s.hp > s._walk45(10013)[0]:
            yield 10013
        if B49 in s.fr and s.hp > s._walk45(10014)[0] + s.dmg(849) + 4 * s.hit(246):
            yield 10014

    def apply(s, a):
        cost, s.pos45 = s._walk45(a)
        s.hp -= cost
        if a == 10013:
            s.hp += 800
            s.bottles40 -= 1
        elif a == 10014:
            s.hp -= 4 * s.hit(246)
            s.gold += 4 * E[246]["money"] * (2 if 53 in s.bag else 1)
            s.take(B49)
        else:
            super().apply(a)
            if a == 10012:
                s.gold += 1000
            if a >= 40000:
                kind, u = divmod(a, 10000)
                f, x, y = coord(u)
                if kind in (4, 7, 8):
                    v = (
                        p(f, 12 - x, 12 - y)
                        if kind == 4
                        else u + (169 if kind == 7 else -169)
                    )
                    s.pos45 = v if START45 <= v < END45 else None
        return s


STAIRSET = frozenset(STAIRS45)


def replay(actions):
    if type(actions) is not list:
        raise ValueError("expected array")
    s = State()
    for i, a in enumerate(actions, 1):
        if type(a) is not int or a not in s.legal(a >= 20000):
            raise ValueError("illegal at step %d: %r" % (i, a))
        s.apply(a)
    return s

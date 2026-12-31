"""MT50 event variant. All actions are integers. State.apply mutates in place."""

import copy, json
from pathlib import Path

_data = json.loads(Path(__file__).with_name("mt50.json").read_text())
B, ratios = _data["B"], _data["ratios"]
G, E, M, shops, trade, battles, unlocks = (
    {int(k): v for k, v in _data[name].items()}
    for name in ("G", "E", "M", "shops", "trade", "battles", "unlocks")
)


def p(f, x, y):
    return f * 169 + y * 13 + x


def coord(u):
    return u // 169, u % 13, u // 13 % 13


def fmt(u):
    return "%02d.%02d.%02d" % coord(u)


class State:
    B, G = B, G

    def __init__(s):
        s.hp, s.atk, s.d, s.gold, s.y, s.b, s.r, s.n, s.top = (
            400,
            10,
            10,
            4,
            0,
            0,
            0,
            0,
            3,
        )
        s.done = set()
        s.fr = set()
        s.flies = 0
        s.water = 0
        s.rescued = False
        s.bag = set()
        s.stores = set()
        s.marked = set()
        s.done.update([p(1, x, 1) for x in (3, 4, 5)] + [p(1, 5, 10), p(1, 6, 9)])
        s.discover(p(2, 3, 8))

    def dup(s):
        t = copy.copy(s)
        for k in ("done", "fr", "bag", "stores", "marked"):
            setattr(t, k, getattr(s, k).copy())
        return t

    def desc(s):
        return f"hp {s.hp} A{s.atk} D{s.d} G{s.gold} k{s.y}/{s.b}/{s.r} shop{s.n} F{s.top} {sorted(s.bag)}"

    def discover(s, u):
        todo = [u]
        while todo:
            v = todo.pop()
            if v in s.marked:
                continue
            s.marked.add(v)
            s.fr.discard(v)
            f, x, y = coord(v)
            t = s.B[v]
            if (
                v in s.done
                or t in (0, 2, 3, 87, 88)
                or t == 121
                or (f == 23 and t == 321)
            ):
                s.top = max(s.top, f)
                todo.extend(s.G[v])
                continue
            if t == 131:
                s.stores.add(f)
            if t not in (1, 5, 7, 8, 17, 85, 86, 127, 321, 330, 168, 131):
                s.fr.add(v)

    def remove(s, u):
        s.done.add(u)
        if u in s.marked:
            s.marked.remove(u)
            s.discover(u)

    def hit(s, t, first=0):
        e = E[t]
        h, a, d = e["hp"], e["atk"], e["def"]
        if t == 245:
            h, a, d = h // 10, a // 10, d // 10
        attack = s.atk
        if 55 in s.bag and t in (213, 214, 208) or 62 in s.bag and t == 257:
            attack *= 2
        if attack <= d:
            return 10**9
        return ((h - 1) // (attack - d) + first) * max(0, a - s.d)

    def dmg(s, t):
        return sum(s.hit(z, int(t in (832, 840))) for z in battles.get(t, [t]))

    def pay(s, t):
        if t in (81, 82, 83):
            return [s.y, s.b, s.r][t - 81] > 0
        if t in E or t in battles:
            return s.hp > s.dmg(t)
        return 20 <= t <= 73

    def buy(s, choice):
        assert choice in ("A", "D", "H")
        f = max(s.stores)
        q = shops[f]
        price = 20 + s.n * (s.n + 1) * 10
        assert s.gold >= price
        s.gold -= price
        s.n += 1
        if choice == "A":
            s.atk += q * 2
        elif choice == "D":
            s.d += q * 4
        else:
            s.hp += 100 * s.n

    def take(s, u):
        f, x, y = coord(u)
        t = s.B[u]
        q = ratios[f]
        assert u in s.fr, (fmt(u), s.desc())
        if t == 81:
            s.y -= 1
        elif t == 82:
            s.b -= 1
        elif t == 83:
            s.r -= 1
        elif t == 21:
            s.y += 1
        elif t == 22:
            s.b += 1
        elif t == 23:
            s.r += 1
        elif t == 27:
            s.atk += q
        elif t == 28:
            s.d += q
        elif t == 31:
            s.hp += q * 50
        elif t == 32:
            s.hp += q * 200
        elif t in range(35, 45):
            if t % 2:
                s.atk += [10, 20, 40, 50, 100][(t - 35) // 2]
            else:
                s.d += [10, 20, 40, 50, 100][(t - 36) // 2]
            s.bag.add(t)
        elif t == 841:
            if 44 not in s.bag:
                s.hp -= s.hp // 2
        elif t in E or t in battles:
            if t == 247:
                s.r += 4
            assert s.hp > s.dmg(t), (fmt(u), s.desc(), s.dmg(t))
            s.hp -= s.dmg(t)
            s.gold += sum(E[z]["money"] for z in battles.get(t, [t])) * (
                2 if 53 in s.bag else 1
            )
            if t in (810, 820, 840, 849):
                s.y += 3 * (t != 849)
                s.hp += 600 * q
                s.atk += 3 * q
                s.d += 3 * q
                if t == 849:
                    s.r += 1
                    s.bag.add(62)
            if t == 810:
                s.remove(p(10, 6, 11))
            if t == 835:
                s.hp += 2400
                s.bag.add(54)
                s.remove(p(35, 6, 3))
            if u in unlocks:
                keys, doors = unlocks[u]
                if all(v == u or v in s.done for v in keys):
                    for v in doors:
                        if s.B[v] == 834:
                            s.r += 1
                            s.y += 4
                        if s.B[v] == 814:
                            s.r += 1
                        s.remove(v)
        elif t == 801:
            s.gold += 1000
        elif t == 802:
            s.atk += int(s.atk * 0.03 + 0.5)
            s.d += int(s.d * 0.03 + 0.5)
        elif t == 122:
            g, a, b, c = trade[f]
            s.gold -= g
            s.y += a
            s.b += b
            s.r += c
            if f == 45:
                s.hp += 2000
            if f == 47:
                s.bag.add(57)
        elif 20 <= t <= 73:
            s.bag.add(t)
        else:
            raise ValueError((u, t))
        assert min(s.y, s.b, s.r, s.gold, s.hp - 1) >= 0, (fmt(u), s.desc())
        s.remove(u)

    def open(s, u):
        return (
            u in s.marked
            and u not in s.fr
            and (
                u in s.done
                or s.B[u] in (0, 2, 3, 87, 88, 121)
                or (u // 169 == 23 and s.B[u] == 321)
            )
        )

    def legal(s, tools=True):
        """Full legal move generator. tools=False omits only actions >=20000."""
        if s.top == 50:
            return
        for u in s.fr:
            t = s.B[u]
            if (
                s.pay(t)
                or t == 841
                or t in (801, 802)
                or (t == 122 and s.gold >= trade[u // 169][0])
            ):
                yield u
        if s.stores and s.gold >= 20 + s.n * (s.n + 1) * 10:
            yield from (10000, 10001, 10002)
        if s.y and p(28, 8, 4) in s.fr:
            yield 10003
        if s.open(p(16, 11, 11)) and not s.water:
            yield 10004
        if s.water == 1:
            yield 10005
        if s.open(p(2, 10, 11)) and s.top >= 30 and p(35, 4, 9) not in s.done:
            yield 10006
        if p(39, 4, 4) in s.fr and {
            (x, y) for x in (2, 4, 6) for y in (2, 4, 6) if p(39, x, y) in s.done
        } == {(4, 2), (6, 4)}:
            yield 10007
        if 54 in s.bag:
            if p(13, 6, 10) in s.done and p(13, 6, 9) not in s.done:
                yield 10008
            if p(26, 6, 8) in s.done and p(26, 6, 7) not in s.done:
                yield 10009
        if (
            p(41, 2, 2) in s.done
            and s.open(p(41, 9, 2))
            and p(41, 10, 2) not in s.done
            and s.hp > s.hit(220)
        ):
            yield 10010
        if not s.rescued and p(26, 6, 6) in s.fr and p(26, 6, 7) in s.done:
            yield 10011
        if (
            s.rescued
            and p(24, 6, 8) in s.done
            and s.open(p(24, 6, 2))
            and 62 in s.bag
            and all(u in s.done for u in (p(10, 6, 5), p(20, 6, 8), p(40, 6, 7)))
            and s.hp > s.final_damage()
        ):
            yield 10012
        if not tools:
            return
        for f in range(50):
            if (
                26 in s.bag
                and any(
                    s.B[v] == 81 and v not in s.done
                    for v in range(169 * f, 169 * (f + 1))
                )
                and any(s.open(v) for v in range(169 * f, 169 * (f + 1)))
            ):
                yield 20000 + f
            if (
                57 in s.bag
                and any(
                    s.B[v] == 1 and v not in s.done for v in range(169 * f, 169 * (f + 1))
                )
                and any(s.open(v) for v in range(169 * f, 169 * (f + 1)))
            ):
                yield 30000 + f
        if not (s.flies or s.bag.intersection((47, 49, 51, 52))):
            return
        for u in s.marked:
            if not s.open(u):
                continue
            f, x, y = coord(u)
            if (
                s.flies
                and s.B[p(f, 12 - x, 12 - y)] == 0
                and not s.open(p(f, 12 - x, 12 - y))
            ):
                yield 40000 + u
            if 47 in s.bag and any(
                s.B[v] == 1 and v not in s.done for v in s.G[u] if v // 169 == f
            ):
                yield 50000 + u
            if 49 in s.bag and s.victims(u):
                yield 60000 + u
            if 51 in s.bag and f < 49 and s.B[u + 169] == 0 and not s.open(u + 169):
                yield 70000 + u
            if 52 in s.bag and f > 0 and s.B[u - 169] == 0 and not s.open(u - 169):
                yield 80000 + u

    def final_damage(s):
        return (4999 // (s.atk - 190)) * max(0, 1580 - s.d) if s.atk > 190 else 10**9

    def victims(s, u):
        return [
            v
            for v in s.G[u]
            if v // 169 == u // 169
            and s.B[v] in E
            and v not in s.done
            and E[s.B[v]]["hp"] < 500
        ]

    def apply(s, a):
        """In-place, for legal actions only."""
        if a < 10000:
            s.take(a)
        elif a <= 10002:
            s.buy("ADH"[a - 10000])
        elif a == 10003:
            s.y -= 1
            s.gold += 100
        elif a == 10004:
            s.water = 1
        elif a == 10005:
            s.water = 2
            s.hp += ((74 * (s.atk + s.d) + 50) // 100) * 10
        elif a == 10006:
            s.remove(p(35, 4, 9))
        elif a == 10007:
            s.remove(p(39, 4, 4))
            s.flies = 3
        elif a == 10008:
            for y in range(9, 5, -1):
                s.remove(p(13, 6, y))
        elif a == 10009:
            s.remove(p(26, 6, 7))
        elif a == 10010:
            s.hp -= s.hit(220)
            s.gold += E[220]["money"] * (2 if 53 in s.bag else 1)
            s.remove(p(41, 10, 2))
            s.bag.add(52)
        elif a == 10011:
            s.rescued = True
            for y in (4, 3, 2):
                s.remove(p(24, 6, y))
        elif a == 10012:
            s.hp -= s.final_damage()
            s.top = 50
        elif a >= 20000:
            kind, u = divmod(a, 10000)
            f, x, y = coord(u)
            if kind in (2, 3):
                s.bag.remove(26 if kind == 2 else 57)
                for v in range(169 * u, 169 * (u + 1)):
                    if v in s.G and s.B[v] == (81 if kind == 2 else 1):
                        s.remove(v)
            elif kind == 4:
                s.flies -= 1
                s.discover(p(f, 12 - x, 12 - y))
            elif kind == 5:
                s.bag.remove(47)
                for v in s.G[u]:
                    if v // 169 == f and s.B[v] == 1:
                        s.remove(v)
            elif kind == 6:
                s.bag.remove(49)
                for v in s.victims(u):
                    s.gold += E[s.B[v]]["money"]
                    s.remove(v)
                    if v in unlocks:
                        keys, doors = unlocks[v]
                        if all(t in s.done for t in keys):
                            for d in doors:
                                if d not in s.done:
                                    if s.B[d] == 834:
                                        s.y += 4
                                        s.r += 1
                                    if s.B[d] == 814:
                                        s.r += 1
                                    s.remove(d)
            elif kind == 7:
                s.bag.remove(51)
                s.discover(u + 169)
            elif kind == 8:
                s.bag.remove(52)
                s.discover(u - 169)
        return s

    def step(s, a):
        if type(a) is not int or a not in s.legal(a >= 20000):
            raise ValueError("illegal action %r" % a)
        return s.dup().apply(a)


def replay(actions):
    if type(actions) is not list:
        raise ValueError("expected array")
    s = State()
    for i, a in enumerate(actions):
        if type(a) is not int or a not in s.legal(a >= 20000):
            raise ValueError("illegal at step %d: %r" % (i + 1, a))
        s.apply(a)
    return s

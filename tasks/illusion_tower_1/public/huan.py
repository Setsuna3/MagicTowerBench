"""幻境塔第一阶段。自动处理空地行走、双向传送和拾取时换装。"""

from pathlib import Path
from typing import NamedTuple


class State(NamedTuple):
    done: int
    front: int
    hp: int
    a: int
    d: int
    m: int
    xp: int
    rank: int
    qi: int
    yellow: int
    blue: int
    red: int
    guards: int
    sword: int
    shield: int


def bits(mask):
    while mask:
        x = mask & -mask
        yield x.bit_length() - 1
        mask -= x


class Tower:
    def __init__(self):
        rows = iter(
            [
                tuple(map(int, l.split()))
                for l in Path(__file__).with_name("stage10.in").read_text().splitlines()
            ]
        )
        n, start, self.boss, *stats = next(rows)
        self.enemies = {}
        for e in rows:
            if not e[0]:
                break
            self.enemies[e[0]] = e[1:]
        self.tiles = list(rows)
        self.kind = [c[3] for c in self.tiles]
        self.required = sum(
            1 << i for i, t in enumerate(self.kind) if t in (8, 10, 11) or t >= 1000
        )
        # Collapse connected empty squares. Opening an event adds its adjacent events.
        self.links = []
        for i in range(n):
            todo = [i]
            seen = {i}
            edge = 0
            while todo:
                for j in self.tiles[todo.pop()][7:]:
                    if j < 0 or j in seen:
                        continue
                    seen.add(j)
                    if self.kind[j]:
                        edge |= 1 << j
                    else:
                        todo.append(j)
            self.links.append(edge)
        self.initial = State(0, self.links[start], *stats, 0, 0, 0, 0, 0, 0)

    def won(self, s):
        return bool(s.done >> self.boss & 1) and s.done & self.required == self.required

    def cost(self, s, i, mode=0):
        """Net HP cost of one battle only. Does not check access, skill cost or survival."""
        (
            h,
            a,
            d,
            x,
            firm,
            first,
            magic,
            hits,
            break_def,
            counter,
            anti,
            fire,
            moon,
            strike,
            combo,
            sea,
            frost,
            charge,
            borrow,
            magnet,
            break_sword,
            spirit,
            dry,
        ) = self.enemies[self.kind[i] - 1000]
        atk, defense, m = s.a, s.d, s.m
        if firm:
            d = max(d, atk - 1)
        if borrow:
            d, a = max(d, defense), max(a, atk)
        if magnet:
            atk -= 1100 if s.sword else 480
            defense -= 1080 if s.shield else 450
            m -= (200 if s.sword else 150) + (400 if s.shield else 150)
        if break_sword:
            defense = defense * 9 // 10
        if spirit:
            atk = atk * 9 // 10
        if anti:
            m //= 2
        h += m * moon - 2000 * (mode == 1 and not dry)
        b = 0
        if h > 0:
            if atk <= d:
                return 10**8
            r = max(
                0,
                (h - 1) // (atk - d)
                - fire
                - strike
                + (3 if charge else first)
                + sea
                - (mode == 3 and not dry),
            )
            b = (a if magic else max(0, a - defense)) * hits * r
            if fire:
                b += max(0, 3 * a - defense)
            if strike:
                b += a
            if combo:
                b += r * (r + 1) * a // 200
            if sea:
                b += atk - d
            if break_def:
                b += defense * 9 // 10
            if counter:
                b += (atk // 10) * (r + 1)
            b = max(0, b - m)
            if mode == 3 and not dry:
                b -= min(b // 10, 25000)
            if frost:
                b = b * 6 // 5
            if b > 10**8:
                return 10**8
        if mode == 2:
            b -= (
                min(20000, s.hp * 3 // 100)
                if s.rank >= 15
                else min(10000, s.hp * 3 // 40)
            )
        return b

    def try_step(self, s, i, mode=0):
        """Return the successor or None. The event must be on the frontier."""
        done, front, hp, a, d, m, x, r, q, y, b, k, g, w, z = s
        if not 0 <= i < len(self.tiles) or not front >> i & 1 or done >> self.boss & 1:
            return None
        t, u, v, l = self.tiles[i][3:7]
        if mode and t < 1000:
            return None
        if t == 1:
            y -= 1
        elif t == 2:
            b -= 1
        elif t == 3:
            k -= 1
        elif t == 4:
            if g < 7:
                return None
        elif t == 5:
            y += 1
        elif t == 6:
            b += 1
        elif t == 7:
            k += 1
        elif t in (8, 10, 11):
            a += u
            d += v
            m += l
            if t == 10:
                w = 1
            if t == 11:
                z = 1
        elif t == 9:
            hp += u
            q = min(20, q + v)
        else:
            e = self.enemies[t - 1000]
            if mode not in (0, 1, 2, 3) or (mode in (1, 3) and e[-1]):
                return None
            q -= (0, 6, 7 if r == 14 else 8, 9)[mode]
            if q < 0:
                return None
            hp -= self.cost(s, i, mode)
            if hp <= 0:
                return None
            q = min(20, q + 1)
            g += l
            x += e[3]
            cutoff, bonus = ((16000, 350), (24000, 400), (25000, 500), (30000, 750))[
                r - 14
            ]
            if x >= cutoff:
                x -= cutoff
                r += 1
                a += bonus
                d += bonus
                m += bonus
        if min(y, b, k) < 0:
            return None
        done |= 1 << i
        return State(
            done,
            (front | self.links[i]) & ~done,
            hp,
            a,
            d,
            m,
            x,
            r,
            q,
            y,
            b,
            k,
            g,
            w,
            z,
        )

    def step(self, s, action):
        if type(action) is not int or action < 0:
            raise ValueError("invalid action")
        t = self.try_step(s, action // 4, action % 4)
        if t is None:
            raise ValueError("illegal action")
        return t

    def options(self, s):
        for i in bits(s.front):
            for mode in range(4 if self.kind[i] >= 1000 else 1):
                t = self.try_step(s, i, mode)
                if t is not None:
                    yield i * 4 + mode, t

    def replay(self, actions):
        if type(actions) is not list:
            raise ValueError("expected array")
        s = self.initial
        for i, a in enumerate(actions):
            try:
                s = self.step(s, a)
            except ValueError as e:
                raise ValueError(f"illegal at step {i+1}: {a}") from e
        return s

"""Standalone, fixed-rule Wilds simulator. HP uses the game's compressed units."""

from functools import lru_cache
import json
from pathlib import Path
from typing import NamedTuple

COST = (0, 5, 7, 8, 9, 10)
FEES = (0, 15, 17, 0, 4)


class State(NamedTuple):
    hp: int
    a: int
    d: int
    m: int
    qi: int
    done: int
    front: int
    buff: int  # remaining fights: wind positive, earth negative
    crossed: int  # event id, -1 if unused


def bits(mask):
    while mask:
        b = mask & -mask
        yield b.bit_length() - 1
        mask -= b


def encode(i, mode=0, skill=0):
    if not (0 <= i < 103 and 0 <= mode < 6 and 0 <= skill <= 4):
        raise ValueError("encoding")
    return i + 128 * (mode + 6 * skill)


class Field:
    def __init__(self, path=None):
        data = json.loads(
            Path(path or Path(__file__).with_name("field.json")).read_text()
        )
        self.events = data["events"]
        self.enemies = {int(k): v for k, v in data["enemies"].items()}
        self.edges = [sum(1 << i for i in row[-1]) for row in self.events]
        self.full = (1 << len(self.events)) - 1
        i = data["start"]
        self.initial = State(*data["initial"], 0, self.edges[i] | (1 << i), 0, -1)

    def won(self, s):
        return s.done == self.full

    @lru_cache(maxsize=32768)
    def _front(self, done, i):
        # The crossed tile is still occupied. After stepping away, a return
        # path may use only cleared cells and free corridors.
        seen = self.edges[i]
        pending = seen & done
        while pending:
            b = pending & -pending
            pending ^= b
            added = self.edges[b.bit_length() - 1] & ~seen
            seen |= added
            pending |= added & done
        return seen & ~done

    @lru_cache(maxsize=65536)
    def _damage(self, enemy, a, d, m, drain, mode, buff):
        life, ea, ed, hits, traits, _ = self.enemies[enemy]
        magic = 1800
        times = 0.5 if mode == 5 else 1.0
        ratio = 1.1 if mode == 1 else 1.0
        initial = 0
        if mode == 1:
            initial = a // 10 + life // 25
            a = a * 21 // 20
        elif mode == 2:
            m = m * 23 // 20
        elif mode == 4:
            a = a * 9 // 10 + min(a // 10, int(ea * 0.08))
            d = d * 9 // 10 + min(d // 10, int(ed * 0.08))
            magic += max(0, (ea - ed) // 10)
        elif mode == 5:
            a = a * 3 // 2
            d = d * 7 // 10
        if buff < 0:
            a, d, m = int(a * 1.05), int(d * 1.05), int(m * 1.05)
        if mode == 3:
            a += int(ea * 0.05)
            initial = int(ed * 0.7)
        magical = d * 0.7 if 7 in traits else 0
        if 70 in traits:
            d = min(a, d, m)

        def loss(off):
            attack = max(0, a - (ed if off else ed - ed // 20))
            abyss = int((attack + magic) * times * ratio) if 69 in traits else 0
            per = int(magic * times + attack * times * ratio)
            rounds = max(
                0,
                (life - drain + abyss // 10 - initial - 1) // per
                + int(5 in traits)
                - 2 * (mode == 3),
            )
            extra = (rounds + 3) // 4 if 57 in traits else 0
            rounds += extra
            heal = m * 3 * (rounds + 1) // (200 if mode == 5 else 100)
            base = (
                int(max(0, ea - ea // 20 + abyss // 10 - d + magical) * hits * rounds)
                - m
                + abyss
            )
            light = attack * times * ratio * extra
            if 57 in traits and mode in (1, 5):
                b = max(0.0, base + light)
                if buff > 0:
                    b = b * 4 / 5
                if not off:
                    b = b * 19 / 20
                return int(b - heal)
            b = max(0, base + int(light))
            if mode == 3:
                b -= b // 10
            if buff > 0:
                b = b * 4 // 5
            if not off:
                b = b * 19 // 20
            b -= heal
            if mode == 2:
                b = b * 19 // 20 - drain
            if 74 in traits:
                b = max(b, -((life - drain + 1) // 2))
            return b

        return min(loss(False), loss(True))

    def damage(self, s, i, mode=0, buff=None):
        enemy = self.events[i][4]
        drain = min(s.hp // 4, self.enemies[enemy][0] // 10) if mode == 2 else 0
        buff = s.buff if buff is None else buff
        return self._damage(enemy, s.a, s.d, s.m, drain, mode, (buff > 0) - (buff < 0))

    def step(self, s, action):
        if type(action) is not int or not 0 <= action < 128 * 30:
            raise ValueError("invalid action")
        i = action % 128
        if not s.front >> i & 1:
            raise ValueError(f"unreachable event {i}")
        skill, mode = divmod(action // 128, 6)
        hp, a, d, m, q, done, front, buff, crossed = s
        kind, v = self.events[i][3:5]
        if kind != "fight" and action >= 128:
            raise ValueError("item with skill")
        if kind == "gem":
            a += v[0]
            d += v[1]
            m += v[2]
        elif kind == "bottle":
            hp += v[0]
            q = min(50, q + v[1])
        else:
            fee = COST[mode] + FEES[skill]
            if fee > q:
                raise ValueError("not enough qi")
            q -= fee
            if skill:
                buff = (0, 4, -4, 0, 0)[skill]
            loss = self.damage(s, i, mode, buff)
            if skill == 4:
                if crossed != -1 or not self.enemies[v][-1]:
                    raise ValueError("cannot cross")
                crossed = i
                hp -= max(0, loss // 5)
                q = max(0, q - 2)
            else:
                hp -= loss
                q = min(50, q + 1)
                buff -= (buff > 0) - (buff < 0)
            if hp <= 0:
                raise ValueError("dead")
        if skill != 4:
            done |= 1 << i
        if crossed == -1:
            front = (front | self.edges[i]) & ~done
        else:
            front = self._front(done, i)
        return State(hp, a, d, m, q, done, front, buff, crossed)

    def options(self, s, i):
        if not (0 <= i < len(self.events) and s.front >> i & 1):
            return
        if self.events[i][3] != "fight":
            yield i, self.step(s, i)
            return
        for skill in range(5):
            if skill == 3 and not s.buff:
                continue
            if skill == 4 and (
                s.crossed != -1 or not self.enemies[self.events[i][4]][-1]
            ):
                continue
            for mode in range(6):
                if COST[mode] + FEES[skill] > s.qi:
                    break
                action = encode(i, mode, skill)
                try:
                    t = self.step(s, action)
                except ValueError:
                    continue
                yield action, t

    def replay(self, moves):
        if type(moves) is not list or len(moves) > 104:
            raise ValueError("expected an action array of length at most 104")
        s = self.initial
        for n, action in enumerate(moves, 1):
            try:
                s = self.step(s, action)
            except ValueError as e:
                raise ValueError(f"step {n}: {e}") from e
        return s

"""Nine-map Mansion. All HP values use compressed game units."""

import json
from pathlib import Path
from functools import lru_cache
from typing import NamedTuple
from rounds38 import strike

COST = (0, 5, 7, 8, 9, 10)
FEES = (0, 15, 17, 0)


class State(NamedTuple):
    hp: int
    a: int
    d: int
    m: int
    qi: int
    exp: int
    rank: int
    done: int
    front: int
    yellow: int = 0
    red: int = 0
    buff: int = 0
    jailed: bool = False
    enemy: int = 0
    stores: int = 0
    turn: int = 0


def bits(mask):
    while mask:
        b = mask & -mask
        yield b.bit_length() - 1
        mask -= b


def encode(i, mode=0, skill=0):
    if not (0 <= i < 512 and 0 <= mode < 6 and 0 <= skill < 4):
        raise ValueError("encoding")
    return i + 512 * (mode + 6 * skill)


@lru_cache(maxsize=131072)
def _damage(foe, a, d, m, magic, mode, buff, drain):
    life, ea, ed, xp, hits, traits = foe
    times = 0.5 if mode == 5 else 1.0
    ratio = 1.1 if mode == 1 else 1.0
    purge = m if 73 in traits else 0
    if 30 in traits:
        m //= 2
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
    if mode == 3 and 66 not in traits:
        a += int(ea * 0.05)
        initial = int(ed * 0.7)
    bonus = 2 if 53 in traits and mode else 0
    magical = d * 0.7 if 7 in traits else 0
    first = 5 if 61 in traits else 3 if 27 in traits else 0

    def loss(off):
        armor = ed - (0 if off else ed // 20) + bonus * (ed // 10)
        attack = max(0, a - armor)
        abyss = int((attack + magic) * times * ratio) if 69 in traits else 0
        per = int(magic * times + attack * times * ratio)
        r = max(
            0,
            (life - drain + abyss // 10 - initial - 1) // per + first - 2 * (mode == 3),
        )
        if 56 in traits:
            mirror = int((ea + ed) / ((magic + attack) * times * ratio) + 0.99999999)
            if mirror >= 10:
                return 10**12
            r = (r - 1) * 9 // (10 - mirror) + 1
        heal = m * 3 * (r + 1) // (200 if mode == 5 else 100)
        b = max(
            0,
            int(
                max(0, ea - ea // 20 + bonus * (ea // 10) + abyss // 10 - d + magical)
                * hits
                * r
            )
            + purge
            - m
            + abyss,
        )
        if mode == 3:
            b -= b // 10
        if 59 in traits:
            b = b * (ea + ed) // (max(a, armor) + d)
        if buff > 0:
            b = b * 4 // 5
        if not off:
            b = b * 19 // 20
        b -= heal
        if mode == 2:
            b = b * 19 // 20 - drain
        if 66 in traits:
            b = max(b, drain - life)
        if 74 in traits:
            b = max(b, -((life - drain + 1) // 2))
        return b

    return min(loss(False), loss(True))


class Mansion:
    def __init__(self, path=None):
        data = json.loads(
            Path(path or Path(__file__).with_name("mansion.json")).read_text()
        )
        self.events = data["events"]
        self.enemies = {
            int(k): (*v[:-1], tuple(v[-1])) for k, v in data["enemies"].items()
        }
        self.edges = [sum(1 << j for j in row[-1]) for row in self.events]

        def mask(kind):
            return sum(1 << i for i, e in enumerate(self.events) if e[3] == kind)

        self.arena = next(bits(mask("arena")))
        self.jail = mask("jail")
        self.landing = self.edges[next(bits(self.jail))]
        self.required = ((1 << len(self.events)) - 1) ^ mask("door")
        self.clones = mask("clone")
        self.seals = mask("seal")
        self.swap = mask("swap")
        self.trigger = 1 << data["clone_trigger"]
        self.initial = State(*data["initial"], 0, sum(1 << i for i in data["start"]))

    def won(self, s):
        return not s.enemy and s.done & self.required == self.required

    def _reach(self, done, i):
        # Reconnect previously cleared rooms, never traverse the jail trigger again.
        seen = self.edges[i]
        active = done & ~self.jail
        pending = seen & active
        while pending:
            b = pending & -pending
            pending ^= b
            added = self.edges[b.bit_length() - 1] & ~seen
            seen |= added
            pending |= added & active
        return seen & ~done

    def damage(self, s, i, mode=0, buff=None):
        foe = self.enemies[self.events[i][4]]
        drain = min(s.hp // 4, foe[0] // 10) if mode == 2 else 0
        b = s.buff if buff is None else buff
        return _damage(
            foe,
            s.a,
            s.d,
            s.m,
            1800 if s.rank == 37 else 4000,
            mode,
            (b > 0) - (b < 0),
            drain,
        )

    def step(self, s, action):
        if type(action) is not int or action < 0 or self.won(s):
            raise ValueError("invalid action")
        hp, a, d, m, q, xp, rank, done, front, y, r, b, jail, enemy, stores, turn = s
        if enemy:
            use, cmd = divmod(action, 8)
            if use > stores:
                raise ValueError("insufficient refills")
            hp, enemy, q, stores, turn = strike(
                (hp, enemy, min(50, q + 10 * use), stores - use, turn),
                cmd,
                a,
                d,
                m,
                1800 if rank == 37 else 4000,
            )
            if enemy > 0:
                return s._replace(hp=hp, qi=q, enemy=enemy, stores=stores, turn=turn)
            q = min(50, q + 10 * stores)
            i = self.arena
            xp += self.events[i][4][-1]
            kind = "arena"
        else:
            i = action % 512
            skill, mode = divmod(action // 512, 6)
            if not front >> i & 1 or skill > 3:
                raise ValueError(f"unreachable event or invalid code {i}")
            kind, v = self.events[i][3:5]
            if kind in ("fight", "clone"):
                fee = FEES[skill] + COST[mode]
                if fee > q:
                    raise ValueError("insufficient qi")
                if skill:
                    b = (0, 4, -4, 0)[skill]
                hp -= self.damage(s, i, mode, b)
                if hp <= 0:
                    raise ValueError("dead")
                b -= (b > 0) - (b < 0)
                xp += self.enemies[v][3]
                q = min(50, q - fee + (3 if jail else 1))
            elif action != i:
                raise ValueError("skill outside combat")
            elif kind == "bottle":
                hp += v[0]
                q = min(50, q + v[1])
            elif kind == "gem":
                a += v[0]
                d += v[1]
                m += v[2]
            elif kind in ("door", "key"):
                n = 1 if kind == "key" else -1
                if v == 1:
                    y += n
                else:
                    r += n
                if min(y, r) < 0:
                    raise ValueError("missing key")
            elif kind == "arena":
                return s._replace(
                    hp=hp + v[0],
                    qi=min(50, q + v[1]),
                    enemy=10000000,
                    stores=v[2],
                    front=0,
                    buff=0,
                )
            elif kind == "jail":
                q = b = 0
                jail = True
        if rank == 37 and xp >= 35990000:
            rank = 38
            xp -= 35990000
            a += 2072
            d += 2037
            m += 2014
        if jail and front == self.landing and kind != "jail":
            front = 0  # teleport lands on a blocked bottle, step off to just one side
        done |= 1 << i
        if kind in ("jail", "swap", "up"):
            front = self.edges[i] & ~done
        elif kind == "arena" or (kind == "door" and self.events[i][4] == 3):
            front = self._reach(done, i)
        else:
            front = (front | self.edges[i]) & ~done
        if not jail:
            front &= ~self.swap
        if not done >> self.arena & 1:
            front &= ~self.seals
        if not done & self.trigger:
            front &= ~self.clones
        if done & self.clones == self.clones:
            y = r = front = 0
        return State(hp, a, d, m, q, xp, rank, done, front, y, r, b, jail)

    def options(self, s, i=None):
        if s.enemy:
            if i is not None:
                return
            actions = range(8 * (s.stores + 1))
        elif i is None:
            for j in bits(s.front):
                yield from self.options(s, j)
            return
        elif not 0 <= i < len(self.events) or not s.front >> i & 1:
            return
        elif self.events[i][3] in ("fight", "clone"):
            actions = (
                encode(i, m, k)
                for k in range(4)
                if k != 3 or s.buff
                for m in range(6)
                if COST[m] + FEES[k] <= s.qi
            )
        else:
            actions = [i]
        for action in actions:
            try:
                t = self.step(s, action)
            except ValueError:
                continue
            yield action, t

    def replay(self, moves):
        if type(moves) is not list:
            raise ValueError("expected JSON array")
        s = self.initial
        for n, action in enumerate(moves, 1):
            try:
                s = self.step(s, action)
            except ValueError as exc:
                raise ValueError(f"step {n}: {exc}") from exc
        return s

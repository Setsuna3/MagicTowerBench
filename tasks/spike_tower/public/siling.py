"""Public simulator for the fixed three-floor Siling Tower component map."""

from typing import NamedTuple
from pathlib import Path


def bits(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask -= bit


def mask(ids):
    return sum(1 << i for i in ids)


class State(NamedTuple):
    hp: int
    atk: int
    defense: int
    mdef: int
    exp: int
    rank: int
    keys: tuple
    rooms: int
    done: int
    front: int


class Siling:
    door = {0: 0, 1: 1, 2: 2, 6: 3}

    def __init__(self, path=None):
        rows = iter(
            [
                list(map(int, r.split()))
                for r in Path(path or Path(__file__).with_name("stage2_model.txt"))
                .read_text()
                .splitlines()
            ]
        )
        n, m, start, _, self.boss = next(rows)
        stats = next(rows)
        self.ranks = [next(rows) for _ in range(next(rows)[0])]
        self.rooms = [next(rows) for _ in range(n)]
        self.blocks = [next(rows) for _ in range(m)]
        self.gems = mask(i for i, r in enumerate(self.rooms) if any(r[:3]))
        self.monsters = mask(i for i, b in enumerate(self.blocks) if b[0] == 3)
        self.exits = [mask(r[9:]) for r in self.rooms]
        self.adj = [mask(b[12 : 12 + b[11]]) for b in self.blocks]
        self.links = [mask(b[13 + b[11] :]) for b in self.blocks]
        self.initial = self.free(
            self.collect(State(*stats, (0, 0, 0, 0), 0, 0, 0), 1 << start)
        )

    def collect(self, s, new):
        hp, a, d, m, xp, rank, keys, rooms, done, front = s
        for j in bits(new & ~rooms):
            da, dd, dm, dh, *rest = self.rooms[j]
            hp += dh
            a += da
            d += dd
            m += dm
            keys = tuple(keys[i] + rest[i] for i in range(4))
            front |= self.exits[j]
        return State(hp, a, d, m, xp, rank, keys, rooms | new, done, front & ~done)

    def cost(self, s, i):
        kind, hp, atk, defense, xp, first, magic, multi = self.blocks[i][:8]
        if kind in self.door:
            return 0 if s.keys[self.door[kind]] else None
        hit = s.atk - defense
        if hit <= 0:
            return None
        turns = (hp - 1) // hit + first
        return max(
            0, turns * multi * (atk if magic else max(0, atk - s.defense)) - s.mdef
        )

    def ready(self, s):
        return (
            s.done & self.monsters == self.monsters and s.rooms & self.gems == self.gems
        )

    def won(self, s):
        return bool(s.done & (1 << self.boss))

    def legal(self, s):
        return {
            i: c
            for i in bits(s.front)
            if (i != self.boss or self.ready(s))
            and (c := self.cost(s, i)) is not None
            and c < s.hp
        }

    def _apply(self, s, i, c):
        hp, a, d, m, xp, rank, keys, rooms, done, front = s
        kind = self.blocks[i][0]
        if kind in self.door:
            k = self.door[kind]
            keys = keys[:k] + (keys[k] - 1,) + keys[k + 1 :]
        else:
            xp += self.blocks[i][4]
            while rank < len(self.ranks) and xp >= self.ranks[rank][0]:
                goal, da, dd, dm = self.ranks[rank]
                xp -= goal
                a += da
                d += dd
                m += dm
                rank += 1
        done |= 1 << i
        front = 0 if i == self.boss else (front | self.links[i]) & ~done
        t = State(hp - c, a, d, m, xp, rank, keys, rooms, done, front)
        return t if i == self.boss else self.collect(t, self.adj[i])

    def free(self, s):
        while True:
            for j in bits(s.front & self.monsters):
                if self.cost(s, j) == 0:
                    s = self._apply(s, j, 0)
                    break
            else:
                return s

    def step(self, s, i):
        if (
            type(i) is not int
            or not 0 <= i < len(self.blocks)
            or not (s.front >> i) & 1
        ):
            raise ValueError(f"unavailable action {i}")
        if i == self.boss and not self.ready(s):
            raise ValueError("missing monsters or gems")
        c = self.cost(s, i)
        if c is None or c >= s.hp:
            raise ValueError(f"cannot afford action {i} (cost={c}, hp={s.hp})")
        return self.free(self._apply(s, i, c))

    def replay(self, moves):
        if type(moves) is not list or len(moves) > len(self.blocks):
            raise ValueError("expected a list of action IDs")
        s = self.initial
        for k, i in enumerate(moves, 1):
            try:
                s = self.step(s, i)
            except ValueError as exc:
                raise ValueError(f"step {k}: {exc}") from exc
        return s

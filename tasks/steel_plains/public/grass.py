"""Public simulator for 光明崎岖 stage3_model.txt, only for this fixed level."""

import json
import sys
from typing import NamedTuple


class State(NamedTuple):
    hp: int
    atk: int
    defense: int
    mdef: int
    rooms: int
    killed: int


class Grass:
    def __init__(self, path):
        with open(path) as f:
            rows = iter([list(map(int, line.split())) for line in f if line.strip()])
        n, m, start, _, self.boss = next(rows)
        hp, a, d, md, xp, rank = next(rows)
        ranks = [next(rows) for _ in range(next(rows)[0])]
        self.rooms = [next(rows)[:4] for _ in range(n)]
        self.enemies = [next(rows) for _ in range(m)]
        assert (n, m, start, self.boss) == (23, 26, 12, 11)
        # Only the boss gives XP. It must die last, before any promotion.
        assert all(
            e[4] == 0 and not e[9] for i, e in enumerate(self.enemies) if i != self.boss
        )
        assert xp < ranks[rank][0] and all(
            e[-1] == 0 and e[11] + 13 == len(e) for e in self.enemies
        )
        self.promotion = ranks[rank][1:]
        assert (
            ranks[rank][0]
            <= xp + self.enemies[self.boss][4]
            < sum(r[0] for r in ranks[rank:])
        )
        self.adj = [sum(1 << j for j in e[12:-1]) for e in self.enemies]
        self.gems = sum(1 << i for i, r in enumerate(self.rooms) if any(r[:3]))
        self.initial = self.absorb(State(hp, a, d, md, 0, 0), 1 << start)

    def absorb(self, s, rooms):
        hp, a, d, md, seen, kills = s
        new = rooms & ~seen
        while new:
            bit = new & -new
            da, dd, dm, dh = self.rooms[bit.bit_length() - 1]
            hp, a, d, md = hp + dh, a + da, d + dd, md + dm
            new -= bit
        return State(hp, a, d, md, seen | rooms, kills)

    def legal(self, s):
        if self.won(s):
            return {}
        costs = {}
        for i, e in enumerate(self.enemies):
            if s.killed & (1 << i) or not s.rooms & self.adj[i]:
                continue
            if i == self.boss and s.rooms & self.gems != self.gems:
                continue
            _, hp, atk, defense, _, first, magic, multi, solid, vamp = e[:10]
            hit = s.atk - defense
            if hit <= 0:
                continue
            turns = (hp - 1) // (1 if solid else hit) + first
            dmg = turns * multi * (atk if magic else max(0, atk - s.defense))
            loss = max(0, dmg + (int(s.hp * 0.34) if vamp else 0) - s.mdef)
            if loss < s.hp:
                costs[i] = loss
        return costs

    def step(self, s, i):
        costs = self.legal(s)
        if type(i) is not int or i not in costs:
            raise ValueError(f"illegal enemy {i}")
        t = s._replace(hp=s.hp - costs[i], killed=s.killed | (1 << i))
        if i == self.boss:
            a, d, m = self.promotion
            return t._replace(atk=t.atk + a, defense=t.defense + d, mdef=t.mdef + m)
        return self.absorb(t, self.adj[i])

    def won(self, s):
        return bool(s.killed & (1 << self.boss))

    def replay(self, moves):
        if type(moves) is not list or len(moves) > len(self.enemies):
            raise ValueError("expected a list of up to 26 enemy IDs")
        s = self.initial
        for n, i in enumerate(moves, 1):
            try:
                s = self.step(s, i)
            except ValueError as e:
                raise ValueError(f"step {n}: {e}") from e
        return s


if __name__ == "__main__":
    g = Grass(sys.argv[1])
    try:
        s = g.replay(json.load(sys.stdin))
        print(json.dumps(dict(won=g.won(s), state=s._asdict(), costs=g.legal(s))))
    except ValueError as e:
        print(json.dumps(dict(won=False, error=str(e))))
        sys.exit(1)

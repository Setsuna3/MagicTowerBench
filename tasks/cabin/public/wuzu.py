"""Public simulator for the first room of the Wu clan territory (Map030)."""

from functools import lru_cache
from heapq import heappop, heappush
from pathlib import Path
from typing import NamedTuple


class State(NamedTuple):
    hp: int
    atk: int
    defense: int
    mdef: int
    done: int
    pos: int


class Wuzu:
    def __init__(self, path=None):
        rows = iter(
            list(map(int, line.split()))
            for line in Path(path or Path(__file__).with_name("stage6a.in"))
            .read_text()
            .splitlines()
        )
        n, start, self.exit, hp, a, d, m, xp, rank, qi, enabled = next(rows)
        self.enemies = {}
        for eid, *data in rows:
            if not eid:
                break
            self.enemies[eid] = tuple(data)
        self.tiles = list(rows)
        assert len(self.tiles) == n < 128 and not enabled
        self.kind = [r[3] for r in self.tiles]
        self.neighbors = [tuple(i for i in r[9:] if i >= 0) for r in self.tiles]
        assert all(
            j in self.neighbors[i] for j, adj in enumerate(self.neighbors) for i in adj
        )
        assert (
            rank == 9
            and xp + sum(self.enemies[t][3] for t in self.kind if t >= 100) < 5000
        )
        self.required = sum(
            1 << i
            for i, t in enumerate(self.kind)
            if t == 6 or (t >= 100 and self.enemies[t][3])
        )
        self.events = sum(1 << i for i, t in enumerate(self.kind) if t)
        sources = [
            (i, self.enemies[t][-1])
            for i, t in enumerate(self.kind)
            if t >= 100 and self.enemies[t][-1]
        ]
        self.beams = [
            sum(
                1 << i
                for i, power in sources
                if row[1] == self.tiles[i][1] or row[2] == self.tiles[i][2]
            )
            for row in self.tiles
        ]
        assert all(power == 100 for _, power in sources)
        self.initial = self._auto(State(hp, a, d, m, 0, start))

    @lru_cache(maxsize=8192)
    def _damage(self, t, a, d, m):
        hp, atk, defense, _, first, hits, solid, borrow, anti, _ = self.enemies[t]
        best = None
        swords = ((0, 0), (75, 50), (125, 50)) if borrow else ((0, 0),)
        shields = ((0, 0), (75, 50), (125, 100)) if borrow else ((0, 0),)
        for da, ma in swords:
            for dd, md in shields:
                ca, cd, cm = a - da, d - dd, m - ma - md
                ed = max(defense, cd) if borrow else defense
                ea = max(atk, ca) if borrow else atk
                if ca <= ed:
                    continue
                turns = (hp - 1) // (1 if solid else ca - ed) + first
                loss = max(
                    0, max(0, ea - cd) * hits * turns - (cm // 2 if anti else cm)
                )
                if best is None or loss < best:
                    best = loss
        return best

    def damage(self, s, i):
        return self._damage(self.kind[i], s.atk, s.defense, s.mdef)

    def laser(self, s, i):
        return (self.beams[i] & ~s.done).bit_count() * 100

    def _auto(self, s):
        hp, a, d, m, done, pos = s
        while True:
            before = done
            trapped = self.beams[pos] & ~done
            queue = [pos]
            seen = {pos}
            for u in queue:
                for i in self.neighbors[u]:
                    if i in seen or i == self.exit:
                        continue
                    seen.add(i)
                    t = self.kind[i]
                    if t and not (done >> i & 1):
                        if t == 6 and self.tiles[i][6]:
                            continue
                        if t >= 100 and self._damage(t, a, d, m) != 0:
                            continue
                        if t in (6, 7):
                            dh, da, dd, dm = self.tiles[i][4:8]
                            hp, a, d, m = hp + dh, a + da, d + dd, m + dm
                        done |= 1 << i
                    if not trapped and not (self.beams[i] & ~done):
                        queue.append(i)
            if done == before:
                return State(hp, a, d, m, done, min(queue))

    def won(self, s):
        return s.pos == self.exit and s.done & self.required == self.required

    def legal(self, s):
        if s.pos == self.exit:
            return {}
        actions = {}
        queue = [s.pos]
        seen = {s.pos}
        trapped = self.laser(s, s.pos)
        for u in queue:
            for i in self.neighbors[u]:
                if i in seen:
                    continue
                seen.add(i)
                if i == self.exit:
                    if s.done & self.required != self.required:
                        continue
                elif self.kind[i] and not (s.done >> i & 1):
                    cost = 0 if self.kind[i] == 6 else self.damage(s, i)
                    if cost is not None and cost < s.hp:
                        actions[i] = cost
                    continue
                cost = self.laser(s, i)
                if not cost and not trapped and i != self.exit:
                    queue.append(i)
                elif cost < s.hp:
                    actions[128 + i] = cost
        return actions

    def _apply(self, s, action, cost):
        if action < 128:
            t = s._replace(
                hp=s.hp - cost,
                done=s.done | (1 << action),
                defense=s.defense + self.tiles[action][6],
            )
        else:
            t = s._replace(hp=s.hp - cost, pos=action - 128)
        return t if t.pos == self.exit else self._auto(t)

    def step(self, s, action):
        if type(action) is not int or (cost := self.legal(s).get(action)) is None:
            raise ValueError(f"illegal action {action}")
        return self._apply(s, action, cost)

    def successors(self, s):
        for action, cost in self.legal(s).items():
            yield action, self._apply(s, action, cost)

    def options(self, s):
        """List (flat action list, state) to the next interaction or exit.

        Unchanged tiles and inventory imply fixed movement costs. For any
        position keep the cheapest walk. Stop at the first changed event.
        """
        heap = [(-s.hp, [], s)]
        reach = {s.pos: s.hp}
        result = {}
        while heap:
            neg_hp, path, u = heappop(heap)
            if reach[u.pos] > -neg_hp:
                continue
            for i, t in self.successors(u):
                if t.done != s.done or self.won(t):
                    key = (t.done, t.pos)
                    if key not in result or t.hp > result[key][1].hp:
                        result[key] = (path + [i], t)
                elif t.hp > reach.get(t.pos, 0):
                    reach[t.pos] = t.hp
                    heappush(heap, (-t.hp, path + [i], t))
        return list(result.values())

    def replay(self, moves):
        if type(moves) is not list:
            raise ValueError("expected a list of action IDs")
        s = self.initial
        for k, action in enumerate(moves, 1):
            try:
                s = self.step(s, action)
            except ValueError as exc:
                raise ValueError(f"step {k}: {exc}") from exc
        return s

from __future__ import annotations

from collections import defaultdict

from dataclasses import dataclass, replace

FLOORS = (20, 101, 100, 7, 10, 12, 13, 14, 15, 16, 9, 11, 19, 21)

HIDDEN = (22, 23, 24)

DOORS = {'黄门': 'yellow', '蓝门': 'blue', '红门': 'red', '铁门': 'iron', '绿门': 'green'}

STORE = ('attack', 'defence', 'heal', 'yellow')

COST = (25, 25, 25, 50)

def bits(mask):
    while mask:
        b = mask & -mask
        yield (b.bit_length() - 1)
        mask ^= b

@dataclass(frozen=True, slots=True)
class Enemy:
    name: str
    hp: int
    attack: int
    defence: int
    gold: int
    traits: frozenset
    hits: int

@dataclass(frozen=True, slots=True)
class Event:
    mid: int
    eid: int
    x: int
    y: int
    kind: str
    value: int = 0

    @property
    def key(self):
        return f'{self.mid}.{self.eid}'

@dataclass(frozen=True, slots=True)
class State:
    hp: int = 200
    cap: int = 400
    attack: int = 1
    defence: int = 1
    shield: int = 0
    weapon: int = 0
    armour: int = 0
    gold: int = 0
    yellow: int = 1
    blue: int = 1
    red: int = 1
    green: int = 0
    iron: int = 0
    portable: int = 0
    stock: tuple = (0, 0, 0, 0)
    purchases: int = 0
    treated: bool = False
    drank_green: bool = False
    kills: int = 0
    hate: int = 0
    highest: int = 1
    done: int = 0
    front: int = 0

    @property
    def atk(self):
        return self.attack + self.weapon

    @property
    def df(self):
        return self.defence + self.armour

    def summary(self):
        return f'F{self.highest} HP {self.hp}/{self.cap} A/D/M {self.atk}/{self.df}/{self.shield} G {self.gold} Y/B/R {self.yellow}/{self.blue}/{self.red} kills {self.kills} purchases {self.purchases} stock {self.stock}'

class Invalid(ValueError):
    pass

def damage(s, e, opening=0):
    """Scripts 108–113, CE21. No staff, talents, ailment or reinforcement."""
    t = e.traits
    other = t - {4, 5, 7, 8, 9, 10, 13, 15, 17, 21, 29, 31, 34, 121}
    if other:
        raise Invalid(f'unmodelled traits {other}')
    attack, defence = (s.atk, s.df) if 13 in t else (e.attack, e.defence)
    if s.atk <= defence:
        raise Invalid('cannot penetrate')
    hit = 1 if 4 in t else s.atk - defence
    turns = (e.hp - 1) // hit + int(5 in t)
    raw = attack if 7 in t or 121 in t else max(0, attack - s.df)
    per_turn = raw * (e.hits if 8 in t else 1)
    if 15 in t:
        per_turn += int(s.atk * 0.1)
    base = per_turn * turns if turns and per_turn else -s.shield
    extra = (int(s.df * 0.9) if 10 in t else 0) + (3 * s.shield if 17 in t else 0)
    if 31 in t:
        extra += attack * (4 if s.shield < attack else 1)
    result = max(0, opening + base + extra - s.shield)
    if 21 in t:
        result += s.hate
    if 34 in t and s.hp < s.cap // 2:
        result *= 2
    return result

def buy(s, item):
    """M013 EV008. V162..165 are shared across merchant appearances."""
    i = STORE.index(item)
    if s.stock[i] <= 0:
        raise Invalid('out of stock')
    if s.gold < COST[i]:
        raise Invalid('insufficient gold')
    stock = list(s.stock)
    stock[i] -= 1
    change = {'hp': min(s.cap, s.hp + 200)} if item == 'heal' else {item: getattr(s, item) + 1}
    return replace(s, gold=s.gold - COST[i], stock=tuple(stock), purchases=s.purchases + 1, **change)

class World:
    """Every action costs one event. Reachability is monotone in this subset."""
    floors = FLOORS
    offset = 0
    origin = (20, 12, 12)
    attachments = ((9, 76, 22, 7), (11, 89, 23, 7), (19, 74, 24, 7))
    sides = HIDDEN
    extra_links = ()
    walk_fields = False
    moved_events = {}

    def initial(self):
        if self.easy:
            return State(front=self.start, attack=3, defence=3, shield=10, yellow=3, blue=2, portable=1)
        return State(front=self.start)

    def step(self, s, action):
        if action in ('treat', 'drink_green'):
            if s.purchases < 3 or not s.front >> self.shop & 1:
                raise Invalid('requires 3 merchant transactions and shop access')
            if s.treated or s.drank_green:
                raise Invalid('merchant green bottle already spent')
            if action == 'drink_green':
                return replace(s, hp=min(s.cap, s.hp + 500), drank_green=True)
            return replace(s, treated=True)
        if action.startswith('buy.'):
            if not s.front >> self.shop & 1:
                raise Invalid('merchant unreachable')
            if action[4:] not in STORE:
                raise Invalid('unknown merchandise')
            return buy(s, action[4:])
        if action == 'portable':
            if not s.portable:
                raise Invalid('no portable bottle')
            return replace(s, hp=min(s.cap, s.hp + 500 + s.cap // 5), portable=s.portable - 1)
        if action not in self.idx:
            raise Invalid(f'unknown or excluded event {action}')
        return self.apply(s, self.idx[action])

    def apply(self, s, i):
        b = 1 << i
        if not s.front & b:
            raise Invalid('already cleared' if s.done & b else 'unreachable')
        e = self.events[i]
        k, v = (e.kind, e.value)
        changes = {}
        if k in self.requires:
            req = self.requires[k]
            if not s.done >> self.idx[req] & 1:
                raise Invalid('requires ' + req)
            if k == 'rescue':
                if not s.treated:
                    raise Invalid('SW97 required')
                changes['green'] = s.green + 1
        elif k == 'fight':
            changes.update(self.fight(s, e))
        elif k in DOORS.values():
            if getattr(s, k) < 1:
                raise Invalid('missing ' + k)
            changes[k] = getattr(s, k) - 1
        elif k == 'heal':
            changes['hp'] = min(s.hp + v, s.cap)
        elif k in ('armour', 'weapon'):
            changes[k] = max(v, getattr(s, k))
        elif k in ('cap', 'gold', 'attack', 'defence', 'shield') or k.startswith('key_'):
            field = k.removeprefix('key_')
            changes[field] = max(0, getattr(s, field) + v)
        elif k == 'ascend':
            changes['highest'] = max(s.highest, v)
        elif k == 'guard_gate':
            if s.done & self.triggers != self.triggers:
                raise Invalid('two guards required')
        elif k == 'hidden':
            if not s.done & self.third:
                raise Invalid('V182 < 3')
        elif k == 'gift':
            changes.update(attack=s.attack + 1, yellow=s.yellow + 1)
        elif k == 'init_shop':
            changes['stock'] = (2, 2, 1, 2)
        elif k == 'restock':
            changes['stock'] = tuple((a + b for a, b in zip(s.stock, (10, 10, 5, 5))))
        elif k == 'toll' or k.startswith('wander_'):
            if k == 'wander_M' and s.done & self.wander != self.wander:
                raise Invalid('V182 < 2')
            if s.gold < v:
                raise Invalid('insufficient gold')
            changes['gold'] = s.gold - v
            if k == 'wander_A':
                changes['attack'] = s.attack + 1
            elif k == 'wander_D':
                changes['defence'] = s.defence + 1
            elif k == 'wander_M':
                changes['shield'] = s.shield + 5
        elif k == 'shop':
            raise Invalid('specify buy.attack, buy.defence, buy.heal or buy.yellow')
        elif k not in ('fly', 'story', 'wall', 'question', 'landlady'):
            changes.update(self.extra_event(s, e))
        neighbors = 0 if k in ('gift', 'landlady', 'question', 'rescue', 'shrine') else self.edges[i]
        front = (s.front | neighbors) & ~(s.done | b)
        if k == 'rescue':
            front &= ~self.room2
        return replace(s, done=s.done | b, front=front, **changes)

    def fight(self, s, e):
        enemy = self.enemies[e.value]
        cost = damage(s, enemy)
        if cost >= s.hp:
            raise Invalid(f'lethal {cost} vs {s.hp}')
        return dict(hp=s.hp - cost, gold=s.gold + enemy.gold, kills=s.kills + 1, hate=(0 if 21 in enemy.traits else s.hate) + 2)

    def extra_event(self, s, e):
        raise Invalid('unknown kind ' + e.kind)

from collections import defaultdict, deque

from dataclasses import dataclass, replace

from functools import lru_cache

from heapq import heappop, heappush

LAVA = (26, 27, 29, 31, 32)

LINKS = ((25, 84, 26, 10), (26, 12, 27, 10), (27, 11, 29, 10), (29, 11, 31, 7), (31, 33, 32, 7))

LINK_START = {(m, i) for m, i, _, _ in LINKS}

LINK_END = {(n, j) for _, _, n, j in LINKS}

@dataclass(frozen=True, slots=True)
class Journey(State):
    pos: tuple = (20, 12, 12)
    field_loss: int = 0
    net_loss: int = 0
    badge: int = 0
    jade: bool = False
    blessing: bool = False

def adjacent(pos):
    m, x, y = pos
    for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
        yield (m, x + dx, y + dy)

class Expedition(World):
    floors = FLOORS + (25, 30, 33, 36, 37, 38)
    sides = HIDDEN + LAVA
    extra_links = LINKS
    walk_fields = True

    def initial(self):
        base = super().initial()
        return Journey(**{k: getattr(base, k) for k in State.__slots__})

    @lru_cache(maxsize=2048)
    def route(self, first, last):
        todo = deque([(first,)])
        seen = {first}
        while todo:
            path = todo.popleft()
            if path[-1] == last:
                return path
            for n in self.tree[path[-1]]:
                if n not in seen:
                    todo.append(path + (n,))
                    seen.add(n)
        raise Invalid('maps disconnected')

    @lru_cache(maxsize=2048)
    def distances(self, pos, local_done, pinch=(), health=0):
        m = pos[0]
        active = [a for a in self.sources[m] if not local_done & a[0]]
        power = 2 + (self.charges[m] & ~local_done).bit_count()
        found = {pos: 0}
        q = [(0, pos)]
        while q:
            d, u = heappop(q)
            if found[u] < d:
                continue
            for v in adjacent(u):
                if v not in self.tiles:
                    continue
                idx = self.by_pos.get(v)
                if idx is not None and (self.events[idx].kind in ('shrine', 'merchant') or not local_done >> idx & 1):
                    continue
                _, x, y = v
                nd = d
                if hasattr(self, 'hazards'):
                    nd += self.hazards.get(v, 0)
                for _, ex, ey, r, loss in active:
                    dx, dy = (abs(x - ex), abs(y - ey))
                    if max(dx, dy) <= r if r else dx + dy == 1:
                        nd += loss * power // 2
                if (x, y) in pinch:
                    nd += max(0, health - d) // 2
                if nd < found.get(v, 10 ** 15):
                    found[v] = nd
                    heappush(q, (nd, v))
        return found

    def walk_map(self, s, pos, cost):
        return self.distances(pos, s.done & self.map_bits[pos[0]])

    def approach(self, s, target):
        """Return minimum walking damage and a concrete adjacent interaction tile."""
        if s.pos[0] not in self.locations and target[0] not in self.locations:
            return (0, target)
        path = self.route(s.pos[0], target[0])
        pos = s.pos
        cost = 0
        for a, b in zip(path, path[1:]):
            if a in self.locations:
                exit_tile = self.portals[a, b]
                options = self.walk_map(s, pos, cost)
                if exit_tile not in options:
                    raise Invalid(f'exit blocked {a} -> {b}')
                cost += options[exit_tile]
            pos = self.portals[b, a]
        if target[0] in self.locations:
            reached = self.walk_map(s, pos, cost)
            choices = [(reached[v], v) for v in adjacent(target) if v in reached]
            if not choices:
                raise Invalid(f'no walk to {target}')
            d, where = min(choices)
            return (cost + d, where)
        return (cost, target)

    def arrive(self, s, target):
        d, pos = self.approach(s, target)
        if d >= s.hp:
            raise Invalid(f'lethal field {d} vs {s.hp}')
        return replace(s, hp=s.hp - d, field_loss=s.field_loss + d, pos=pos)

    def step(self, s, action):
        if action == 'revisit':
            if s.blessing or not self.cleared(s, '33.10') or (not self.cleared(s, '23.33')):
                raise Invalid('M035 needs V197=4 and prior rescue')
            return replace(self.arrive(s, (11, 7, 11)), blessing=True)
        if action.startswith('buy.') or action in ('treat', 'drink_green'):
            s = self.arrive(s, (13, 16, 12))
        return super().step(s, action)

    def apply(self, s, i):
        e = self.events[i]
        if s.front >> i & 1:
            s = self.arrive(s, (e.mid, e.x, e.y))
        return super().apply(s, i)

    def cleared(self, s, key):
        return bool(s.done & 1 << self.idx[key])

    def extra_event(self, s, e):
        k = e.kind
        if k == 'net':
            loss = 60 if s.jade else 100
            if s.hp <= loss:
                raise Invalid(f'lethal net {loss} vs {s.hp}')
            return dict(hp=s.hp - loss, net_loss=s.net_loss + loss)
        if k == 'portal':
            return {}
        if k == 'feather':
            return dict(attack=s.attack + 1, defence=s.defence + 1, shield=s.shield + 1, cap=s.cap + 100)
        if k == 'badge':
            return dict(badge=s.badge + 1)
        if k == 'jade':
            if s.done & self.jade_mask != self.jade_mask:
                raise Invalid('V207 < 4')
            return dict(jade=True)
        if k == 'corewall':
            if s.done & self.core_mask != self.core_mask:
                raise Invalid('V206 < 6')
            return {}
        if k == 'william':
            if not s.jade:
                raise Invalid('SW175 required')
            return dict(pos=(33, 7, 8))
        if k == 'storygate':
            if not s.blessing:
                raise Invalid('V197 < 5')
            return {}
        return super().extra_event(s, e)

class Flights(Expedition):

    def approach(self, s, target):
        base = super().approach(s, target)
        if base[0] == 0 or not self.cleared(s, '20.16') or s.highest >= 20:
            return base
        m, n = (s.pos[0], target[0])
        if m in LAVA or n in LAVA:
            return base
        if m not in self.floors or n not in self.floors:
            return base
        start = 0
        if n not in self.locations:
            return (start, target)
        if start >= base[0]:
            return base
        for j, stair in self.tree[n].items():
            if j not in self.floors or self.floors.index(j) >= s.highest:
                continue
            costs = self.walk_map(s, stair, start)
            base = min([base] + [(start + costs[v], v) for v in adjacent(target) if v in costs])
        return base

from dataclasses import replace

class Summit(Flights):

    def fight(self, s, e):
        traits = self.enemies[e.value].traits
        if 10 in traits and traits.intersection({7, 121}) and (13 not in traits):
            s = replace(s, armour=0)
        return super().fight(s, e)

    def apply(self, s, i):
        t = super().apply(s, i)
        if self.events[i].kind == 'william':
            front = t.front
            for cell in self.walk_map(t, t.pos, 0):
                for v in adjacent(cell):
                    if v in self.by_pos:
                        front |= 1 << self.by_pos[v]
            t = replace(t, front=front & ~t.done)
        return t

    def crossing(self, s, target):
        """When 33.11 remains closed, connect visited floors by CE9.
        The only side trip supported here is walking back to F15 from lava.
        Return the walk legs to the flyer and the stair landing(s).
        """
        if not self.cleared(s, '33.10') or self.cleared(s, '33.11'):
            return None
        m, n = (s.pos[0], target[0])
        upper = self.floors[16:]
        if (m in upper) == (n in upper):
            return None
        if not self.cleared(s, '20.16') or not 18 <= s.highest < 20:
            raise Invalid('flight unavailable at closed gate')
        legs = []
        if m in LAVA:
            path = self.route(m, 25)
            for a, b in zip(path, path[1:]):
                legs.append((self.portals[a, b], self.portals[b, a]))
            m = 25
        if n in LAVA:
            n = 25
        if n not in self.floors[:s.highest] or m not in self.floors[:s.highest]:
            raise Invalid('unvisited floor')
        if n == 33:
            jumps = [self.portals[36, 33], self.portals[33, 36]]
        else:
            direction = -1 if n in upper else 1
            j = self.floors[self.floors.index(n) + direction]
            jumps = [self.portals[n, j]]
        return (legs, jumps)

    def approach(self, s, target):
        trip = self.crossing(s, target)
        if not trip:
            return super().approach(s, target)
        legs, jumps = trip
        pos = s.pos
        loss = 0
        for exit_tile, arrival in legs:
            costs = self.walk_map(s, pos, loss)
            if exit_tile not in costs:
                raise Invalid('cannot leave lava')
            loss += costs[exit_tile]
            pos = arrival
        cost, where = Expedition.approach(self, replace(s, pos=jumps[-1]), target)
        return (loss + cost, where)

from dataclasses import dataclass, replace

ARENA = (39, 41, 42, 43, 44, 45, 46, 47, 48)

LINKS = ((39, 10, 41, 10), (41, 11, 42, 11), *((m, 10, m + 1, 11) for m in range(42, 48)))

FORWARD = {(m, i) for m, i, _, _ in LINKS}

BACK = {(n, j) for _, _, n, j in LINKS}

@dataclass(frozen=True, slots=True)
class Round(Journey):
    growth: int = 0
    theft: int = 0

def enter(s, world):
    return Round(**{k: getattr(s, k) for k in Journey.__slots__ + State.__slots__ if k not in ('done', 'front', 'pos')}, pos=world.origin, done=0, front=world.start)

class Arena(Expedition):
    moved_events = {(44, 55): (16, 7)}
    floors = ()
    sides = ARENA
    origin = (39, 12, 12)
    attachments = ()
    extra_links = LINKS

    def walk_map(self, s, pos, cost):
        m = pos[0]
        pinch = set()
        for i in bits(self.map_bits[m] & ~s.done):
            e = self.events[i]
            if e.kind != 'fight' or e.value != 69:
                continue
            for dx, dy in [(1, 0), (0, 1)]:
                j = self.by_pos.get((m, e.x + 2 * dx, e.y + 2 * dy))
                if j is not None and (not s.done >> j & 1) and (self.events[j].kind == 'fight') and (self.events[j].value == 69):
                    if self.battle_cost(s, e) > 0:
                        pinch.add((e.x + dx, e.y + dy))
        return self.distances(pos, s.done & self.map_bits[m], tuple(sorted(pinch)), s.hp - cost if pinch else 0)

    def step(self, s, action):
        if self.cleared(s, '43.37') and (not all((self.cleared(s, k) for k in ('43.38', '43.39', '43.41')))):
            if action not in ('43.38', '43.39', '43.41'):
                raise Invalid('trapped in 43')
        if self.cleared(s, '43.32') and (not self.cleared(s, '43.37')) and (action != '43.37'):
            raise Invalid('trigger tournament fight')
        if self.cleared(s, '44.33') and (not self.cleared(s, '44.55')) and (action != '44.55'):
            raise Invalid('trapped in 44')
        if self.cleared(s, '44.37') and (not self.cleared(s, '44.33')) and (action != '44.33'):
            raise Invalid('trigger muscle contestant')
        if self.cleared(s, '44.10') and (not self.cleared(s, '45.39')) and (action != '45.39'):
            raise Invalid('SW185, trapped in 45')
        if self.cleared(s, '46.59') and (not self.cleared(s, '46.61')) and (action != '46.61'):
            raise Invalid('SW188, trapped in 46')
        if self.cleared(s, '46.104') and (not self.cleared(s, '46.59')) and (action != '46.59'):
            raise Invalid('trigger double swords')
        if action.startswith('buy.'):
            if not self.cleared(s, '41.58'):
                raise Invalid('merchant unavailable')
            return buy(self.arrive(s, (41, 13, 7)), action[4:])
        return super().step(s, action)

    def battle_cost(self, s, e):
        enemy = self.enemies[e.value]
        if 32 in enemy.traits:
            boost = 1 + s.growth * 0.1
            enemy = replace(enemy, attack=int(enemy.attack * boost), defence=int(enemy.defence * boost))
        enemy = replace(enemy, traits=enemy.traits - {24, 32})
        if 13 in enemy.traits and (7 in enemy.traits or 121 in enemy.traits):
            return min(damage(s, enemy), damage(replace(s, armour=0), enemy))
        return damage(s, enemy)

    def fight(self, s, e):
        d = self.battle_cost(s, e)
        if d >= s.hp:
            raise Invalid(f'lethal {d} vs {s.hp}')
        enemy = self.enemies[e.value]
        return dict(hp=s.hp - d, gold=s.gold + enemy.gold, hate=(0 if 21 in enemy.traits else s.hate) + 2, kills=s.kills + 1, growth=s.growth + int(32 in enemy.traits))

    def apply(self, s, i):
        e = self.events[i]
        if e.kind == 'guardwall' and e.key not in ('43.32', '44.37', '46.104'):
            targets = {43: ['43.37', '43.38', '43.39', '43.41'], 44: ['44.55'], 45: ['45.39'], 46: ['46.61'], 47: ['47.43', '47.44']}
            if not all((self.cleared(s, k) for k in targets[e.mid])):
                raise Invalid('gate locked')
        if e.key == '44.55' and (not self.cleared(s, '44.33')):
            raise Invalid('SW184')
        if e.key in ('44.14', '44.15', '44.16', '44.18', '45.52', '47.95', '47.60') and (not self.cleared(s, '44.55')):
            raise Invalid('V200<1')
        if (e.kind == 'box' and e.value == 2 or e.key == '45.43') and (not self.cleared(s, '45.39')):
            raise Invalid('V200<2')
        if e.key in ('46.60', '46.107') and (not self.cleared(s, '46.61')):
            raise Invalid('SW189')
        t = super().apply(s, i)
        if e.kind == 'merchant':
            t = replace(t, front=s.front & ~(1 << i))
        return t

    def extra_event(self, s, e):
        if e.kind == 'box':
            return dict(yellow=s.yellow + 2, blue=s.blue + 1)
        if e.kind == 'merchant':
            return dict(stock=tuple((a + b for a, b in zip(s.stock, (10, 10, 0, 0)))))
        if e.kind == 'thief':
            if s.yellow:
                return dict(yellow=s.yellow - 1, theft=s.theft + 1)
            if s.hp <= 500:
                raise Invalid('thief lethal')
            return dict(hp=s.hp - 500, theft=s.theft + 1)
        if e.kind in ('guardwall', 'trap', 'finish'):
            return {}
        return super().extra_event(s, e)

from dataclasses import replace, dataclass

DEEP = (51, 53, 54, 55, 56)

NEW = ((32, 9, 51, 7), (51, 82, 53, 32), (53, 33, 54, 32), (54, 33, 55, 32), (55, 33, 56, 32))

@dataclass(frozen=True, slots=True)
class Explorer(Journey):
    growth: int = 0
    theft: int = 0
    cooled: bool = False

class Depths(Expedition):
    floors = ()
    attachments = ()
    sides = LAVA + DEEP
    extra_links = LINKS[1:] + NEW
    origin = (32, 15, 4)

    def step(self, s, k):
        if k == 'freeze':
            if s.cooled or not self.cleared(s, '56.37') or s.badge < 1:
                raise Invalid('ice badge required')
            return replace(self.arrive(s, (56, 12, 9)), badge=s.badge - 1, cooled=True)
        if k.startswith('buy.') or k in ('revisit', 'treat'):
            raise Invalid('tower closed')
        return super().step(s, k)

    def apply(self, s, i):
        e = self.events[i]
        if e.key == '56.36' and (not s.cooled):
            raise Invalid('lava')
        if e.key == '32.9' and (not self.cleared(s, '26.10')):
            raise Invalid('need SW196')
        t = super().apply(s, i)
        if e.key == '55.33':
            t = replace(t, jade=False)
        if e.kind in ('net', 'permanent', 'recall'):
            t = replace(t, pos=(e.mid, e.x, e.y))
        return t

    def battle_cost(self, s, e):
        f = self.enemies[e.value]
        return damage(s, replace(f, traits=f.traits - {36, 37}))

    def fight(self, s, e):
        d = self.battle_cost(s, e)
        if d >= s.hp:
            raise Invalid(f'lethal {d} vs {s.hp}')
        f = self.enemies[e.value]
        return dict(hp=s.hp - d, gold=s.gold + f.gold, kills=s.kills + 1, hate=s.hate + 2)

    def extra_event(self, s, e):
        if e.kind == 'recall':
            return {}
        if e.kind == 'feather':
            return dict(attack=s.attack + e.value, defence=s.defence + e.value, shield=s.shield + e.value, cap=s.cap + 100 * e.value)
        if e.kind == 'box':
            return dict(yellow=s.yellow + 2, blue=s.blue + 1)
        if e.kind == 'permanent' or (e.kind == 'net' and e.value == 40):
            loss = 120 if s.jade else 56
            if s.hp <= loss:
                raise Invalid('lethal enhanced net')
            return dict(hp=s.hp - loss, net_loss=s.net_loss + loss)
        return super().extra_event(s, e)

def transfer(w, old, op, hero):
    assert op.jade and op.blessing and (hero.highest == 20)
    done = sum((1 << i for i, e in enumerate(w.events) if e.mid in LAVA and e.key in old.idx and old.cleared(op, e.key)))
    front = w.start | 1 << w.idx['32.53']
    for i in bits(done):
        front |= w.edges[i]
    return Explorer(**{k: getattr(hero, k) for k in hero.__dataclass_fields__ if k not in ('pos', 'front', 'done')}, done=done, front=front & ~done, pos=w.origin)

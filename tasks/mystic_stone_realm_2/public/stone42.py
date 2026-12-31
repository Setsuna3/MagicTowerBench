"""Second Stone Realm v2 event simulator. No search or reference solutions."""

from pathlib import Path
import json
from typing import NamedTuple
from heapq import heappop, heappush
from functools import lru_cache

_raw = [
    tuple(map(int, x.split()))
    for x in Path(__file__).with_name("stone42.in").read_text().splitlines()
]
N, START, HP = _raw[0]
MOB = dict(enumerate(_raw[1:32], 690))
T = _raw[32:]
kind = [x[0] for x in T]
area = [x[3] for x in T]
adj = [x[5:] for x in T]
FEE = (0, 5, 7, 8, 9, 10)
XY = {
    int(i): tuple(xy)
    for i, xy in json.loads(
        Path(__file__).with_name("stone42_rooms.json").read_text()
    ).items()
}
ENTRY = (1004, 1080)
SNIPERS = tuple(i for i in XY if kind[i] in (716, 717))
BACK = {}
NEAR = {}
for u, (x, y) in XY.items():
    lookup = {p: v for v, p in XY.items() if area[u] == area[v] and v not in ENTRY}
    for v in adj[u]:
        if v in XY:
            dx, dy = XY[v]
            BACK[u, v] = lookup.get((2 * dx - x, 2 * dy - y))
    NEAR[u] = {
        i
        for i, (a, b) in XY.items()
        if area[i] == area[u] and max(abs(a - x), abs(b - y)) <= 2
    }
REQUIRED = sum(1 << i for i, k in enumerate(kind) if k not in (0, 6, 7))
GATE = kind.index(6)
ARCHERS = [
    sum(1 << i for i in adj[u] if kind[i] == 693 and area[u] == area[i])
    for u in range(N)
]
BOSS = sum(1 << i for i, k in enumerate(kind) if k >= 690 and not T[i][2])


# M345 automatic movement. Each sniper is initially approached from
# one side of a corridor. The first push lands against a wall, so two bits
# suffice for its two persistent positions. Node IDs are stable event IDs.
RETREATS = {208: 199, 214: 222}
POSITIONS = tuple(
    {u: (dst if bits & (1 << i) else u) for i, (u, dst) in enumerate(RETREATS.items())}
    for bits in range(4)
)
BLOCKS = tuple({v: u for u, v in row.items()} for row in POSITIONS)
TRIGGERS = tuple(
    {v: (u, 1 << i) for i, (u, k) in enumerate(row.items()) for v in adj[k]}
    for row in POSITIONS
)


def corridor(done, v, bits):
    # Shot and knockback are triggered on arrival, including on a mirror step.
    if v in TRIGGERS[bits]:
        u, mask = TRIGGERS[bits][v]
        if not (done >> u & 1):
            return 1, bits | mask
    return 0, bits


class State(NamedTuple):
    hp: int = HP
    qi: int = 50
    f: int = 0
    atk: int = 510800
    df: int = 488500
    shield: int = 468200
    magic: int = 30000
    xp: int = 61335656
    rank: int = 40
    limit: int = 80990000
    weak: int = 0
    weapon: bool = False
    armour: bool = False
    done: int = 0
    pos: int = START
    snipers: tuple = SNIPERS
    pushed: int = 0


initial = State()


def won(s):
    return s.done & REQUIRED == REQUIRED and s.hp > 0


def encode(u, mode=0, spell=0):
    return u if u < 0 else u * 100 + 10 * spell + mode


def decode(action):
    if action < 0:
        return action, 0, 0
    u, r = divmod(action, 100)
    return u, r % 10, r // 10


@lru_cache(maxsize=2048)
def _reach(done, pos, pushed):
    # Optimize damage first and step count second. Reaching a cell with
    # different sniper positions can change the rest of the path.
    dist = {(pos, pushed): 0}
    q = [(0, pos, pushed)]
    found = {}
    while q:
        d, u, bits = heappop(q)
        if d != dist[u, bits]:
            continue
        for v in adj[u]:
            if v in XY:
                if v in ENTRY and -1 - v not in found:
                    found[-1 - v] = (d // 10000 * 1000000, v, bits)
                continue
            if kind[v] == 7:
                continue
            event = BLOCKS[bits].get(v) if area[v] == 345 else None
            if event is None and kind[v] and v not in RETREATS:
                event = v
            if event is not None and not done >> event & 1:
                if event not in found and kind[event] != 6:
                    found[event] = (d // 10000 * 1000000, u, bits)
                continue
            hit, b = corridor(done, v, bits)
            nd = d + 1 + 10000 * (hit + 2 * (ARCHERS[v] & ~done).bit_count())
            if nd < dist.get((v, b), 10**15):
                dist[v, b] = nd
                heappush(q, (nd, v, b))
    return found


def occupied(done, snipers, m):
    cells = {
        u: u
        for u in XY
        if area[u] == m and kind[u] not in (0, 716, 717) and not done >> u & 1
    }
    for u, v in zip(SNIPERS, snipers):
        if area[u] == m and not done >> u & 1:
            cells[v] = u
    return cells


@lru_cache(maxsize=8192)
def room_edges(done, pos, snipers):
    # Negative targets are actual steps, including exit. Positive targets are
    # interactions with an event at its current cell. Its ID never changes.
    cells = occupied(done, snipers, area[pos])
    out = {}
    for v in adj[pos]:
        if v in cells:
            out[cells[v]] = (0, pos, snipers)
            continue
        if v not in XY:
            out[-1 - v] = (0, v, snipers)
            continue
        out[-1 - v] = landing(done, v, snipers, cells)
    return out


def landing(done, v, snipers, cells):
    """Apply the same step effects on an empty cell and on a mirror crossing."""
    hit = (ARCHERS[v] & ~done).bit_count() * 2
    updated = list(snipers)
    for index, (u, k) in enumerate(zip(SNIPERS, snipers)):
        if done >> u & 1 or area[u] != area[v]:
            continue
        if kind[u] == 717 and k in NEAR[v]:
            hit += 1
        if k not in adj[v]:
            continue
        hit += 2 if kind[u] == 717 else 1
        dest = BACK[v, k]
        if dest is not None and dest not in cells:
            updated[index] = dest
    return hit * 1000000, v, tuple(updated)


def targets(s):
    """Keys are event IDs or -1-destination for explicit steps. Values are walking HP."""
    if s.pos in XY:
        return {u: t[0] for u, t in room_edges(s.done, s.pos, s.snipers).items()}
    return {u: t[0] for u, t in _reach(s.done, s.pos, s.pushed).items()}


def damage(s, j, md=0, sec=0, off=False, old=0, guard=0):
    """One loadout. old and guard are 0=equipped, 1=original, 2=empty."""
    hp, ea, ed, _ = MOB[j]
    a, d, m, g, w = s.atk, s.df, s.shield, s.magic, s.weak
    # Magnetic enemies cancel both slots regardless of the loadout.
    if j == 700:
        old = guard = 2
    if old:
        a -= 120000 * s.weapon + 710 * (old == 2)
        d -= 60000 * s.weapon + 480 * (old == 2)
        m -= 70000 * s.weapon + 387 * (old == 2)
    if guard:
        a -= 51000 * s.armour + 270 * (guard == 2)
        d -= 120000 * s.armour + 611 * (guard == 2)
        m -= 100000 * s.armour + 705 * (guard == 2)
    if j == 713:
        ed = max(ed, a - 1)
    dry = j in (699, 718, 719)
    fire = sec == 1 and j != 692
    heal = md == 2 and j != 692
    first = md == 1 and not dry
    third = md == 3 and not dry
    if fire:
        a, d, m = a * 11 // 10, d * 10 // 11, m * 10 // 11
    if md == 4:
        a = a * 9 // 10 + min(a // 10, ea * 8 // 100)
        d = d * 9 // 10 + min(d // 10, ed * 8 // 100)
        g += max(0, (ea - ed) // 10)
    hits = 0.5 if md == 5 else 1.0
    if md == 5:
        a, d = a * 3 // 2, d * 7 // 10
    init = 0
    drain = hp // 10 if heal else 0
    if first:
        init, a = a // 10 + hp // 25, a * 21 // 20
    if heal:
        m = m * 23 // 20
    if w:
        mult = 0.8 if w > 10 else 0.9 if w > 5 else 0.95
        a, d, m = int(a * mult), int(d * mult), int(m * mult)
    if third:
        a += ea // 20
        init = int(ed * 0.7)
    power = ea - ea // 20
    armor = ed - (0 if off else ed // 20)
    if j == 720 and md:
        power += ea // 5
        armor += ed // 5
    high, low = max(a, d, m), min(a, d, m)
    if j == 696:
        hp += (high - low) * 10
    a = max(a, armor)
    mul = 1.1 if first else 1.0
    per = int(g * hits + (a - armor) * hits * mul)
    surge = 1 if j in (694, 707) else 8 if j in (698, 703, 706, 708) else 0
    flame = 711 <= j <= 714
    pre = 5 if j in (691, 701) else 3 if j == 705 else 1 if j == 715 else 0
    nr = max(0, int((hp - init - drain - 1) / per) + pre + surge - flame - 2 * third)
    multi = 2 if j in (690, 710) else 4 if j == 709 else 3 if j == 715 else 1
    raw = max(0, power - d) * nr * multi
    if j in (707, 712, 714):
        raw = int((power - d + d * 0.7) * nr)
    if j == 701:
        raw = (
            max(0, power - d)
            + max(0, power * 11 // 10 - d)
            + max(0, power * 9 // 10 - d)
            + max(0, power * 4 // 5 - d)
        ) * nr
    if j == 706:
        raw = (max(0, power - d) + max(0, power - a) + max(0, power - m)) * nr + nr * (
            nr + 1
        ) * ea // 200 // (2 if first else 1)
    if flame:
        raw += max(0, ea * 3 - d) // (2 if heal else 1)
    v = max(0, int(raw - m + surge * (g + (a - armor) * hits * mul)))
    if third:
        v -= v // 10
    if j in (693, 705, 716, 717, 719):
        v = v * 8 // 5
    if j == 702:
        v = v * (ea + ed) // (a + d)
    if sec == 3:
        v = v * 4 // 5
    if j == 720 and sec:
        v *= 5
    if j in (695, 697, 704, 709):
        v = int(v * (high / low))
    if not off:
        v = v * 19 // 20
    v -= m * 3 * (nr + 1) // (200 if md == 5 else 100)
    if heal:
        v = int((v * 19 - (19 if v < 0 else 0)) / 20) - drain
    if fire:
        v -= a
    if sec == 2:
        v = max(0, int(v / 5))
    return max(v, -(hp - drain)) if dry else v


class Loadout(NamedTuple):
    loss: int
    sword: int
    guard: int
    off: bool


@lru_cache(maxsize=131072)
def _best(a, d, m, magic, weak, weapon, armour, j, mode, sec):
    # The map, current HP and qi have no effect on this one fight.
    s = State(
        atk=a, df=d, shield=m, magic=magic, weak=weak, weapon=weapon, armour=armour
    )
    swords = (0,) if j == 700 else ((0, 1, 2) if weapon else (0, 2))
    shields = (0,) if j == 700 else ((0, 1, 2) if armour else (0, 2))
    return min(
        Loadout(damage(s, j, mode, sec, off, x, y), x, y, off)
        for x in swords
        for y in shields
        for off in (False, True)
    )


def best_gear(s, j, mode, sec):
    """Best temporary gear. Slots use 0=current, 1=original, 2=empty."""
    return _best(
        s.atk, s.df, s.shield, s.magic, s.weak, s.weapon, s.armour, j, mode, sec
    )


def loss(s, j, mode, sec):
    return best_gear(s, j, mode, sec).loss


def skills(s, u):
    """Yield (spell, combat effect, qi before paying domain fee, weakness)."""
    f, q = s.f, s.qi
    yield 0, min(f, 3) if f != 2 else 0, q, s.weak
    if f != 1 and q >= 24:
        yield 1, 1, 50, s.weak
    if T[u][2] and (f == 2 or q >= 4) and s.pos != where(s, u):
        yield 2, 2, (q if f == 2 else 0 if f == 1 else q - 4), s.weak
    if f == 1 and q >= 8:
        yield 3, 0, 0, max(0, s.weak - 5)
    if f == 0 and q >= 15:
        yield 4, 3, q - 15, s.weak
    if f == 0 and q >= 8:
        yield 5, 0, q - 8, max(0, s.weak - 5)


def where(s, u):
    if u in RETREATS:
        return POSITIONS[s.pushed][u]
    return s.snipers[SNIPERS.index(u)] if u in SNIPERS else u


def _approach(s, u):
    if s.pos in XY:
        return room_edges(s.done, s.pos, s.snipers).get(u)
    return _reach(s.done, s.pos, s.pushed).get(u)


def _movement(s, u, mirror):
    entry = _approach(s, u)
    if entry is None:
        raise ValueError(f"unreachable {u}")
    walk, pos, changed = entry
    in_room = s.pos in XY
    snipers = changed if in_room else s.snipers
    pushed = s.pushed if in_room else changed
    if mirror:
        if in_room:
            extra, pos, snipers = landing(
                s.done, where(s, u), snipers, occupied(s.done, snipers, area[s.pos])
            )
        else:
            pos = POSITIONS[pushed].get(u, u)
            hit, pushed = corridor(s.done, pos, pushed)
            extra = (hit + 2 * (ARCHERS[pos] & ~s.done).bit_count()) * 1000000
        walk += extra
    return walk, pos, snipers, pushed


def walk_cost(s, x):
    """Walking damage for a reachable action including mirror landing, before combat."""
    u, _, sp = decode(x)
    return _movement(s, u, sp == 2)[0]


def step(s, x):
    if type(x) != int or not -N <= x < N * 100 or won(s):
        raise ValueError("invalid action")
    u, md, sp = decode(x)
    walk, pos, snipers, pushed = _movement(s, u, sp == 2)
    hp = s.hp - walk
    if hp <= 0:
        raise ValueError("lethal walk")
    if u < 0:
        return s._replace(pos=pos, hp=hp, snipers=snipers, pushed=pushed)
    j, b, r, _, _ = T[u][:5]
    after = s.done | 1 << u
    common = dict(pos=pos, done=after, snipers=snipers, pushed=pushed)
    if j < 690:
        if md or sp:
            raise ValueError("no combat")
        common.update(hp=hp, f=0 if s.f == 2 else s.f)
        if j == 1:
            common["atk"] = s.atk + b
        elif j == 2:
            common["df"] = s.df + b
        elif j == 3:
            common["shield"] = s.shield + b
        elif j == 4:
            common["magic"] = s.magic + b // 10000
        elif j == 5:
            common["hp"] += b
            common["qi"] = min(50, s.qi + (0 if s.f == 1 and r == 1 else r))
        elif j == 8:
            common.update(
                atk=s.atk + 120000,
                df=s.df + 60000,
                shield=s.shield + 70000,
                weapon=True,
            )
        elif j == 9:
            common.update(
                atk=s.atk + 51000,
                df=s.df + 120000,
                shield=s.shield + 100000,
                armour=True,
            )
        else:
            raise ValueError("not an event")
        return s._replace(**common)
    for skill, sec, q, w in skills(s, u):
        if skill == sp:
            break
    else:
        raise ValueError("unavailable spell")
    if md >= 6 or FEE[md] > q:
        raise ValueError("domain unavailable")
    hp -= loss(s if w == s.weak else s._replace(weak=w), j, md, sec)
    if hp <= 0:
        raise ValueError("lethal fight")
    q -= FEE[md]
    if sec == 3:
        q = min(50, q + 1)
        f = 5 if sp == 4 else (0 if s.f == 3 else s.f - 1)
    elif sec:
        f = sec if q > sec else 0
        q = max(0, q - sec)
    else:
        q = min(50, q + 1)
        f = 0
    if sec == 2:
        common.update(done=s.done)
    else:
        if (after & BOSS).bit_count() >= 6:
            common["done"] |= 1 << GATE
        xp = s.xp + MOB[j][3]
        if xp >= s.limit:
            xp -= s.limit
            add = 80000 if s.rank == 40 else 100000
            common.update(
                rank=s.rank + 1,
                limit=s.limit
                + (
                    -20000000
                    if s.rank == 40
                    else 10000000 if s.rank == 41 else 25000000
                ),
                atk=s.atk + add,
                df=s.df + add,
                shield=s.shield + add,
                magic=s.magic + 20000,
            )
        common["xp"] = xp
    return s._replace(**common, hp=hp, qi=q, f=f, weak=8 if j == 692 else max(0, w - 2))


def options(s):
    for u in targets(s):
        if u < 0 or kind[u] < 690:
            try:
                yield encode(u), step(s, encode(u))
            except ValueError:
                pass
        else:
            for sp, sec, q, w in skills(s, u):
                for md, cost in enumerate(FEE):
                    if cost > q:
                        break
                    x = encode(u, md, sp)
                    try:
                        yield x, step(s, x)
                    except ValueError:
                        pass


def replay(actions):
    if not isinstance(actions, list) or len(actions) > 6000:
        raise ValueError("invalid list")
    s = initial
    for i, x in enumerate(actions, 1):
        try:
            s = step(s, x)
        except ValueError as exc:
            raise ValueError(f"step {i} action {x}: {exc}") from exc
    return s

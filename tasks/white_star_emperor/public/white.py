"""M335 single battle. HP and damage use the engine's compressed units."""

from typing import NamedTuple


class State(NamedTuple):
    hp: int
    q: int
    p: int
    w: int
    foe: int
    res: int
    fire: bool
    turn: int


MODES = (0, 1, 2, 3, 6, 8, 9)
FEES = (0, 5, 7, 8)


def charge(s, spell, mode):
    if spell == 1 and s.fire:
        return None
    if spell == 2 and (s.fire or s.p != 0 or s.w < 0):
        return None
    if spell == 3 and (s.fire or s.w != 0 or s.p < 0):
        return None
    if spell == 4 and s.w <= 0 and s.p <= 0 and not s.fire:
        return None
    fee = FEES[mode % 6]
    if spell == 4 and s.fire and fee:
        return None
    need = (0, 24, 15, 17, 8)[spell] + (0 if spell == 1 else fee)
    k = max(0, (need - s.q + 9) // 10)
    return k if k <= s.res else None


def hit(hp, foe, w, fire, n, md):
    a = 510800
    first = 0
    if fire:
        a = a * 11 // 10
    if md == 1:
        first = a // 10 + foe // 25
        a = a * 21 // 20
    if w:
        a = int(a * (0.95 if w > 0 else 1.05))
    if md == 3:
        a += 30000
        first = 140000
    other = (
        (first + 5 * a - 800000) // 10 + 5 * (a + 30000) - 800000
        if n <= 36
        else first // 10
    )
    drain = min(hp // 4, foe // 10) // 10 if md == 2 else 0
    return (
        other
        + drain
        + (7 if md == 3 else 5)
        * int((a + 30000 - 190000) * (2 if n <= 54 else 1) * (1.1 if md == 1 else 1.0))
    )


def cost(stage, p, w, fire, md, defend):
    d, m = 488500, 468200
    factor = 1.0
    if w:
        d = d * (19 if w > 0 else 21) // 20
    if fire:
        d, m = d * 10 // 11, m * 10 // 11
    if md == 2:
        m = m * 23 // 20
        factor *= 0.95
    if md == 3:
        factor *= 0.9
    factor *= 0.95
    if defend:
        factor *= 0.7
        d, m = d * 11 // 10, m * 11 // 10
    if stage == 0:
        raw = ((3600000 - d) * 6 - m) * 6
    elif stage == 1:
        raw = ((1200000 - d) * 3 - m) * 2
    elif stage == 2:
        raw = (1500000 - d - m) * 5
    elif stage == 3:
        raw = 8 * (900000 - d) - m
    elif stage == 4:
        raw = (1200000 - d) * 2
    elif stage == 5:
        v = (600000 - (1.0 - 0.7) * d) * 3 - m
        if p > 0:
            v = v * 3 / 2
        if p < 0:
            v = v * 4 / 5
        return max(0, int(v * factor))
    elif stage == 6:
        raw = 3600000 - d - m
    elif stage == 7:
        raw = ((1200000 - d) * 2 - m) * 2
    elif stage == 8:
        raw = (960000 - d) * 5 - m
    else:
        return 0
    if p > 0:
        raw = raw * 3 // 2
    if p < 0:
        raw = raw * 4 // 5
    return max(0, int(raw * factor))


def tick(v, decay):
    return v + 1 if v < 0 else max(0, v - decay)


def advance(s, k, spell, mode):
    hp, q, p, w, foe, res, fire, n = s
    stage = 0 if not n else 1 + (n - 1) % 9
    md = mode % 6
    defend = mode >= 6
    q += 10 * k
    if spell == 1:
        q, fire, w, p = 50, True, max(0, w), max(0, p)
    elif spell == 2:
        p, q = p - 4, q - 15
    elif spell == 3:
        w, q = w - 4, q - 17
    elif spell == 4:
        w = p = 0
        q = 0 if fire else q - 8
        fire = False
    if not defend:
        foe -= hit(hp, foe, w, fire, n, md)
    q = min(50, q + 2 * (n <= 45) + 5 * defend)
    decay = 5 if n <= 27 else 2
    if not defend:
        if fire:
            q = max(0, q - 1)
            if not q:
                fire = False
        else:
            q = min(50, q + 1)
        p, w = tick(p, decay), tick(w, decay)
    if foe > 0:
        hp -= cost(stage, p, w, fire, md, defend)
        if stage == 3:
            p += 5
        if stage == 6:
            w += 5
        if defend:
            p, w = tick(p, decay), tick(w, decay)
    q = max(0, q - FEES[md])
    if stage in (3, 6) and n <= 27 and foe > 0:
        q = min(50, q + 20)
    if not q or foe <= 0:
        fire = False
    return State(hp, q, p, w, foe, res - k, fire, n + 1)


class White:
    initial = State(334131863, 3, 0, 0, 384000000, 6, False, 0)

    def won(self, s):
        return s.foe <= 0 and s.hp > 0

    def options(self, s):
        if s.foe <= 0 or s.hp <= 0:
            return
        for spell in range(5):
            for mode in MODES:
                k = charge(s, spell, mode)
                if k is not None:
                    t = advance(s, k, spell, mode)
                    if t.hp > 0:
                        yield spell * 10 + mode, t

    def step(self, s, i):
        if (
            type(i) is not int
            or i < 0
            or i >= 50
            or i % 10 not in MODES
            or s.foe <= 0
            or s.hp <= 0
        ):
            raise ValueError("invalid action")
        spell, mode = divmod(i, 10)
        k = charge(s, spell, mode)
        if k is None:
            raise ValueError("skill unavailable")
        t = advance(s, k, spell, mode)
        if t.hp <= 0:
            raise ValueError("dead")
        return t

    def replay(self, actions):
        if type(actions) is not list:
            raise ValueError("expected array")
        s = self.initial
        for i in actions:
            s = self.step(s, i)
        return s

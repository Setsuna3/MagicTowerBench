from typing import NamedTuple

FEE = (0, 5, 7, 8)
FLAMES = (4, 0, 3, 0, 2, 0, 1, 4)


class State(NamedTuple):
    hp: int
    enemy: int
    qi: int
    stores: int
    turn: int


def strike(s, action, A, D, M, MAGIC):
    """Resolve one round with the actual entrance stats."""
    hp, enemy, q, stores, turn = s
    if action & 8:
        if not stores:
            raise ValueError("no more refills")
        q = min(50, q + 10)
        stores -= 1
    mode = action % 4
    defend = bool(action & 4)
    if q < FEE[mode]:
        raise ValueError("insufficient qi")
    q = min(50, q + (5 if defend else 1)) - FEE[mode]
    x = A - 57000 + MAGIC
    if not defend:
        dealt = [
            x * 5,
            (A // 10 + enemy // 25) // 10
            + 5 * int((A * 21 // 20 - 57000 + MAGIC) * 1.1),
            x * 5 + enemy // 100,
            4200 + (x + 11250) * 7,
        ][mode]
        enemy -= dealt
    if enemy > 0:
        k = turn % 8
        defense = D
        res = M * 23 // 20 if mode == 2 else M
        mul = (1.0, 1.0, 0.95, 0.9)[mode] * 0.95
        if defend:
            defense = defense * 11 // 10
            res = res * 11 // 10
            mul *= 0.7
        magicdef = (1 - 0.7) * defense
        hit = [
            225000 - magicdef - res,
            (495000 - defense - res) * 2,
            337500 - magicdef - res,
            ((225000 - defense) * 3 - res) * (1 if mode else 2),
            450000 - magicdef - res,
            (292500 - defense) * 2 - res,
            675000 - magicdef - res,
            300000 if mode else 100000,
        ][k]
        rounds = (200000 - 1) // (A - 38000 + MAGIC)
        flame = (152000 - D) * rounds * 19 // 20 - M * 3 * (rounds + 1) // 100
        hp -= max(0, int(hit * mul)) + flame * FLAMES[k]
        q = min(50, q + FLAMES[k])
        if hp <= 0:
            raise ValueError("dead")
    return State(hp, enemy, q, stores, turn + 1)

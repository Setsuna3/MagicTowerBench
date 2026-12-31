"""Public first-chapter event API. All state transitions return new objects."""
from dataclasses import dataclass
from pathlib import Path
import json
from chapter import Summit, Arena, Depths, Event, Enemy, bits, damage, Invalid, enter, transfer
from collections import defaultdict


def load_world(cls, data):
    obj = cls.__new__(cls)
    obj.__dict__.update(data)
    obj.events = [Event(*args) for args in obj.events]
    obj.enemies = {int(i): Enemy(*a[:5], frozenset(a[5]), a[6]) for i,a in obj.enemies.items()}
    obj.tiles = set(map(tuple, obj.tiles))
    obj.locations = frozenset(obj.locations)
    obj.portals = {tuple(k):tuple(v) for k,v in obj.portals}
    obj.by_pos = {tuple(k):v for k,v in obj.by_pos}
    if hasattr(obj, 'hazards'):
        obj.hazards = {tuple(k):v for k,v in obj.hazards}
    obj.tree = defaultdict(dict)
    for (a,b),p in obj.portals.items():
        obj.tree[a][b] = p
    for name, factory in [('map_bits', int), ('charges', int), ('sources', list)]:
        setattr(obj, name, defaultdict(factory, {int(k):v for k,v in getattr(obj,name).items()}))
    return obj


def load():
    data = json.loads(Path(__file__).with_name('maps.json').read_text())
    return tuple(load_world(cls, x) for cls,x in zip((Summit,Arena,Depths),data))


SPECIAL = { -1:'buy.attack', -2:'buy.defence', -3:'buy.heal', -4:'portable',
            -5:'treat', -6:'drink_green', -7:'revisit', -8:'freeze',
            -9:'enter_arena', -10:'enter_depths' }
CODES = {v:k for k,v in SPECIAL.items()}


def code(key):
    if key in CODES:
        return CODES[key]
    m, i = map(int,key.split('.'))
    return m*1000+i


def decode(x):
    if type(x) is not int or not -10 <= x <= 101999:
        raise Invalid('invalid action')
    return SPECIAL[x] if x < 0 else f'{x//1000}.{x%1000}'


@dataclass(frozen=True, slots=True)
class Game:
    stage: int
    s: object
    top: object = None

    @property
    def w(self):
        return worlds[self.stage]

    @property
    def won(self):
        return self.stage == 2 and self.w.cleared(self.s,'56.36')

    @property
    def inventory(self):
        h = self.s
        return (25*h.yellow + 50*h.blue + 250*(h.red+h.iron) + 50*h.portable + h.gold)/50

    @property
    def shortfall(self):
        h = self.s
        return max(0,193-h.atk) + max(0,173-h.df) + max(0,199-h.shield)/2

    @property
    def value(self):
        if not self.won:
            return self.inventory
        return max(0, round(self.inventory - 1.5*self.shortfall, 2))

    def step(self, x):
        key = decode(x)
        w,h = self.w,self.s
        if self.won:
            raise Invalid('chapter ended')
        if x == -9:
            if self.stage or not (h.highest==20 and h.treated and h.jade and h.blessing
                                  and w.cleared(h,'37.2')):
                raise Invalid('tower incomplete')
            return Game(1,enter(h,worlds[1]),h)
        if x == -10:
            if self.stage != 1 or not w.cleared(h,'47.10'):
                raise Invalid('arena incomplete')
            return Game(2,transfer(worlds[2],worlds[0],self.top,h))
        if x<0 and x not in EXTRAS[self.stage]:
            raise Invalid('unavailable here')
        return Game(self.stage,w.step(h,key),self.top)

    def candidates(self):
        for i in bits(self.s.front):
            yield code(self.w.events[i].key)
        yield from EXTRAS[self.stage]

    def legal(self):
        for x in self.candidates():
            try:
                nxt = self.step(x)
            except Invalid:
                continue
            yield x,nxt


EXTRAS = ((-1,-2,-3,-4,-5,-6,-7,-9),(-1,-2,-3,-4,-10),(-4,-8))


def initial():
    return Game(0,worlds[0].initial())


def replay(actions):
    g = initial()
    for n,x in enumerate(actions,1):
        try:
            g = g.step(x)
        except Invalid as exc:
            raise Invalid(f'step {n}, action {x}: {exc}') from exc
    return g


if __name__ != 'zhd_rules':
    worlds = load()

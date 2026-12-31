"""Wilds v2. Import Field from this module to enable repeated mirror crossings."""

from field import Field as BaseField, bits, encode


class Field(BaseField):
    def step(self, s, action):
        # Keep the existing front. A new mirror replaces the previous landing
        # and can only target an enemy still reachable from the current side.
        if type(action) is int and action // (128 * 6) == 4:
            s = s._replace(crossed=-1)
        return super().step(s, action)

    def options(self, s, i):
        yield from super().options(s, i)
        if (
            s.crossed < 0
            or not 0 <= i < len(self.events)
            or self.events[i][3] != "fight"
        ):
            return
        for mode in range(6):
            a = encode(i, mode, 4)
            try:
                yield a, self.step(s, a)
            except ValueError:
                continue

    def replay(self, moves):
        # Every successful mirror costs >=4. The complete route earns at most
        # 28 qi from bottles and 29 from fights on top of the initial 50.
        if type(moves) is not list or len(moves) > 103 + (50 + 28 + 29) // 4:
            raise ValueError("invalid action list")
        s = self.initial
        for a in moves:
            s = self.step(s, a)
        return s

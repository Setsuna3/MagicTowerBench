"""Three-floor first region. The gate opens when all its guards are dead."""
from pathlib import Path
from siling import Siling, mask, bits


class Jianjiao(Siling):
    def __init__(self, path=None):
        path=Path(path or Path(__file__).with_name("stage1.in"))
        self.gate=int(path.read_text().splitlines()[0].split()[3])
        super().__init__(path)

    def cost(self, s, i):
        if i == self.gate:
            return None  # automatic only
        return super().cost(s,i)

    def ready(self, s):
        return bool(s.done >> self.gate & 1) and super().ready(s)

    def legal(self, s):
        return {} if self.won(s) else super().legal(s)

    def step(self, s, i):
        if self.won(s):
            raise ValueError("tower complete")
        return super().step(s, i)

    def free(self, s):
        if not hasattr(self,'guards'):
            self.guards=mask(i for i,b in enumerate(self.blocks) if b[10])
        while True:
            old=s.done
            if s.front>>self.gate & 1 and self.guards&s.done==self.guards:
                s=self._apply(s,self.gate,0)
            for i in bits(s.front & self.monsters):
                if self.cost(s,i)==0:
                    s=self._apply(s,i,0)
            if old==s.done:
                return s

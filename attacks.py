"""ビームの発射と当たり判定。回避枠の左上を原点とする。"""

from dataclasses import dataclass
from math import cos, hypot, pi, sin

WIDTH = HEIGHT = 144
CENTER = WIDTH / 2
DURATION = 5.6
STEP = 1 / 120
PATTERNS = ("先制", "交差", "巻き戻し", "糸車", "青い糸", "大口径")


@dataclass
class Beam:
    sx: float
    sy: float
    x: float
    y: float
    width: float
    warning: float
    hold: float = 0.24
    age: float = 0
    spin: float = 0
    sweep: int = 0

    def __post_init__(self):
        length = hypot(self.x - self.sx, self.y - self.sy)
        self.dx = (self.x - self.sx) / length
        self.dy = (self.y - self.sy) / length

    @property
    def active(self):
        return self.warning <= self.age < self.warning + self.hold

    @property
    def finished(self):
        return self.age >= self.warning + self.hold + 0.12

    @property
    def radius(self):
        # 撃ち終わりに細くなる部分も、絵と当たり判定で同じ幅を使う。
        remaining = self.warning + self.hold - self.age
        return self.width / 2 * min(1, max(0, remaining / 0.075))

    def advance(self):
        self.age += STEP
        if not self.active:
            return
        progress = (self.age - self.warning) / self.hold
        if self.spin:
            # 後半ほど速く回す。砲口を正方形の外周に沿って動かす。
            angle = -self.spin * progress * (0.65 + 0.35 * progress)
            self.dx, self.dy = cos(angle), sin(angle)
            reach = (CENTER + 7) / max(abs(self.dx), abs(self.dy))
            self.sx = CENTER - reach * self.dx
            self.sy = CENTER - reach * self.dy
        elif self.sweep:
            self.sx = self.x = 5 + (WIDTH - 10) * (progress if self.sweep > 0 else 1 - progress)

    def hits(self, x, y, moving=True):
        if not self.active or (self.sweep and not moving):
            return False
        distance = abs((x - self.sx) * self.dy - (y - self.sy) * self.dx)
        return distance < self.radius + 2


class Wave:
    def __init__(self, turn, hard=False):
        self.pattern = turn % len(PATTERNS)
        self.hard = hard
        self.x = self.y = CENTER
        self.beams = []
        self.elapsed = 0
        self.contact = 0
        self.next_spawn = 0.35 if turn == 0 else 0.22
        self.index = 0
        self.trail = []
        self.path = []
        self.sounds = []

    def aim(self, sx, sy, x, y, width=13, delay=0.55, hold=0.24, *, spin=0, sweep=0):
        if self.hard:
            width += 2
            delay *= 0.80
        if self.elapsed + delay + 0.12 <= DURATION:
            self.beams.append(Beam(sx, sy, x, y, width, delay, hold, spin=spin, sweep=sweep))

    def axis(self, side, width, delay, hold=0.24):
        # 予告を出した瞬間の位置を狙う。発射後は追尾しない。
        if side % 2:
            source = (self.x, -7 if side == 1 else HEIGHT + 7)
        else:
            source = (-7 if side == 0 else WIDTH + 7, self.y)
        self.aim(*source, self.x, self.y, width, delay, hold)

    def opening(self, i):
        if i < 4:
            self.axis((0, 1, 3, 2)[i], 16, 0.82 if i == 0 else 0.50)
            return 1.05 if i == 0 else 0.63
        if i == 4:
            self.cross(0)
            return 1.18
        self.axis(2, 24, 0.60)
        self.axis(3, 24, 0.60)
        return DURATION

    def cross(self, i):
        # 十字は四隅、斜めは辺の中央が安全。四方の砲口が同時に開く。
        if i == 2:
            return self.thread(0)
        for side in (-7, WIDTH + 7):
            if i % 2:
                self.aim(side, -7, CENTER, CENTER, 30, 0.62, 0.28)
                self.aim(side, HEIGHT + 7, CENTER, CENTER, 30, 0.62, 0.28)
            else:
                self.aim(side, CENTER, CENTER, CENTER, 38, 0.62, 0.28)
                self.aim(CENTER, side, CENTER, CENTER, 38, 0.62, 0.28)
        return 0.96

    def rewind(self, i):
        # 赤い点を最後に通った位置から順に撃つ。
        if i < 5:
            self.path.append((self.x, self.y))
            if i % 2 == 0:
                self.axis((i // 2 + 1) % 4, 12, 0.50)
            return 0.52
        if self.path:
            x, y = self.path.pop()
            self.aim(-7 if i % 2 else WIDTH + 7, 10 if i % 3 else HEIGHT - 10, x, y, 13, 0.46)
        return 0.48

    def wheel(self, i):
        # 最初に横一線を予告し、時計と逆向きに回す。
        self.aim(-7, CENTER, CENTER, CENTER, 13, 0.92, 4.24, spin=pi * (3.7 if self.hard else 3))
        return DURATION

    def thread(self, i):
        if i % 2 == 0:
            sign = 1 if i % 4 == 0 else -1
            x = 5 if sign == 1 else WIDTH - 5
            self.aim(x, -7, x, CENTER, 11, 0.46, 0.95, sweep=sign)
            return 1.52
        self.axis(0 if i % 4 == 1 else 2, 19, 0.55)
        return 0.97

    def heavy(self, i):
        self.axis((1, 0, 2, 3)[i % 4], 38, 0.72, 0.39)
        if i % 2:
            self.axis((i + 2) % 4, 19, 0.72, 0.39)
        return 1.17

    def step(self, dx, dy, slow=False):
        self.elapsed += STEP
        speed = (54 if slow else 133) * STEP / max(1, hypot(dx, dy))
        old = self.x, self.y
        if round(self.elapsed / STEP) % 4 == 0:
            self.trail = [old] + self.trail[:4]
        self.x = min(WIDTH - 4, max(4, self.x + dx * speed))
        self.y = min(HEIGHT - 4, max(4, self.y + dy * speed))

        if self.elapsed >= self.next_spawn:
            count = len(self.beams)
            spawn = (self.opening, self.cross, self.rewind, self.wheel, self.thread, self.heavy)
            delay = spawn[self.pattern](self.index)
            if len(self.beams) > count:
                self.sounds.append("charge")
            faster = self.hard and (self.pattern == 5 or (self.pattern == 1 and self.index != 2))
            self.next_spawn += delay * (0.88 if faster else 1)
            self.index += 1

        fired = False
        for beam in self.beams:
            beam.advance()
            if beam.age - STEP < beam.warning <= beam.age:
                fired = True
        if fired:
            self.sounds.append("beam")
        self.beams = [beam for beam in self.beams if not beam.finished]

        # 接触中だけ連続で削る。交差点に重なっても一度に二重には引かない。
        moving = old != (self.x, self.y)
        if not any(b.hits(self.x, self.y, moving) for b in self.beams):
            self.contact = 0
            return False
        self.contact += 1
        return (self.contact - 1) % (10 if self.hard else 15) == 0

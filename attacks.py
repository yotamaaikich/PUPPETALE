"""ビームの発射と当たり判定。回避枠の左上を原点とする。"""

from dataclasses import dataclass
from math import hypot

WIDTH, HEIGHT = 202, 96
DURATION = 5.6
STEP = 1 / 120
PATTERNS = ("狙撃", "挟み撃ち", "巻き戻し", "十字砲火", "縦列", "交差")


@dataclass
class Beam:
    sx: float
    sy: float
    x: float
    y: float
    width: float
    warning: float
    hold: float = 0.26
    age: float = 0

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

    def hits(self, x, y):
        # ビームの向きに直交する単位ベクトルに射影して、中心線までの距離を求める
        distance = abs((x - self.sx) * self.dy - (y - self.sy) * self.dx)
        return self.active and distance < self.width / 2 + 2


class Wave:
    def __init__(self, turn, hard=False):
        self.pattern = (turn + (2 if hard else 0)) % len(PATTERNS)
        self.hard = hard
        self.x, self.y = WIDTH / 2, HEIGHT / 2
        self.beams = []
        self.elapsed = self.cooldown = 0
        self.next_spawn = 0.25
        self.index = 0
        self.trail = []
        self.path = []
        self.sounds = []

    def aim(self, sx, sy, x, y, width=13, delay=0.68):
        # 予告線を出した瞬間に狙いを固定する
        if self.hard:
            width += 2
            delay *= 0.78
        if self.elapsed + delay + 0.10 <= DURATION:
            self.beams.append(Beam(sx, sy, x, y, width, delay))

    def snipe(self, i):
        side = -10 if i % 2 == 0 else WIDTH + 10
        self.aim(side, (13, 79, 77, 18)[i % 4], self.x, self.y, 15)
        if i in (2, 4, 6):
            self.aim(WIDTH - side, HEIGHT / 2, self.x, self.y, 12)
        return 0.93

    def rows(self, i):
        gap = (1, 2, 1, 0, 1, 2)[i % 6]
        for row in range(3):
            if row != gap:
                y = row * 32 + 16
                self.aim(-10 if (row + i) % 2 else WIDTH + 10, y, 101, y, 22)
        if i % 2:
            self.aim(self.x, -9, self.x, 48, 12)
        return 0.94

    def rewind(self, i):
        # 先に通った位置を順に保存し、後半に逆順で狙う
        if i < 5:
            self.path.append((self.x, self.y))
            if i % 2 == 0:
                self.aim(-10 if i % 4 == 0 else WIDTH + 10, self.y, self.x, self.y, 10, 0.55)
        elif self.path:
            x, y = self.path.pop()
            self.aim(-10 if i % 2 else WIDTH + 10, 11 if i % 3 else 85, x, y, 12, 0.50)
        return 0.52 if i < 5 else 0.49

    def cross(self, i):
        self.aim(self.x, -10, self.x, self.y, 16)
        self.aim(-10 if i % 2 else WIDTH + 10, self.y, self.x, self.y, 14)
        return 0.9

    def columns(self, i):
        for j in range(3):
            x = 25 + (i % 2) * 26 + 55 * j
            self.aim(x, -10, x, 60, 18, 0.63)
        return 0.8

    def diagonal(self, i):
        cx = (101, 66, 138, 87)[i % 4]
        for side in (-10, WIDTH + 10):
            self.aim(side, 8, cx, 48, 13)
            self.aim(side, 88, cx, 48, 13)
        return 1.05

    def step(self, dx, dy, slow=False):
        self.elapsed += STEP
        self.cooldown = max(0, self.cooldown - STEP)
        speed = (55 if slow else 116) * STEP / max(1, hypot(dx, dy))
        if round(self.elapsed / STEP) % 4 == 0:
            self.trail = [(self.x, self.y)] + self.trail[:4]
        self.x = min(WIDTH - 4, max(4, self.x + dx * speed))
        self.y = min(HEIGHT - 4, max(4, self.y + dy * speed))

        if self.elapsed >= self.next_spawn:
            count = len(self.beams)
            spawn = (self.snipe, self.rows, self.rewind, self.cross, self.columns, self.diagonal)
            delay = spawn[self.pattern](self.index)
            if len(self.beams) > count:
                self.sounds.append("charge")
            self.next_spawn += delay * (0.86 if self.hard and self.pattern != 2 else 1)
            self.index += 1

        fired = False
        for beam in self.beams:
            beam.age += STEP
            if beam.age - STEP < beam.warning <= beam.age:
                fired = True
        if fired:
            self.sounds.append("beam")
        self.beams = [beam for beam in self.beams if not beam.finished]
        if not self.cooldown and any(b.hits(self.x, self.y) for b in self.beams):
            self.cooldown = 0.82
            return True
        return False

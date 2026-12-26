"""弾幕のパターン。座標はすべて回避枠の左上が原点。"""

from dataclasses import dataclass
from math import cos, hypot, pi, sin

WIDTH, HEIGHT = 202, 96
DURATION = 5.6
STEP = 1 / 120
PATTERNS = ("雨", "刃の波", "巻き戻し", "残像", "反射", "放射")


@dataclass
class Bullet:
    kind: str
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    age: float = 0

    def move(self):
        self.age += STEP
        self.x += self.vx * STEP
        self.y += self.vy * STEP
        if self.kind == "blade":
            self.y += 32 * cos(self.age * 7) * STEP
        if self.kind == "ball" and (
            (self.y < 6 and self.vy < 0) or (self.y > HEIGHT - 6 and self.vy > 0)
        ):
            self.vy *= -1


@dataclass
class Beam:
    x: float
    width: float
    age: float = 0

    @property
    def active(self):
        return self.age >= 0.85


class Wave:
    def __init__(self, turn, hard=False):
        self.pattern = (turn + (2 if hard else 0)) % len(PATTERNS)
        self.hard = hard
        self.x, self.y = WIDTH / 2, HEIGHT / 2
        self.bullets = []
        self.beams = []
        self.elapsed = self.cooldown = 0
        self.next_spawn = 0.32
        self.index = 0
        self.trail = []
        self.path = []

    def rewind(self, i):
        # 最初の半分で座標を記録し、後半は逆順にたどって弾を撃つ
        if self.elapsed < DURATION / 2:
            self.path.append((self.x, self.y))
            if i % 3 == 0:
                self.bullets.append(Bullet("drop", self.x, -6, 0, 58, 3))
        elif self.path:
            x, y = self.path.pop()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                self.bullets.append(Bullet("spark", x, y, dx * 45, dy * 45, 3))
        return 0.26

    def rain(self, i):
        # 一列ごとに必ず広い通り道を一つ残す
        gap = (2, 4, 6, 3, 1, 4, 5, 2, 3)[i % 9]
        for lane in range(9):
            if lane == gap or (not self.hard and lane == gap + 1):
                continue
            self.bullets.append(Bullet("drop", 10 + lane * 22 + 8 * (i % 2), -6, 0, 62, 3))
        return 0.58

    def blades(self, i):
        right = (i // 2) % 2 == 0
        for row in range(5):
            if row in (i * 3 % 5, (i * 3 + 1) % 5):
                continue
            offset = 8 + (row % 2) * 11
            x = -offset if right else WIDTH + offset
            self.bullets.append(Bullet("blade", x, row * 19 + 9, 94 if right else -94, 0, 4))
        return 0.79

    def echo(self, i):
        # 光の柱の予告は発生時の位置に固定。プレイヤーを追いかけない
        self.beams.append(Beam(self.x, 30 if self.hard else 24))
        if i % 2 == 0:
            for x in (14, 56, 101, 146, 188):
                self.bullets.append(Bullet("drop", x, -6, 0, 54, 3))
        return 0.95

    def orbs(self, i):
        x = -6 if i % 2 else WIDTH + 6
        y = (14, 78, 33, 19, 56)[i % 5]
        self.bullets.append(Bullet("ball", x, y, 66 if x < 0 else -66, 57 if i % 3 else -57, 5))
        return 0.53

    def burst(self, i):
        # 扇の中央は発射時のプレイヤーを狙う
        x, y = (22, 180, 101, 53, 157)[i % 5], -9
        length = hypot(self.x - x, self.y - y)
        dx, dy = (self.x - x) / length, (self.y - y) / length
        for n in range(-2, 3):
            a = n * pi / 8
            vx = dx * cos(a) - dy * sin(a)
            vy = dy * cos(a) + dx * sin(a)
            self.bullets.append(Bullet("spark", x, y, vx * 65, vy * 65, 3))
        return 0.65

    def step(self, dx, dy, slow=False):
        """1/120 秒ぶん進め、今回ダメージを受けたかを返す。"""
        self.elapsed += STEP
        self.cooldown = max(0, self.cooldown - STEP)
        speed = (55 if slow else 116) * STEP / max(1, hypot(dx, dy))
        if round(self.elapsed / STEP) % 4 == 0:
            self.trail = [(self.x, self.y)] + self.trail[:4]
        self.x = min(WIDTH - 4, max(4, self.x + dx * speed))
        self.y = min(HEIGHT - 4, max(4, self.y + dy * speed))

        if self.elapsed >= self.next_spawn:
            spawn = (self.rain, self.blades, self.rewind, self.echo, self.orbs, self.burst)[self.pattern]
            delay = spawn(self.index)
            self.next_spawn += delay * (0.78 if self.hard else 1)
            self.index += 1

        for b in self.bullets:
            b.move()
        self.bullets = [b for b in self.bullets if -25 < b.x < WIDTH + 25 and -25 < b.y < HEIGHT + 25]
        for line in self.beams:
            line.age += STEP
        self.beams = [line for line in self.beams if line.age < 1.11]
        if self.cooldown:
            return False

        # 星の中心の半径 2 px だけを当たり判定に使う
        hit = any(hypot(b.x - self.x, b.y - self.y) < 2 + b.radius for b in self.bullets)
        hit |= any(line.active and abs(line.x - self.x) < line.width / 2 + 2 for line in self.beams)
        if hit:
            self.cooldown = 0.82
        return hit

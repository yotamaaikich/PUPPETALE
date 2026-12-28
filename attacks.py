"""ビームの発射と当たり判定。回避枠の左上を原点とする。"""

from dataclasses import dataclass
from math import cos, hypot, pi, sin

WIDTH = HEIGHT = 144
CENTER = WIDTH / 2
DURATION = 5.6
GATE_TIME = 3.8
FINAL_DURATION = GATE_TIME + 11.2
STEP = 1 / 120
PATTERNS = ("先制", "交差", "糸渡り", "糸車", "巻き戻し", "青い糸", "大口径")

# 各弾幕の切れ目を通って順に拾えるよう、出現位置を固定する。
KNOTS = (
    ((42, 134), (108, 126), (54, 48)),
    ((34, 34), (110, 72), (34, 110)),
    ((147, 50), (94, 66), (151, 48)),
    ((72, 38), (38, 72), (96, 96)),
    ((112, 44), (64, 112), (28, 44)),
    ((42, 100), (106, 42), (40, 44)),
    ((54, 38), (92, 90), (52, 46)),
)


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


def pattern_for(turn):
    # 長期戦になっても序盤の攻撃には戻さない。
    if turn < len(PATTERNS):
        return turn
    return 3 + (turn - 3) % (len(PATTERNS) - 3)


class Wave:
    def __init__(self, turn, phase=0, *, untie=False, finale=False):
        self.pattern = pattern_for(turn)
        self.finale = finale
        self.name = "最後の糸" if finale else PATTERNS[self.pattern]
        self.duration = FINAL_DURATION if finale else DURATION
        self.knots = KNOTS[self.pattern] if untie else ()
        self.collected = 0
        self.lockout = 0
        self.phase = 3 if finale else phase
        self.bridge = not finale and self.pattern == 2
        self.width, self.height = (218, 100) if self.bridge else (WIDTH, HEIGHT)
        self.x, self.y = self.width / 2, self.height / 2
        self.gravity = (0, 0)
        self.velocity = 0
        self.jump_held = False
        self.buffer = 0
        self.grounded = False
        self.riding = False
        if finale or self.pattern in (0, 2):
            self.pull(0, 1)
        self.beams = []
        self.elapsed = 0
        self.contact = 0
        self.next_spawn = 0.35 if turn == 0 else 0.22
        if finale:
            self.next_spawn = GATE_TIME + 0.22
        self.index = 0
        self.trail = []
        self.path = []
        self.sounds = []

    def pull(self, gx, gy):
        self.gravity = gx, gy
        self.velocity = 280 if gx or gy else 0
        self.grounded = self.riding = self.jump_held = False
        self.buffer = 0

    @property
    def belt_speed(self):
        return 62 + 5 * self.phase

    def platforms(self):
        for i in range(-1, 8):
            x = self.width / 2 + 12 + i * 76 - self.elapsed * self.belt_speed
            if -24 < x < self.width + 24:
                yield x, (74, 52, 70, 42)[i % 4]

    def gates(self):
        # 横切る針のすき間。高いジャンプ、着地、低いジャンプを使い分ける。
        if not self.finale or self.elapsed >= GATE_TIME:
            return
        half = 15
        for i, middle in enumerate((86, 140, 118, 140, 86)):
            x = CENTER + (0.84 + i * 0.61 - self.elapsed) * 160
            if -5 < x < self.width + 5:
                yield x, middle - half, middle + half

    def move(self, dx, dy, slow):
        speed = 54 if slow else 133
        gx, gy = self.gravity
        if not (gx or gy):
            shift = speed * STEP / max(1, hypot(dx, dy))
            self.x += dx * shift
            self.y += dy * shift
        else:
            # 重力方向だけ速度を積分する。壁に沿う方向は通常通り動ける。
            jump = dx * gx + dy * gy < 0
            if jump and not self.jump_held:
                self.buffer = 0.10
            self.jump_held = jump
            if self.grounded and self.buffer > 0:
                self.velocity = -375
                self.buffer = 0
                self.riding = False
                self.sounds.append("jump")
            self.buffer = max(0, self.buffer - STEP)
            if not jump and self.velocity < -210:
                self.velocity = -210
            self.velocity = min(550, self.velocity + 1120 * STEP)
            old_y = self.y
            self.x += (gx * self.velocity if gx else dx * speed) * STEP
            self.y += (gy * self.velocity if gy else dy * speed) * STEP
            if self.riding:
                self.x -= self.belt_speed * STEP
            self.riding = False
            if self.bridge and self.velocity >= 0:
                for x, y in self.platforms():
                    if abs(x - self.x) <= 23 and old_y <= y - 4 <= self.y:
                        self.y = y - 4
                        self.riding = True
                        break
            self.grounded = self.riding or (
                (gx == 1 and self.x >= self.width - 4)
                or (gx == -1 and self.x <= 4)
                or (gy == 1 and self.y >= self.height - 4)
                or (gy == -1 and self.y <= 4)
            )
            if self.grounded:
                self.velocity = 0
        self.x = min(self.width - 4, max(4, self.x))
        self.y = min(self.height - 4, max(4, self.y))

    def aim(self, sx, sy, x, y, width=13, delay=0.55, hold=0.24, *, spin=0, sweep=0):
        width += self.phase
        delay *= (1.0, 0.94, 0.87, 0.80)[self.phase]
        if self.elapsed + delay + 0.12 <= self.duration:
            self.beams.append(Beam(sx, sy, x, y, width, delay, hold, spin=spin, sweep=sweep))

    def axis(self, side, width, delay, hold=0.24):
        # 予告を出した瞬間の位置を狙う。発射後は追尾しない。
        if side % 2:
            source = (self.x, -7 if side == 1 else self.height + 7)
        else:
            source = (-7 if side == 0 else self.width + 7, self.y)
        self.aim(*source, self.x, self.y, width, delay, hold)

    def opening(self, i):
        if i < 2:
            self.aim(-7, 137, CENTER, 137, 25, 0.64, 0.20)
            if i == 1:
                self.axis(1, 17, 0.54)
            return 0.90
        if i == 2:
            self.pull(0, 0)
        if i in (4, 5):
            return self.cross(i - 4)
        self.axis(i % 4, 19, 0.43)
        if i in (2, 6):
            self.axis((i + 1) % 4, 19, 0.43)
        return 0.46

    def crossing(self, i):
        self.axis(1, 20, 0.66 if i == 0 else 0.51, 0.28)
        return 1.08

    def cross(self, i):
        # 十字は四隅、斜めは辺の中央が安全。四方の砲口が同時に開く。
        for side in (-7, WIDTH + 7):
            if i % 2:
                self.aim(side, -7, CENTER, CENTER, 32, 0.54, 0.26)
                self.aim(side, HEIGHT + 7, CENTER, CENTER, 32, 0.54, 0.26)
            else:
                self.aim(side, CENTER, CENTER, CENTER, 44, 0.54, 0.26)
                self.aim(CENTER, side, CENTER, CENTER, 44, 0.54, 0.26)
        if i >= 2:
            self.axis(i % 4, 16, 0.54, 0.26)
        return 0.82

    def rewind(self, i):
        # 赤い点を最後に通った位置から順に撃つ。
        if i < 5:
            self.path.append((self.x, self.y))
            self.axis((i + 1) % 4, 16, 0.45)
            return 0.48
        if self.path:
            x, y = self.path.pop()
            self.axis(i % 4, 15, 0.44)
            self.aim(-7 if i % 2 else WIDTH + 7, 10 if i % 3 else HEIGHT - 10, x, y, 19, 0.44)
        elif i == 10:
            self.axis(0, 26, 0.43)
            self.axis(3, 26, 0.43)
        return 0.42

    def wheel(self, i):
        if i == 0:
            self.aim(-7, CENTER, CENTER, CENTER, 14, 0.72, 4.54, spin=pi * (4 + 0.24 * self.phase))
            return 1.12
        self.axis(i % 4, 14, 0.48, 0.18)
        return 0.86

    def thread(self, i):
        if i % 3 == 0:
            sign = 1 if i % 6 == 0 else -1
            x = 5 if sign == 1 else WIDTH - 5
            self.aim(x, -7, x, CENTER, 16, 0.40, 0.94, sweep=sign)
            self.axis(0, 20, 0.49)
            return 0.84
        self.axis(i % 4, 19, 0.44)
        return 0.50

    def heavy(self, i):
        # 縦と横を交互に撃つ。4列のうち砲口のない1列が通路。
        gap = (1, 2, 2, 1, 0, 2)[i % 6]
        for lane in range(4):
            if lane == gap:
                continue
            p = 18 + 36 * lane
            if i % 2:
                self.aim(-7, p, CENTER, p, 36, 0.67, 0.30)
            else:
                self.aim(p, -7, p, CENTER, 36, 0.67, 0.30)
        return 0.87

    def last_string(self, i):
        # 十字と斜め → 水色の糸 → 逆回転しながら狙撃 → 壁と天井に引っ張る。
        if i == 0:
            self.pull(0, 0)
        if i < 3:
            return self.cross(i)
        if i < 6:
            return self.thread(i - 3)
        if i == 6:
            self.aim(-7, CENTER, CENTER, CENTER, 14, 0.65, 3.2, spin=-pi * 3.6)
            return 0.88
        if i < 11:
            self.axis(i % 4, 15, 0.46, 0.18)
            return 0.74
        if i == 11:
            self.pull(-1, 0)
            self.aim(7, -7, 7, CENTER, 28, 0.72, 0.19)
        elif i == 12:
            self.pull(1, 0)
            self.aim(137, -7, 137, CENTER, 28, 0.72, 0.19)
        elif i == 13:
            self.pull(0, -1)
            self.aim(-7, 7, CENTER, 7, 28, 0.72, 0.19)
        return 0.94

    @property
    def target(self):
        if self.collected < len(self.knots):
            return self.knots[self.collected]
        return None

    def collect(self):
        self.lockout = max(0, self.lockout - STEP)
        if self.contact == 1 and self.target and self.collected:
            self.collected -= 1
            self.lockout = 0.30
        if self.contact or self.lockout or not self.target:
            return
        x, y = self.target
        if hypot(self.x - x, self.y - y) <= 10 - 0.7 * self.phase:
            self.collected += 1
            # まとめて拾えないように、次の結び目は弾幕の途中で開く。
            self.lockout = max(0, self.collected * 1.45 - self.elapsed) if self.target else 0
            self.sounds.append("chime")

    def step(self, dx, dy, slow=False):
        self.elapsed += STEP
        old = self.x, self.y
        if round(self.elapsed / STEP) % 4 == 0:
            self.trail = [old] + self.trail[:4]
        self.move(dx, dy, slow)

        if self.elapsed >= self.next_spawn:
            count = len(self.beams)
            spawn = (
                self.opening, self.cross, self.crossing, self.wheel,
                self.rewind, self.thread, self.heavy,
            )
            attack = self.last_string if self.finale else spawn[self.pattern]
            delay = attack(self.index)
            if len(self.beams) > count:
                self.sounds.append("charge")
            self.next_spawn += delay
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
        needles = self.bridge and self.elapsed >= 1.15 and self.y >= self.height - 14
        gate = any(
            abs(self.x - x) < 5 and not top + 2 < self.y < bottom - 2
            for x, top, bottom in self.gates()
        )
        touching = needles or gate or any(b.hits(self.x, self.y, moving) for b in self.beams)
        self.contact = self.contact + 1 if touching else 0
        if self.knots:
            self.collect()
        return touching and (self.contact - 1) % (11 - self.phase) == 0

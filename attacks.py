"""ビームの発射と当たり判定。回避枠の左上を原点とする。"""

from dataclasses import dataclass
from math import cos, hypot, pi, sin

WIDTH = HEIGHT = 144
CENTER = WIDTH / 2
DURATION = 5.6
SHIFT_DURATION = 8.4
GATE_TIME = 3.8
FINAL_DURATION = GATE_TIME + 11.2
STEP = 1 / 120


@dataclass
class Needle:
    tip: float
    y: float
    direction: int
    blue: bool = False
    length: int = 36

    def hits(self, x, y, moving=True):
        if self.blue and not moving:
            return False
        along = (self.tip - x) * self.direction
        return -2 <= along <= self.length + 2 and abs(self.y - y) <= 4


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
    radial: bool = False
    plush: str = "rabbit"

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
    def __init__(self, name, phase=0):
        self.name = name
        self.phase = phase
        self.finale = name == "最後の糸"
        self.shifting = name == "解"
        self.duration = FINAL_DURATION if self.finale else DURATION
        self.attack = {
            "先制": self.opening, "縫い針": self.stitches, "解": self.crossing,
            "連弾": self.volley, "糸車": self.wheel,
            "交差": self.cross, "大口径": self.heavy,
            "巻き戻し": self.rewind, "青い糸": self.thread, "最後の糸": self.last_string,
        }[name]
        self.width, self.height = (218, 100) if self.shifting else (WIDTH, HEIGHT)
        self.in_ring = False
        self.center_x = 206
        if self.shifting:
            self.duration = SHIFT_DURATION
        self.x, self.y = self.width / 2, self.height / 2
        self.gravity = (0, 0)
        self.velocity = 0
        self.jump_held = False
        self.buffer = 0
        self.grounded = False
        if self.finale or name in ("先制", "解", "縫い針"):
            self.pull(0, 1)
        self.beams = []
        self.needles = []
        self.elapsed = 0
        self.contact = 0
        self.next_spawn = 0.35 if name == "先制" else 0.22
        if self.finale:
            self.next_spawn = GATE_TIME + 0.22
        self.index = 0
        self.trail = []
        if name == "連弾":
            self.set_ring(True)
        self.path = []
        self.sounds = []

    def pull(self, gx, gy):
        self.gravity = gx, gy
        self.velocity = 280 if gx or gy else 0
        self.grounded = self.jump_held = False
        self.buffer = 0

    @property
    def origin(self):
        cy = 134 if self.in_ring else 119
        return self.center_x - self.width // 2, cy - self.height // 2

    def set_ring(self, enabled):
        # 中心からの距離を保ったまま連弾用の枠に切り替える。
        self.in_ring = enabled
        side = 96 if enabled else WIDTH
        offset = (side - self.width) / 2
        self.width = self.height = side
        self.center_x = 200 if enabled else 206
        self.x = min(side - 4, max(4, self.x + offset))
        self.y = min(side - 4, max(4, self.y + offset))
        self.trail.clear()

    def shift_box(self):
        def ease(start, end):
            t = min(1, max(0, (self.elapsed - start) / (end - start)))
            return t * t * (3 - 2 * t)

        left, top = self.origin
        shrink = ease(2.65, 3.20)
        slide = ease(4.08, 4.72)
        expand = ease(5.64, 6.20)
        self.width = 218 - 2 * round(67 * (shrink - expand))
        self.height = 100 - 2 * round(8 * (shrink - expand))
        self.center_x = 206 + round(-42 * shrink + 84 * slide - 42 * expand)
        # 空中のハートは画面上の位置を保ち、動く壁が追いついたときだけ押す。
        ox, oy = self.origin
        if (left, top) != (ox, oy):
            self.x += left - ox
            self.y += top - oy
            self.trail = [(x + left - ox, y + top - oy) for x, y in self.trail]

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
                self.sounds.append("jump")
            self.buffer = max(0, self.buffer - STEP)
            if not jump and self.velocity < -210:
                self.velocity = -210
            self.velocity = min(550, self.velocity + 1120 * STEP)
            self.x += (gx * self.velocity if gx else dx * speed) * STEP
            self.y += (gy * self.velocity if gy else dy * speed) * STEP
            self.grounded = (
                (gx == 1 and self.x >= self.width - 4)
                or (gx == -1 and self.x <= 4)
                or (gy == 1 and self.y >= self.height - 4)
                or (gy == -1 and self.y <= 4)
            )
            if self.grounded:
                self.velocity = 0
        self.x = min(self.width - 4, max(4, self.x))
        self.y = min(self.height - 4, max(4, self.y))

    def aim(self, sx, sy, x, y, width=13, delay=0.55, hold=0.24, *, spin=0, sweep=0, radial=False):
        if radial or spin:
            plush = "owl"
        elif width >= 24:
            plush = "bear"
        else:
            plush = "rabbit"
        width += self.phase
        delay *= (1.0, 0.94, 0.87, 0.80)[self.phase]
        if self.elapsed + delay + 0.12 <= self.duration:
            self.beams.append(Beam(
                sx, sy, x, y, width, delay, hold,
                spin=spin, sweep=sweep, radial=radial, plush=plush,
            ))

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
        # 床 → 左壁 → 右壁 → 床。壁が止まってからビームを撃つ。
        if i < 3:
            side, y = ((-1, 94), (1, 48), (1, 94))[i]
            self.shoot_needle(side, y)
            return (0.46, 0.60, 1.38)[i]
        if i == 3:
            self.pull(-1, 0)
            return 0.52
        if i == 4:
            self.aim(6, -7, 6, 40, 22, 0.58, 0.22)
            return 0.90
        if i == 5:
            self.pull(1, 0)
            return 0.58
        if i == 6:
            self.aim(self.width - 6, -7, self.width - 6, 40, 22, 0.63, 0.22)
            return 0.98
        if i == 7:
            self.pull(0, 1)
            return 0.60
        if i < 11:
            side, y = ((1, 94), (-1, 57), (-1, 94))[i - 8]
            self.shoot_needle(side, y)
            return 0.48
        return self.duration

    def stitches(self, i):
        # 白の直後に水色が来る組は、着地してから動かずにやり過ごせる。
        if i >= 6:
            return self.duration
        self.shoot_needle(1 if i % 2 else -1, 138, blue=i in (1, 4))
        return 0.86

    def shoot_needle(self, direction, y, blue=False):
        self.needles.append(Needle(0 if direction > 0 else self.width, y, direction, blue))
        self.sounds.append("charge")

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

    def volley(self, i, reverse=False):
        # 砲口を円周に沿って一つずつ出す。直前の光線が残るうちに次を撃つ。
        angle = i * pi / 10 * (1 if reverse else -1)
        cx, cy = self.width / 2, self.height / 2
        sx, sy = cx - 96 * cos(angle), cy - 96 * sin(angle)
        delay = 0.46 if reverse else 0.53
        self.aim(sx, sy, cx, cy, 10, delay, 0.55, radial=True)
        return max(0.12, 0.185 - 0.002 * i)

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
        # 十字と斜め → 水色の糸 → 逆回転の連弾 → 壁と天井に引っ張る。
        if i == 0:
            self.pull(0, 0)
        if i < 3:
            return self.cross(i)
        if i < 6:
            return self.thread(i - 3)
        if i == 6:
            self.set_ring(True)
        if i < 24:
            self.volley(i - 6, reverse=True)
            return 1.13 if i == 23 else 0.15
        if i == 24:
            self.set_ring(False)
            self.pull(-1, 0)
            self.aim(7, -7, 7, CENTER, 28, 0.72, 0.19)
        elif i == 25:
            self.pull(1, 0)
            self.aim(137, -7, 137, CENTER, 28, 0.72, 0.19)
        elif i == 26:
            self.pull(0, -1)
            self.aim(-7, 7, CENTER, 7, 28, 0.72, 0.19)
        return 0.94

    def step(self, dx, dy, slow=False):
        self.elapsed += STEP
        if self.shifting:
            self.shift_box()
        old = self.x, self.y
        if round(self.elapsed / STEP) % 4 == 0:
            self.trail = [old] + self.trail[:4]
        self.move(dx, dy, slow)

        if self.elapsed >= self.next_spawn:
            count = len(self.beams)
            delay = self.attack(self.index)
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
        if self.needles:
            for needle in self.needles:
                needle.tip += needle.direction * (194 + self.phase * 9) * STEP
            self.needles = [n for n in self.needles if -n.length < n.tip < self.width + n.length]

        # 接触中だけ連続で削る。交差点に重なっても一度に二重には引かない。
        moving = old != (self.x, self.y)
        needles = any(n.hits(self.x, self.y, moving) for n in self.needles)
        gate = any(
            abs(self.x - x) < 5 and not top + 2 < self.y < bottom - 2
            for x, top, bottom in self.gates()
        )
        touching = needles or gate or any(b.hits(self.x, self.y, moving) for b in self.beams)
        self.contact = self.contact + 1 if touching else 0
        return touching and (self.contact - 1) % (11 - self.phase) == 0

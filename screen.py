"""400 × 280 の画面に描き、最後に main 側でウィンドウに合わせて拡大する。"""

from math import pi, sin

import pygame as pg

from attacks import FINAL_DURATION, PATTERNS, pattern_for
from battle import COMMANDS, ENEMY, ENEMY_HP, FOOD, MAX_HP, PARTS
from game import KANA

SIZE = (400, 280)
BLACK = "#000000"
WHITE = "#ffffff"
GRAY = "#aaaaaa"
DARK = "#555555"
ORANGE = "#ff8028"
YELLOW = "#ffff00"
BLUE = "#285aff"
RED = "#ff2828"
HP_LOST = "#cc0000"
THREAD = "#36eaff"
PURPLE = "#cc42ff"

ICONS = (
    (
        "..........###",
        ".........##.#",
        "........##..#",
        ".......##..#.",
        "......##..#..",
        ".#...##..#...",
        "..#.##..#....",
        "...##..#.....",
        "...####......",
        "..##.##......",
        ".##...##.....",
        "##.....#.....",
        "#............",
    ),
    (
        ".............",
        "..#########..",
        ".##.......##.",
        "##.........##",
        "#...........#",
        "#..#..#..#..#",
        "#...........#",
        "##.........##",
        ".##.......##.",
        "..####..###..",
        ".....#.#.....",
        ".....##......",
        ".....#.......",
    ),
    (
        "....#####....",
        "....#####....",
        ".....#.#.....",
        ".....#.#.....",
        "...###.###...",
        "..##.....##..",
        ".##.......##.",
        ".#..####...#.",
        ".#.#########.",
        ".#.#########.",
        "..#########..",
        "...#######...",
        ".............",
    ),
    (
        ".....###.....",
        "....##.##....",
        "...##...##...",
        "...#.....#...",
        "...#.........",
        ".###########.",
        ".#.........#.",
        ".#....#....#.",
        ".#...###...#.",
        ".#....#....#.",
        ".#....#....#.",
        ".#.........#.",
        ".###########.",
    ),
)


class Screen:
    def __init__(self, assets):
        self.keys = ("Z", "X", "C")
        self.canvas = pg.Surface(SIZE)
        self.font = pg.font.Font(assets / "DotGothic16-Regular.ttf", 16)
        self.puppet = pg.image.load(assets / "puppet.png").convert_alpha()

    def text(self, message, x, y, color=WHITE, center=False):
        for row, line in enumerate(message.split("\n")):
            pic = self.font.render(line, False, color)
            left = x - pic.get_width() // 2 if center else x
            self.canvas.blit(pic, (left, y + row * 21 - 5))

    def box(self, x, y, w, h, color=WHITE, width=2):
        pg.draw.rect(self.canvas, color, (x, y, w, h), width)

    def star(self, x, y, radius, color):
        r = radius
        inner = max(1, r // 3)
        pg.draw.polygon(
            self.canvas,
            color,
            [
                (x, y - r),
                (x + inner, y - inner),
                (x + r, y),
                (x + inner, y + inner),
                (x, y + r),
                (x - inner, y + inner),
                (x - r, y),
                (x - inner, y - inner),
            ],
        )

    def portrait(self, g, t):
        face = g.face
        if g.mode in ("aim", "eat"):
            face = 1
        elif g.mode == "dodge":
            face = 3 if g.wave.next_spawn - g.time < 0.2 else 0
        hit = g.command == 0 and g.mode == "result" and g.time < 0.36
        center = 200
        if hit:
            if g.damage:
                center += round(6 * sin(g.time * 86) * (1 - g.time / 0.36))
            else:
                center -= round(49 * sin(pi * g.time / 0.36))
        frame = int(t * (9 + g.phase * 2)) % 16
        detached = g.wave.finale or g.ending in ("解放", "勝利")
        row = 12 if detached else face + 4 * min(g.phase, 2)
        if detached:
            frame = 0
        sprite = self.puppet.subsurface(frame * 128, row * 122, 128, 122)
        if g.mode == "dodge":
            self.canvas.blit(sprite, (-30 if g.wave.bridge else -15, 57))
        else:
            self.canvas.blit(sprite, (center - 64, 2))
        if g.mode != "dodge" and getattr(self, "player", ""):
            self.text(self.player, 20, 107, GRAY)
        if hit and g.time < 0.23:
            pg.draw.line(self.canvas, WHITE, (177, 109), (220, 53), 2)
        if g.mode in ("aim", "result") and g.command == 0:
            self.text(ENEMY, 17, 42)
            self.box(17, 65, 69, 5, DARK, 0)
            self.box(17, 65, round(69 * g.enemy_hp / ENEMY_HP), 5, RED, 0)
            if g.mode == "result":
                self.text(f"-{g.damage}" if g.damage else "MISS", 52, 76, RED, True)

    def status(self, g, y):
        self.text("HP", 21, y)
        self.box(46, y + 3, 100, 10, HP_LOST, 0)
        self.box(46, y + 3, 100 * g.hp // MAX_HP, 10, PURPLE, 0)
        self.box(46, y + 3, 100 * (g.hp - g.pending) // MAX_HP, 10, YELLOW, 0)
        self.text(f"{g.hp:02} / {MAX_HP}", 155, y, RED if g.hp <= 6 else WHITE)
        self.text("解除", 280, y)
        for i in range(len(PARTS)):
            x = 326 + i * 22
            lit = i < g.links
            pg.draw.polygon(
                self.canvas,
                YELLOW if lit else WHITE,
                [(x, y + 1), (x + 6, y + 8), (x, y + 15), (x - 6, y + 8)],
                0 if lit else 2,
            )

    def commands(self, g):
        for i, label in enumerate(COMMANDS):
            x, y = 18 + i * 94, 222
            on = i == g.command
            ink = YELLOW if on else ORANGE
            self.box(x, y, 82, 31, ink, 2)
            if on:
                self.star(x + 19, y + 15, 7, BLUE)
            else:
                for row, pattern in enumerate(ICONS[i]):
                    for col, pixel in enumerate(pattern):
                        if pixel == "#":
                            self.canvas.set_at((x + 13 + col, y + 9 + row), ink)
            if i == 3 and g.links == len(PARTS):
                ink = YELLOW
            for n, letter in enumerate(label):
                left = x + 34 + n * 18
                self.text(letter, left, y + 8, ink)
                self.text(letter, left + 1, y + 8, ink)

    def options(self, g, y):
        stride = 354 / len(g.options)
        for i, label in enumerate(g.options):
            x = round(23 + (i + 0.5) * stride)
            color = WHITE
            if i == g.cursor:
                color = YELLOW
                self.star(x - self.font.size(label)[0] // 2 - 10, y + 8, 6, BLUE)
            self.text(label, x, y, color, True)

    def panel(self, g):
        self.box(18, 130, 364, 62)
        if g.mode == "end":
            self.text(g.ending, 200, 140, YELLOW if g.hp else RED, True)
            turns = g.turn + int(g.ending == "敗北")
            self.text(f"{turns} ターン    HP {g.hp}/{MAX_HP}", 200, 162, WHITE, True)
            self.options(g, 209)
            return
        if g.mode == "untie":
            self.text(f"{PARTS[g.links]}　次の弾幕で黄色の結び目を３つ取る", 32, 140, YELLOW)
            self.text("３つそろう前に当たると１つ失う", 32, 164)
        elif g.mode == "release":
            self.text("最後の糸", 32, 140, YELLOW)
            self.text(f"{FINAL_DURATION:.1f} 秒間よけきれば解放", 32, 164)
        elif g.mode == "eat":
            hint = f"HP +{FOOD[g.cursor][1]}"
            if g.items[g.cursor] == 0:
                hint = "残り 0"
            elif g.hp == MAX_HP:
                hint = "HP最大"
            self.text(hint, 32, 140)
            self.options(g, 165)
        elif g.mode == "aim":
            self.text(f"中央に合わせて {self.keys[0]} で止める", 200, 138, WHITE, True)
            for half_width, color in ((155, DARK), (102, GRAY), (46, WHITE), (13, YELLOW)):
                self.box(200 - half_width, 165, half_width * 2, 14, color, 0)
            self.box(199, 165, 2, 14, BLACK, 0)
            marker = round(45 + g.marker * 310)
            self.box(marker - 3, 159, 7, 26, BLACK, 0)
            self.box(marker - 1, 159, 3, 26, BLUE, 0)
        elif g.mode == "result":
            self.text(g.result, 32, 141)
            if g.wave.finale:
                self.text(f"最後の糸　{FINAL_DURATION:.0f}秒間よけきる", 32, 164, YELLOW)
            else:
                self.text(f"次の攻撃　{g.wave.name}", 32, 164, GRAY)
        else:
            remaining = len(PARTS) - g.links
            hints = (
                "青い針を中央で止める",
                f"{PARTS[g.links]}の糸をほどく" if remaining else "すべて解除済み",
                "道具でHPを回復",
                f"解放まで あと{remaining}か所" if remaining else "最後の攻撃をよけきる",
            )
            if g.result and g.command in (1, 3):
                self.text(g.result, 32, 141, YELLOW if g.wave.target is None else RED)
            else:
                self.text(f"{ENEMY}    HP {g.enemy_hp} / {ENEMY_HP}", 32, 141)
            self.text(hints[g.command], 32, 164)
        self.status(g, 199)
        self.commands(g)

    def beam(self, b, x, y, width, height):
        # 発射方向とその垂線を基準に光線と砲口を描く。
        def point(along, across):
            return (
                round(x + b.sx + b.dx * along - b.dy * across),
                round(y + b.sy + b.dy * along + b.dx * across),
            )

        color = THREAD if b.sweep else WHITE
        if b.active:
            r = b.radius
            self.canvas.set_clip((x - 7, y - 7, width + 14, height + 14))
            pg.draw.polygon(
                self.canvas, color, [point(0, -r), point(230, -r), point(230, r), point(0, r)]
            )
            self.canvas.set_clip(None)
        elif b.age < b.warning:
            self.canvas.set_clip((x, y, width, height))
            for i in range(0, 230, 8):
                pg.draw.line(
                    self.canvas, THREAD if b.sweep else RED, point(i, 0), point(i + 4, 0)
                )
            if b.warning - b.age < 0.19:
                for sign in (-1, 1):
                    a = sign * b.width / 2
                    for pos in range(0, 230, 10):
                        pg.draw.line(self.canvas, THREAD if b.sweep else "#a30000",
                                     point(pos, a), point(pos + 3, a))
            self.canvas.set_clip(None)

    def muzzle(self, b, x, y):
        # 糸巻きの上下が開き、中心から発射。撃った瞬間だけ後ろに下がる。
        charge = min(1, b.age / b.warning)
        recoil = 4 * max(0, 1 - (b.age - b.warning) / 0.14) if b.active else 0
        slide = 5 * max(0, 1 - b.age / 0.17) ** 2 + recoil
        slide += 40 * max(0, b.age - b.warning - b.hold)
        gap = min(11, b.radius) if b.active else 1 + 4 * charge
        ink = THREAD if b.sweep else WHITE

        def point(a, h):
            return (
                round(x + b.sx + (a - slide) * b.dx - h * b.dy),
                round(y + b.sy + (a - slide) * b.dy + h * b.dx),
            )

        def shape(vertices, color):
            pg.draw.polygon(self.canvas, color, [point(a, h) for a, h in vertices])

        if b.active:
            shape([(-11, 0), (0, -b.radius), (6, -b.radius), (6, b.radius), (0, b.radius)], ink)
        for sign in (-1, 1):
            jaw = [(-18, 4), (-10, gap + 4), (2, gap + 6), (-3, gap + 1), (-11, gap)]
            shape([(a, sign * h) for a, h in jaw], ink)
        shape([(-23, 0), (-14, -9), (-4, 0), (-14, 9)], ink)
        shape([(-19, 0), (-14, -5), (-8, 0), (-14, 5)], BLACK)
        if b.age < b.warning or b.active:
            eye = ink if b.active else THREAD if b.sweep else RED
            self.star(*point(-14, 0), 3 if b.active else round(1 + 2 * charge), eye)
        if not b.active and 0.65 < charge < 1:
            pg.draw.line(self.canvas, ink, point(-5, 0), point(6, 0))

    @staticmethod
    def dodge_hint(wave):
        if wave.gravity != (0, 0):
            return {
                (0, 1): "上でジャンプ　長押しで高く",
                (0, -1): "下でジャンプ",
                (-1, 0): "右でジャンプ",
                (1, 0): "左でジャンプ",
            }[wave.gravity]
        if any(beam.sweep for beam in wave.beams):
            return "水色の糸は止まって回避"
        if wave.finale:
            if any(beam.spin for beam in wave.beams):
                return "時計回りに移動"
            return "最後までよけきる"
        return (
            "赤い線から離れる", "十字と斜めを交互に回避", "足場を渡る",
            "反時計回りに移動", "赤い点を逆順に攻撃",
            "白いビームは動いて回避", "砲口のない列に入る",
        )[wave.pattern]

    def heart(self, x, y, color):
        # 中央の白い縫い目が当たり判定の中心。
        rows = (4, 5, 6, 6, 6, 5, 4, 3, 2, 1, 0)
        for row, radius in enumerate(rows):
            self.box(x - radius - 1, y + row - 6, 2 * radius + 3, 3, BLACK, 0)
        for row, radius in enumerate(rows):
            self.box(x - radius, y + row - 5, 2 * radius + 1, 1, color, 0)
        self.box(x - 1, y - 5, 3, 1, BLACK, 0)
        self.box(x, y - 4, 1, 1, BLACK, 0)
        self.box(x - 1, y - 1, 3, 3, WHITE, 0)

    def bridge(self, wave, x, y):
        self.canvas.set_clip((x, y, wave.width, wave.height))
        color = WHITE if wave.elapsed >= 1.15 else RED
        base = y + wave.height - 1
        for i in range(x + 2, x + wave.width, 7):
            pg.draw.polygon(self.canvas, color, [(i - 2, base), (i, base - 11), (i + 2, base)])
        for cx, cy in wave.platforms():
            left, top = x + round(cx) - 22, y + cy
            self.box(left, top, 45, 4, WHITE, 1)
            self.box(left + 2, top - 1, 3, 6, WHITE, 0)
            self.box(left + 40, top - 1, 3, 6, WHITE, 0)
        self.canvas.set_clip(None)

    def control_bar(self, x, y, gx, gy):
        # 人形から離れた十字棒が、ハートの動きに合わせて壁の外を滑る。
        for slope in (-1, 1):
            dx, dy = 21 * gy + 4 * gx * slope, -21 * gx + 4 * gy * slope
            ends = (x - dx, y - dy), (x + dx, y + dy)
            pg.draw.line(self.canvas, BLACK, *ends, 5)
            pg.draw.line(self.canvas, WHITE, *ends, 3)
        self.box(x - 1, y - 1, 3, 3, BLACK, 0)

    def dodge(self, g):
        wave = g.wave
        w, h = wave.width, wave.height
        x, y = 206 - w // 2, 119 - h // 2
        self.box(x - 3, y - 3, w + 6, h + 6, RED if wave.contact else WHITE, 2)
        if wave.bridge:
            self.bridge(wave, x, y)
        for b in sorted(wave.beams, key=lambda beam: beam.active):
            self.beam(b, x, y, w, h)
        for b in wave.beams:
            self.muzzle(b, x, y)
        self.canvas.set_clip((x, y, w, h))
        pulled = wave.gravity != (0, 0)
        for cx, top, bottom in wave.gates():
            sx = x + round(cx)
            for tip, edge, sign in ((top, 0, -1), (bottom, h, 1)):
                if tip > h:
                    continue
                pg.draw.line(self.canvas, WHITE, (sx, y + edge), (sx, y + tip + 6 * sign), 3)
                pg.draw.polygon(self.canvas, WHITE, [
                    (sx, y + tip), (sx - 4, y + tip + 9 * sign), (sx + 4, y + tip + 9 * sign)
                ])
                self.box(sx - 1, y + tip + 8 * sign - 1, 3, 3, BLACK, 0)
        for sx, sy in wave.path:
            self.box(x + round(sx) - 1, y + round(sy) - 1, 3, 3, RED, 0)
        for i, (tx, ty) in enumerate(wave.trail):
            shade = 150 - i * 30
            color = (10, 30, shade) if pulled else (shade, 14, 20)
            self.star(round(x + tx), round(y + ty), 3 - i // 2, color)
        if wave.target:
            kx, ky = wave.target
            color = GRAY if wave.lockout else YELLOW
            for r, ink in ((8, BLACK), (6, color), (4 if wave.lockout else 3, BLACK)):
                corners = [(x + kx + u, y + ky + v) for u, v in ((0, -r), (r, 0), (0, r), (-r, 0))]
                pg.draw.polygon(self.canvas, ink, corners)
        px, py = round(x + wave.x), round(y + wave.y)
        self.canvas.set_clip(None)
        if pulled:
            gx, gy = wave.gravity
            cx, cy = x + w // 2, y + h // 2
            ax = px if not gx else cx + gx * (w // 2 + 5)
            ay = py if not gy else cy + gy * (h // 2 + 5)
            if wave.finale:
                ax += gx * 7
                ay += gy * 7
                self.control_bar(ax, ay, gx, gy)
            pg.draw.line(self.canvas, "#416ace", (px, py), (ax, ay))
            for d in (0, 7):
                sx, sy = cx + gx * (w // 2 + 22 + d), cy + gy * (h // 2 + 22 + d)
                pg.draw.lines(self.canvas, THREAD, False, [
                    (sx - gx * 4 + gy * 5, sy - gy * 4 + gx * 5),
                    (sx, sy), (sx - gx * 4 - gy * 5, sy - gy * 4 - gx * 5)
                ], 2)
        self.heart(px, py, BLUE if pulled else RED)
        info = 360 if wave.bridge else 352
        self.text(wave.name, info, 98, YELLOW if wave.finale else WHITE, True)
        self.text(f"{max(0, wave.duration - wave.elapsed):.1f} s", info, 122, GRAY, True)
        if wave.knots:
            color = RED if wave.contact and wave.target else YELLOW
            self.text("結び目", info, 151, color, True)
            self.text(f"{wave.collected} / {len(wave.knots)}", info, 172, color, True)
        self.status(g, 239)

    def choices(self, labels, position, y):
        for i, label in enumerate(labels):
            x = 115 + 170 * i
            if position == i:
                self.star(x - self.font.size(label)[0] // 2 - 11, y + 8, 6, BLUE)
            self.text(label, x, y, YELLOW if position == i else WHITE, True)

    def opening(self, lines, elapsed):
        y = 132 - (len(lines) - 1) * 15 - 9
        for i, (start, line) in enumerate(lines):
            if elapsed < start:
                break
            # 行の途中で表示位置が動かないよう、全文の幅で中央に合わせる。
            x = (SIZE[0] - self.font.size(line)[0]) // 2
            if i == len(lines) - 1:
                self.text(line, x, y + 30 * i + 18)
            else:
                letters = 1 + int((elapsed - start) * 26)
                self.text(line[:letters], x, y + i * 30)

    def name_input(self, game):
        ok, back, menu = self.keys
        if game.mode == "name":
            self.text("プレイヤーの名前", 200, 8, WHITE, True)
            self.text(game.name or "＿", 200, 33, YELLOW, True)
            for row, line in enumerate(game.grid):
                for col, letter in enumerate(line):
                    on = (game.row, game.col) == (row, col)
                    x, y = 56 + col * 32, 61 + row * 20
                    if on:
                        self.box(x - 10, y - 2, 20, 20, YELLOW, 0)
                    self.text(letter, x, y, BLACK if on else WHITE, True)
            row = len(game.grid)
            for i, label in enumerate(("英数" if game.grid == KANA else "カナ", "一字消す", "決定")):
                self.text(
                    label,
                    86 + i * 114,
                    65 + row * 20,
                    YELLOW if game.row == row and game.col == i else WHITE,
                    True,
                )
            self.text(f"上で決定欄へ   {ok} 選択   {back} 削除   {menu} 設定", 200, 255, GRAY, True)
        elif game.mode == "check":
            self.text(game.name, 200, 71, YELLOW, True)
            self.text("この名前で 戦闘を始めますか？", 200, 118, WHITE, True)
            self.choices(("はい", "いいえ"), game.cursor, 181)

    def settings(self, ctrl):
        name = {
            "pause": "メニュー",
            "keys": "キー設定",
            "buttons": "パッド設定",
            "reset": "戦闘をやり直しますか？",
        }
        self.text(name[ctrl.page], 200, 13, YELLOW, True)
        for i, label in enumerate(ctrl.rows):
            color = YELLOW if ctrl.cursor == i else WHITE
            y = 42 + 22 * i
            if ctrl.page in ("keys", "buttons") and i < 7:
                self.text(label, 96, y, color)
                key = pg.key.name(ctrl.keys[i]) if ctrl.page == "keys" else f"Button {ctrl.buttons[i]}"
                self.text("..." if ctrl.waiting and i == ctrl.cursor else key, 229, y, color)
            else:
                self.text(label, 200, y, color, True)
        help_text = "上下  選択   Enter  決定   Shift  戻る"
        if ctrl.waiting:
            help_text = "割り当てるキーを押す   Esc  中止"
        elif ctrl.page == "pause":
            help_text = "F4  全画面   Esc  長押しで終了"
        elif ctrl.page == "reset":
            help_text = "HPと道具を 元に戻します"
        self.text(help_text, 200, 253, GRAY, True)

    def draw(self, g, t):
        ok, back, menu = self.keys
        self.canvas.fill(BLACK)
        self.portrait(g, t)
        if g.mode == "dodge":
            self.dodge(g)
            help_text = self.dodge_hint(g.wave)
            if g.wave.knots and not g.wave.target:
                help_text = "３つそろった　残りをよけきる"
            elif g.wave.lockout and g.wave.gravity == (0, 0) and not any(b.sweep for b in g.wave.beams):
                help_text = "結び目が黄色になったら取れる"
        else:
            self.panel(g)
            help_text = f"左右 選択   {ok} 決定   {back} 戻る   {menu} 設定"
            if g.mode == "result":
                help_text = f"{ok} 回避開始    {self.dodge_hint(g.wave)}"
            elif g.mode in ("untie", "release"):
                name = PATTERNS[pattern_for(g.turn)] if g.mode == "untie" else "最後の糸"
                help_text = f"{ok} 開始　 {back} 戻る　 次の攻撃　{name}"
            elif g.mode == "end":
                help_text = f"左右 選択    {ok} 決定"
        self.text(help_text, 200, 261, GRAY, True)
        return self.canvas

    def render(self, game, ctrl, t, exit_time):
        self.player = str(game.data.get("player", ""))[:6]
        self.keys = [pg.key.name(key).upper()[:4] for key in ctrl.keys[4:]]
        self.canvas.fill(BLACK)
        if ctrl.page:
            self.settings(ctrl)
        elif game.mode == "opening":
            self.opening(game.opening, game.opening_time)
        elif game.mode == "battle":
            self.draw(game.battle, t)
        else:
            self.name_input(game)
        if game.error:
            self.box(0, 253, 400, 27, BLACK, 0)
            self.text("記録を保存できませんでした", 200, 256, RED, True)
        if exit_time:
            self.box(0, 251, 400, 29, BLACK, 0)
            self.text("終了します", 200, 254, WHITE, True)
            self.box(0, 275, int(400 * exit_time), 3, YELLOW, 0)
        return self.canvas

"""400 × 280 の画面に描き、最後に main 側でウィンドウに合わせて拡大する。"""

from math import pi, sin

import pygame as pg

from attacks import DURATION, HEIGHT, PATTERNS, WIDTH
from battle import COMMANDS, ENEMY_HP, FOOD, MAX_HP
from game import KANA, SPECIAL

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

    def bubble(self, speech, t):
        lines = speech.split("\n")
        width = max(self.font.size(line)[0] for line in lines) + 20
        height = 15 + len(lines) * 19
        x, y = min(254, 394 - width), 50 - height // 2
        # 角と吹き出しの先端をドット単位で描く
        for pad, color in ((0, WHITE), (2, BLACK)):
            for dx, dy in ((7, 0), (4, 1), (2, 2), (1, 4), (0, 7)):
                sx, sy = dx + pad, dy + pad
                self.box(x + sx, y + sy, width - 2 * sx, height - 2 * sy, color, 0)
        tip = y + height - 21
        for i, length in enumerate((2, 4, 6, 8, 11, 14, 17, 20, 15, 10)):
            self.box(x - length, tip + i * 2, length + 2, 2, WHITE, 0)
        for i, length in enumerate((0, 2, 4, 6, 9, 12, 10)):
            self.box(x - length, tip + 2 + i * 2, length + 3, 2, BLACK, 0)
        shown = len(speech) if t is None else max(1, int(t * 29))
        for i, line in enumerate(speech[:shown].split("\n")):
            self.text(line, x + 10, y + 8 + i * 19)

    def portrait(self, g, t):
        face, speech = g.face, g.speech
        if g.mode == "talk":
            face, speech = 0, g.scene.speech
        elif g.mode == "aim":
            face, speech = 1, "来い。"
        elif g.mode == "dodge":
            face, speech = (3 if g.wave.next_spawn - g.time < 0.2 else 0), ""
        elif g.mode == "eat":
            face, speech = 1, ""
        hit = g.command == 0 and g.mode == "reply" and g.time < 0.36
        center = 172 if speech else 200
        if hit:
            if g.damage:
                center += round(6 * sin(g.time * 86) * (1 - g.time / 0.36))
            else:
                center -= round(49 * sin(pi * g.time / 0.36))
        frame = int(t * 9) % 16
        row = 12 if g.ending == "解放" else face + 4 * min(g.links, 2)
        sprite = self.puppet.subsurface(frame * 128, row * 122, 128, 122)
        self.canvas.blit(sprite, (center - 64, 2))
        if getattr(self, "player", ""):
            self.text(self.player, 20, 107, GRAY)
        if speech:
            self.bubble(speech, g.time if g.mode in ("reply", "talk", "end") else None)
        if hit and g.time < 0.23:
            pg.draw.line(self.canvas, WHITE, (149, 109), (192, 53), 2)
        if g.mode in ("aim", "reply") and g.command == 0:
            self.text("糸遣い", 17, 42)
            self.box(17, 65, 69, 5, DARK, 0)
            self.box(17, 65, round(69 * g.enemy_hp / ENEMY_HP), 5, RED, 0)
            if g.mode == "reply":
                self.text(f"-{g.damage}" if g.damage else "MISS", 52, 76, RED, True)
        if g.hard:
            self.text("HARD", 17, 10, RED)

    def status(self, g, y):
        self.text("HP", 21, y)
        self.box(46, y + 3, 100, 10, HP_LOST, 0)
        self.box(46, y + 3, 100 * g.hp // MAX_HP, 10, YELLOW, 0)
        self.text(f"{g.hp:02} / {MAX_HP}", 155, y, RED if g.hp <= 6 else WHITE)
        self.text("解除", 280, y)
        for i in range(3):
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
            if i == 3 and g.links == 3:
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

    def panel(self, g, t):
        self.box(18, 130, 364, 62)
        if g.mode == "end":
            self.text(g.ending, 200, 140, YELLOW if g.hp else RED, True)
            self.text(g.message, 200, 162, WHITE, True)
            self.options(g, 226)
            turn_count = g.turn + int(g.command != 3)
            self.text(f"{turn_count} ターン    HP {g.hp}/{MAX_HP}", 200, 199, GRAY, True)
            return
        if g.mode == "talk":
            self.text(g.scene.hint, 32, 140, WHITE)
            self.options(g, 165)
        elif g.mode == "eat":
            hint = f"HPを {FOOD[g.cursor][1]} 回復する。"
            if g.items[g.cursor] == 0:
                hint = "使い切った。"
            elif g.hp == MAX_HP:
                hint = "HPは 満タンだ。"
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
        else:
            self.star(35, 149, 5, WHITE)
            self.text(g.message, 48, 141)
            if g.mode == "reply" and t % 1 < 0.7:
                pg.draw.polygon(self.canvas, YELLOW, [(359, 177), (369, 177), (364, 182)])
        self.status(g, 199)
        self.commands(g)

    def beam(self, b, x, y):
        # 発射口を原点として、ビームに沿った向きと垂直な向きで座標を指定
        def point(along, across):
            return (
                round(x + b.sx + b.dx * along - b.dy * across),
                round(y + b.sy + b.dy * along + b.dx * across),
            )

        if b.active:
            half = b.width / 2
            points = [point(0, -half), point(250, -half), point(250, half), point(0, half)]
            pg.draw.polygon(self.canvas, WHITE, points)
        elif b.age < b.warning:
            # 予告中はダメージなし
            pg.draw.line(self.canvas, RED, point(0, 0), point(250, 0), 1)
            if b.warning - b.age < 0.25:
                for d in (-1, 1):
                    a = d * b.width / 2
                    for pos in range(0, 245, 10):
                        pg.draw.line(self.canvas, "#990000", point(pos, a), point(pos + 4, a))

    def muzzle(self, b, x, y):
        # 木片を開いてビームを発射。発射直後に反動で少し後退する
        charge = min(1, b.age / b.warning)
        slide = 12 * max(0, 1 - b.age / 0.16) ** 2
        slide += 6 * max(0, 1 - (b.age - b.warning) / 0.13) if b.active else 0
        slide += max(0, b.age - b.warning - b.hold) * 90
        aperture = 3 + charge * 3
        if b.active:
            aperture = b.width / 2

        # 人形の足元から撃つときは、枠のすぐ上に短い発射口を置く。
        if b.sy < 0:
            left = round(x + b.sx)
            gap = round(aperture)
            for side in (-1, 1):
                self.box(left + side * (gap + 2) - 2, y - 11, 4, 8, WHITE, 0)
            if b.active:
                self.box(left - gap, y - 10, 2 * gap + 1, 10, WHITE, 0)
            elif b.age < b.warning:
                self.box(left - 1, y - 10, 3, 6, RED, 0)
            return

        def point(a, h):
            return (
                round(x + b.sx + (a - slide) * b.dx - h * b.dy),
                round(y + b.sy + (a - slide) * b.dy + h * b.dx),
            )

        def plank(a, end, lo, hi):
            pg.draw.polygon(
                self.canvas, WHITE, [point(a, lo), point(end, lo), point(end, hi), point(a, hi)]
            )

        plank(-21, -17, -6, 6)
        for side in (-1, 1):
            plank(-14, 0, side * aperture, side * (aperture + 4))
        if b.active:
            # 枠の外でも砲口から光が途切れないようにする
            length = slide + 10 / max(abs(b.dx), 0.1)
            plank(-7, length, -aperture, aperture)
            self.star(*point(-5, 0), round(aperture + 4), WHITE)
        elif b.age < b.warning:
            pg.draw.line(self.canvas, RED, point(-7, 0), point(slide + 13, 0))
            self.star(*point(-7, 0), round(2 + charge * 3), RED)

    def dodge(self, g):
        wave = g.wave
        x, y = (SIZE[0] - WIDTH) // 2, 132
        self.box(x - 3, y - 3, WIDTH + 6, HEIGHT + 6, RED if wave.cooldown > 0.62 else WHITE, 2)
        for b in wave.beams:
            self.muzzle(b, x, y)
        self.canvas.set_clip((x - 1, y - 1, WIDTH + 2, HEIGHT + 2))
        for sx, sy in wave.path:
            self.box(x + round(sx) - 1, y + round(sy) - 1, 3, 3, RED, 0)
        for b in sorted(wave.beams, key=lambda beam: beam.active):
            self.beam(b, x, y)
        for i, (tx, ty) in enumerate(wave.trail):
            self.star(round(x + tx), round(y + ty), 3 - i // 2, (10, 36 - i * 7, 160 - i * 32))
        px, py = round(x + wave.x), round(y + wave.y)
        self.star(px, py, 8, BLACK)
        self.star(px, py, 6, RED if wave.cooldown and int(wave.elapsed * 15) % 2 else BLUE)
        self.box(px - 1, py - 1, 3, 3, WHITE, 0)
        self.canvas.set_clip(None)
        self.box(x - 3, y + HEIGHT + 5, round((WIDTH + 6) * (1 - wave.elapsed / DURATION)), 2, WHITE, 0)
        self.text(PATTERNS[wave.pattern], 58, 63, GRAY, True)
        self.text(f"{DURATION - wave.elapsed:.1f} s", 342, 63, GRAY, True)
        self.status(g, 241)

    def choices(self, labels, position, y):
        for i, label in enumerate(labels):
            x = 115 + 170 * i
            if position == i:
                self.star(x - self.font.size(label)[0] // 2 - 11, y + 8, 6, BLUE)
            self.text(label, x, y, YELLOW if position == i else WHITE, True)

    def intro(self, game):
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
            self.text(SPECIAL.get(game.name, "この名前で 戦闘を始めますか？"), 200, 118, WHITE, True)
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
            help_text = f"移動キーで回避   Shift  低速   {menu} 休止"
            if g.wave.pattern == 2:
                help_text = "赤い点を 逆順に狙ってくる。"
        else:
            self.panel(g, t)
            help_text = f"左右 選択   {ok} 決定   {back} 戻る   {menu} 設定"
            if g.mode == "reply":
                help_text = f"{ok}  で回避開始     Shift  で低速移動"
        self.text(help_text, 200, 261, GRAY, True)
        return self.canvas

    def render(self, game, ctrl, t, exit_time):
        self.player = str(game.data.get("player", ""))[:6]
        self.keys = [pg.key.name(key).upper()[:4] for key in ctrl.keys[4:]]
        self.canvas.fill(BLACK)
        if ctrl.page:
            self.settings(ctrl)
        elif game.mode == "battle":
            self.draw(game.battle, t)
        else:
            self.intro(game)
        if game.error:
            self.box(0, 253, 400, 27, BLACK, 0)
            self.text("記録を保存できませんでした", 200, 256, RED, True)
        if exit_time:
            self.box(0, 251, 400, 29, BLACK, 0)
            self.text("終了します", 200, 254, WHITE, True)
            self.box(0, 275, int(400 * exit_time), 3, YELLOW, 0)
        return self.canvas

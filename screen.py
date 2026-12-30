"""ドット単位で描き、最後に main 側でウィンドウに合わせて拡大する。"""

from math import atan2, degrees, pi, sin

import pygame as pg

from attacks import FINAL_DURATION
from battle import COMMANDS, ENEMY, ENEMY_HP, FOOD, MAX_HP
from game import KANA

SIZE = (400, 320)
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
        "....#........",
        ".....##......",
        ".......##....",
        "....#....#...",
        ".....##...#..",
        ".##....#..#..",
        ".###...#..#..",
        ".##....#..#..",
        ".....##...#..",
        "....#....#...",
        ".......##....",
        ".....##......",
        "....#........",
    ),
    (
        ".......##....",
        "......#......",
        "..###.#.###..",
        ".###########.",
        "#############",
        "#############",
        "###########..",
        "###########..",
        ".############",
        ".###########.",
        "..#########..",
        "...###.###...",
        ".............",
    ),
    (
        "##.........##",
        ".##.......##.",
        "..##.....##..",
        "...##...##...",
        "....##.##....",
        ".....###.....",
        "......#......",
        ".....###.....",
        "....##.##....",
        "...##...##...",
        "..##.....##..",
        ".##.......##.",
        "##.........##",
    ),
)


class Screen:
    def __init__(self, assets):
        self.keys = ("Z", "X", "C")
        self.canvas = pg.Surface(SIZE)
        self.font = pg.font.Font(assets / "DotGothic16-Regular.ttf", 16)
        self.command_font = pg.font.Font(assets / "DotGothic16-Regular.ttf", 14)
        sheet = pg.image.load(assets / "plush.png").convert_alpha()
        self.plush = {}
        for row, animal in enumerate(("rabbit", "owl", "bear")):
            for pose in range(3):
                sprite = sheet.subsurface(32 * pose, 32 * row, 32, 32)
                if animal == "bear":
                    sprite = pg.transform.scale(sprite, (38, 38))
                self.plush[animal, pose] = sprite
        self.puppet = pg.image.load(assets / "puppet.png").convert_alpha()
        self.small = {}
        self.zoom = 0.0
        self.last_time = None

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

    def small_portrait(self, frame, row, sprite):
        # 連弾が背後を通るので、人形の外側の黒だけを透明にする。
        key = frame, row
        if key not in self.small:
            black = pg.mask.from_threshold(sprite, (0, 0, 0, 255), (1, 1, 1, 1))
            outline = black.connected_component((0, 0))
            outline.invert()
            mask = pg.Mask(sprite.get_size())
            for offset in ((0, 0), (2, 0), (-2, 0), (0, 2), (0, -2)):
                mask.draw(outline, offset)
            cutout = mask.to_surface(setsurface=sprite, unsetcolor=(0, 0, 0, 0))
            # 縮小で細い糸や目が欠けないようにしてから明暗を強める。
            small = pg.transform.smoothscale(cutout, (72, 69))
            small.fill((48, 48, 48), special_flags=pg.BLEND_RGB_SUB)
            small.blit(small.copy(), (0, 0), special_flags=pg.BLEND_RGB_ADD)
            self.small[key] = small
        return self.small[key]

    def portrait(self, g, t):
        face = g.face
        if g.mode in ("aim", "eat", "act", "check", "mercy"):
            face = 1
        elif g.mode == "dodge":
            face = 3 if g.wave.next_spawn - g.time < 0.2 else 0
        attack = g.command == 0 and g.mode == "result"
        center = 200
        if attack:
            if g.damage and g.time < 0.36:
                center += round(6 * sin(g.time * 86) * (1 - g.time / 0.36))
            elif not g.damage:
                # 斬撃の直前に避け、刃が通り過ぎるまで元の位置を空ける。
                dodge = max(0, min(1, g.time / 0.13, (0.67 - g.time) / 0.24))
                center += round(85 * sin(pi * dodge / 2))
        frame = int(t * (9 + g.phase * 2)) % 16
        row = 12 if g.wave.finale else face + 4 * min(g.phase, 2)
        sprite = self.puppet.subsurface(frame * 128, row * 122, 128, 122)
        # 十字棒を上端に固定し、回避とコマンドの切り替え時だけ拡大率を変える。
        delta = 1 if self.last_time is None else max(0, t - self.last_time) / 0.16
        self.last_time = t
        shrink = g.mode == "dodge" or (g.mode == "result" and g.result_duration - g.time <= 0.16)
        self.zoom = max(0, self.zoom - delta) if shrink else min(1, self.zoom + delta)
        if g.mode == "dodge":
            self.zoom = min(self.zoom, 0.6)
        if self.zoom == 0:
            sprite = self.small_portrait(frame, row, sprite)
        elif self.zoom < 1:
            size = (72 + round(56 * self.zoom), 69 + round(53 * self.zoom))
            sprite = pg.transform.smoothscale(sprite, size)
        self.canvas.blit(sprite, sprite.get_rect(midtop=(center, 4)))
        if g.mode != "dodge" and getattr(self, "player", ""):
            self.text(self.player, 20, 107, GRAY)
        if attack:
            age = g.time if g.damage else g.time - 0.12
            if 0 <= age < 0.23:
                reach = min(1, age / 0.08)
                tip = round(231 - 61 * reach), round(30 + 85 * reach)
                pg.draw.line(self.canvas, WHITE, (231, 30), tip, 3 if age < 0.16 else 1)
        if g.mode in ("aim", "result") and g.command == 0:
            self.text(ENEMY, 17, 42)
            self.box(17, 65, 69, 5, DARK, 0)
            self.box(17, 65, round(69 * g.enemy_hp / ENEMY_HP), 5, RED, 0)
            if attack and g.damage:
                self.text(f"-{g.damage}", 52, 76, RED, True)

    def status(self, g, y):
        self.text("HP", 21, y)
        self.box(46, y + 3, 100, 10, HP_LOST, 0)
        self.box(46, y + 3, 100 * g.hp // MAX_HP, 10, PURPLE, 0)
        self.box(46, y + 3, 100 * (g.hp - g.pending) // MAX_HP, 10, YELLOW, 0)
        self.text(f"{g.hp:02} / {MAX_HP}", 155, y, RED if g.hp <= 6 else WHITE)
        if g.mode == "dodge":
            self.text(g.wave.name, 252, y, YELLOW if g.wave.finale else WHITE)
            self.text(f"{max(0, g.wave.duration - g.wave.elapsed):.1f} s", 333, y, GRAY)

    def commands(self, g):
        for i, label in enumerate(COMMANDS):
            x, y = round(18 + i * 280 / 3), 259
            on = i == g.command
            ink = YELLOW if on else ORANGE
            self.box(x, y, 84, 31, ink, 2)
            if on:
                self.heart(x + 12, y + 15, BLUE)
            else:
                for row, pattern in enumerate(ICONS[i]):
                    for col, pixel in enumerate(pattern):
                        if pixel == "#":
                            self.canvas.set_at((x + 6 + col, y + 9 + row), ink)
            title = self.command_font.render(label, False, ink)
            top = y + 15 - title.get_height() // 2
            self.canvas.blit(title, (x + 21, top))
            self.canvas.blit(title, (x + 22, top))

    def options(self, g, y):
        stride = 354 / len(g.options)
        for i, label in enumerate(g.options):
            x = round(23 + (i + 0.5) * stride)
            color = WHITE
            if i == g.cursor:
                color = YELLOW
                self.heart(x - self.font.size(label)[0] // 2 - 12, y + 8, BLUE)
            self.text(label, x, y, color, True)

    def panel(self, g):
        self.box(18, 151, 364, 68)
        if g.mode == "end":
            self.text(g.ending, 200, 163, YELLOW if g.hp else RED, True)
            turns = g.turn + int(g.ending == "敗北")
            self.text(f"{turns} ターン    HP {g.hp}/{MAX_HP}", 200, 188, WHITE, True)
            self.options(g, 243)
            return
        if g.mode in ("act", "mercy"):
            self.text(f"* {ENEMY}", 32, 163)
            self.options(g, 189)
        elif g.mode == "check":
            self.text(f"* {ENEMY}　HP {g.enemy_hp} / {ENEMY_HP}", 32, 163)
            self.text(f"次の攻撃　{g.next_attack}", 48, 189)
        elif g.mode == "eat":
            hint = f"HP +{FOOD[g.cursor][1]}"
            if g.items[g.cursor] == 0:
                hint = "残り 0"
            elif g.hp == MAX_HP:
                hint = "HP最大"
            self.text(hint, 32, 163)
            self.options(g, 189)
        elif g.mode == "aim":
            self.text(f"中央に合わせて {self.keys[0]} で止める", 200, 161, WHITE, True)
            for half_width, color in ((155, DARK), (102, GRAY), (46, WHITE), (13, YELLOW)):
                self.box(200 - half_width, 188, half_width * 2, 14, color, 0)
            self.box(199, 188, 2, 14, BLACK, 0)
            marker = round(45 + g.marker * 310)
            self.box(marker - 3, 182, 7, 26, BLACK, 0)
            self.box(marker - 1, 182, 3, 26, BLUE, 0)
        elif g.mode == "result":
            self.text(g.result, 32, 163)
            if g.wave.finale:
                self.text(f"{g.wave.name}　{FINAL_DURATION:.0f}秒", 32, 189, YELLOW)
            else:
                self.text(f"次の攻撃　{g.wave.name}", 32, 189, GRAY)
        else:
            self.text(f"* {ENEMY}", 32, 176)
        self.status(g, 230)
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
            clip = (0, 0, 400, 296) if b.radial else (x - 7, y - 7, width + 14, height + 14)
            self.canvas.set_clip(clip)
            start, end = (-82, 334) if b.radial else (0, 230)
            pg.draw.polygon(
                self.canvas, color, [point(start, -r), point(end, -r), point(end, r), point(start, r)]
            )
            self.canvas.set_clip(None)
        elif b.age < b.warning and not b.radial:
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
        # ぬいぐるみの口を狙う方向に向け、発射と同時に少し後ろへ引く。
        charge = min(1, b.age / b.warning)
        recoil = 4 * max(0, 1 - (b.age - b.warning) / 0.14) if b.active else 0
        slide = 6 * max(0, 1 - b.age / 0.17) ** 2 + recoil
        fade = max(0, b.age - b.warning - b.hold) / 0.12
        pose = 2 if b.active else int(0.55 < charge < 1)
        sprite = self.plush[b.plush, pose]
        mouth = sprite.get_width() * 0.28
        angle = degrees(atan2(b.dx, b.dy))
        sprite = pg.transform.rotate(sprite, angle)
        if fade:
            sprite.set_alpha(round(255 * (1 - fade)))
        mx, my = x + b.sx, y + b.sy
        offset = mouth + slide + fade * 5
        center = round(mx - b.dx * offset), round(my - b.dy * offset)
        self.canvas.blit(sprite, sprite.get_rect(center=center))
        if b.active:
            ink = THREAD if b.sweep else WHITE
            # 光線の根元を口の中で絞る。
            tip = (round(mx - b.dx * (slide + 3)), round(my - b.dy * (slide + 3)))
            mx += 4 * b.dx
            my += 4 * b.dy
            r = b.radius
            pg.draw.polygon(self.canvas, ink, [
                tip, (mx - b.dy * r, my + b.dx * r), (mx + b.dy * r, my - b.dx * r),
            ])
        elif pose == 1:
            self.star(round(mx), round(my), round(3 * charge), THREAD if b.sweep else RED)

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

    def needle(self, n, x, y):
        ink = THREAD if n.blue else WHITE
        tip, cy = x + round(n.tip), y + n.y
        tail = tip - n.direction * n.length
        base = tip - n.direction * 8
        pg.draw.line(self.canvas, ink, (tail, cy), (base, cy), 4)
        pg.draw.polygon(self.canvas, ink, [(tip, cy), (base, cy - 3), (base, cy + 3)])
        eye = tail + n.direction * 4
        self.box(eye - 4, cy - 3, 9, 7, ink, 0)
        self.box(eye - 2, cy - 1, 5, 3, BLACK, 0)

    def control_bar(self, x, y, gx, gy):
        # ハートの動きに合わせて十字棒が壁を滑る。
        for slope in (-1, 1):
            dx, dy = 21 * gy + 4 * gx * slope, -21 * gx + 4 * gy * slope
            ends = (x - dx, y - dy), (x + dx, y + dy)
            pg.draw.line(self.canvas, BLACK, *ends, 5)
            pg.draw.line(self.canvas, WHITE, *ends, 3)
        self.box(x - 1, y - 1, 3, 3, BLACK, 0)

    def dodge(self, g, t):
        wave = g.wave
        w, h = wave.width, wave.height
        x, y = wave.origin
        for b in sorted(wave.beams, key=lambda beam: beam.active):
            self.beam(b, x, y, w, h)
        border = RED if wave.contact else WHITE
        if g.guarding:
            border = RED if g.since_hit < 0.1 else THREAD
        self.box(x - 3, y - 3, w + 6, h + 6, border, 2)
        for b in wave.beams:
            self.muzzle(b, x, y)
        self.portrait(g, t)
        self.canvas.set_clip((x, y, w, h))
        pulled = wave.gravity != (0, 0)
        for needle in wave.needles:
            self.needle(needle, x, y)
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
        self.status(g, 299)

    def choices(self, labels, position, y):
        for i, label in enumerate(labels):
            x = 115 + 170 * i
            if position == i:
                self.star(x - self.font.size(label)[0] // 2 - 11, y + 8, 6, BLUE)
            self.text(label, x, y, YELLOW if position == i else WHITE, True)

    def opening(self, lines, elapsed):
        y = SIZE[1] // 2 - (len(lines) - 1) * 15 - 17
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
            self.text("プレイヤーの名前", 200, 28, WHITE, True)
            self.text(game.name or "＿", 200, 53, YELLOW, True)
            for row, line in enumerate(game.grid):
                for col, letter in enumerate(line):
                    on = (game.row, game.col) == (row, col)
                    x, y = 56 + col * 32, 81 + row * 20
                    if on:
                        self.box(x - 10, y - 2, 20, 20, YELLOW, 0)
                    self.text(letter, x, y, BLACK if on else WHITE, True)
            row = len(game.grid)
            for i, label in enumerate(("英数" if game.grid == KANA else "カナ", "一字消す", "決定")):
                self.text(
                    label,
                    86 + i * 114,
                    85 + row * 20,
                    YELLOW if game.row == row and game.col == i else WHITE,
                    True,
                )
            self.text(f"上で決定欄へ   {ok} 選択   {back} 削除   {menu} 設定", 200, 275, GRAY, True)
        elif game.mode == "check":
            self.text(game.name, 200, 91, YELLOW, True)
            self.text("この名前で 戦闘を始めますか？", 200, 138, WHITE, True)
            self.choices(("はい", "いいえ"), game.cursor, 201)

    def settings(self, ctrl):
        name = {
            "pause": "メニュー",
            "keys": "キー設定",
            "buttons": "パッド設定",
            "reset": "戦闘をやり直しますか？",
        }
        self.text(name[ctrl.page], 200, 33, YELLOW, True)
        for i, label in enumerate(ctrl.rows):
            color = YELLOW if ctrl.cursor == i else WHITE
            y = 62 + 22 * i
            if ctrl.page in ("keys", "buttons") and i < 7:
                self.text(label, 96, y, color)
                if ctrl.page == "keys":
                    key = " / ".join(pg.key.name(k).upper() for k in ctrl.keys_for(i))
                else:
                    key = f"Button {ctrl.buttons[i]}"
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
        self.text(help_text, 200, 273, GRAY, True)

    def draw(self, g, t):
        self.canvas.fill(BLACK)
        if g.mode == "dodge":
            self.dodge(g, t)
        else:
            self.portrait(g, t)
            self.panel(g)
        if g.since_hit < 0.10:
            # 最初の6フレームだけ揺らし、薄い赤を引く。
            offsets = ((-2, 0), (1, 1), (-1, -1), (1, 0), (0, 1), (0, 0))
            self.canvas.scroll(*offsets[min(5, int(g.since_hit * 60))])
            red = round(24 * (1 - g.since_hit / 0.10))
            self.canvas.fill((red, 0, 0), special_flags=pg.BLEND_RGB_ADD)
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
            self.box(0, 293, 400, 27, BLACK, 0)
            self.text("記録を保存できませんでした", 200, 296, RED, True)
        if exit_time:
            self.box(0, 291, 400, 29, BLACK, 0)
            self.text("終了します", 200, 294, WHITE, True)
            self.box(0, 315, int(400 * exit_time), 3, YELLOW, 0)
        return self.canvas

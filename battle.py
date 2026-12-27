"""不気味な人形との戦闘。"""

from attacks import DURATION, STEP, Wave

MAX_HP = 20
ENEMY = "不気味な人形"
ENEMY_HP = 39
FOOD = (("あめ玉", 8), ("炭酸水", 14))
COMMANDS = ("攻撃", "行動", "道具", "解放")


PARTS = ("右腕", "左腕", "胴体")
KNOTS = (
    ("左腕", "左腕の糸が張っている"),
    ("右腕", "右腕の糸が張っている"),
    ("胴体", "結び目は背中にある"),
)


class Battle:
    def __init__(self, hard=False):
        self.hard = hard
        self.hp = MAX_HP
        self.enemy_hp = ENEMY_HP
        self.items = [1, 1]
        self.links = self.turn = 0
        self.mode = "dodge"
        self.command = 1
        self.cursor = 0
        self.time = 0
        self.wave = Wave(0, hard)
        self.pending = 0
        self.drain_time = 0
        self.damage = 0
        self.dodged = False
        self.ending = ""
        self.sounds = []
        self.result = ""
        self.face = 0

    @property
    def options(self):
        if self.mode == "untie":
            return PARTS
        if self.mode == "eat":
            return tuple(f"{name} ×{self.items[i]}" for i, (name, _) in enumerate(FOOD))
        if self.mode == "end":
            return ("もう一度", "通常へ" if self.hard else "高難度へ", "おわる")
        return COMMANDS

    @property
    def marker(self):
        seconds = 0.84 if self.hard else 1.16
        return 1 - abs((self.time / seconds) % 2 - 1)

    def switch(self, mode):
        self.mode = mode
        self.cursor = 0
        self.time = 0

    def move(self, direction):
        if self.mode == "menu":
            self.command = (self.command + direction) % len(COMMANDS)
        elif self.mode in ("untie", "eat", "end"):
            self.cursor = (self.cursor + direction) % len(self.options)
        else:
            return
        self.sounds.append("move")

    def back(self):
        if self.mode in ("untie", "eat", "aim"):
            self.switch("menu")
            self.sounds.append("move")

    def show_result(self, text, face=0):
        self.result = text
        self.face = face
        self.wave = Wave(self.turn, self.hard)
        self.switch("result")

    def finish(self, result, face):
        self.ending = result
        self.hp -= self.pending
        self.pending = 0
        self.face = face
        self.switch("end")
        self.sounds.append("lose" if self.hp == 0 else "chime")

    def choose_command(self):
        if self.command == 0:
            self.switch("aim")
        elif self.command == 1:
            if self.links < len(KNOTS):
                self.switch("untie")
            else:
                self.command = 3
        elif self.command == 2:
            self.switch("eat")
        elif self.links < len(KNOTS):
            self.sounds.append("no")
            self.command = 1
        else:
            self.finish("解放", 2)

    def untie(self):
        part = PARTS[self.cursor]
        if part == KNOTS[self.links][0]:
            self.links += 1
            self.sounds.append("chime")
            self.show_result(f"{part}の糸を解除", 2)
        else:
            self.show_result("解除失敗", 1)

    def attack(self):
        # 初撃は糸を引いてかわす
        if not self.dodged:
            self.dodged = True
            self.damage = 0
            self.show_result("攻撃をかわされた", 1)
            return
        accuracy = 1 - abs(2 * self.marker - 1)
        self.damage = 4 + round(11 * accuracy)
        self.enemy_hp = max(0, self.enemy_hp - self.damage)
        self.sounds.append("hit")
        if self.enemy_hp == 0:
            self.finish("勝利", 3)
            return
        self.show_result(f"{ENEMY}に {self.damage} ダメージ", 3)

    def eat(self):
        name, amount = FOOD[self.cursor]
        if not self.items[self.cursor] or self.hp == MAX_HP:
            self.sounds.append("no")
            return
        self.items[self.cursor] -= 1
        gained = min(amount, MAX_HP - self.hp)
        self.hp += gained
        self.show_result(f"{name}　HP +{gained}", 1)

    def confirm(self):
        if self.mode == "dodge":
            return
        self.sounds.append("select")
        if self.mode == "menu":
            self.choose_command()
        elif self.mode == "untie":
            self.untie()
        elif self.mode == "eat":
            self.eat()
        elif self.mode == "aim":
            self.attack()
        elif self.mode == "result":
            self.switch("dodge")
        elif self.mode == "end":
            self.switch(("retry", "restart", "quit")[self.cursor])

    def step(self, dx=0, dy=0, slow=False):
        self.time += STEP
        if self.pending and self.mode != "end":
            self.drain_time += STEP
            if self.drain_time >= 0.38:
                self.pending -= 1
                self.hp -= 1
                self.drain_time = 0
        if self.mode != "dodge":
            return
        hit = self.wave.step(dx, dy, slow)
        self.sounds.extend(self.wave.sounds)
        self.wave.sounds.clear()
        if hit:
            if self.wave.contact == 1:
                self.hp -= 1
                self.sounds.append("hurt")
            else:
                if not self.pending:
                    self.drain_time = 0
                self.pending += 1
            if self.hp <= self.pending:
                self.hp = self.pending = 0
                self.finish("敗北", 1)
                return
        if self.wave.elapsed >= DURATION:
            self.turn += 1
            self.switch("menu")
            self.face = 2 if self.links == len(KNOTS) else 0
            self.command = 3 if self.links == len(KNOTS) else 1

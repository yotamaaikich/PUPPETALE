"""不気味な人形との戦闘。"""

from attacks import STEP, Wave

MAX_HP = 20
ENEMY = "不気味な人形"
ENEMY_HP = 80
FOOD = (("あめ玉", 8), ("炭酸水", 14))
COMMANDS = ("攻撃", "行動", "道具", "解放")


PARTS = ("左腕", "右腕", "胴体")


class Battle:
    def __init__(self):
        self.hp = MAX_HP
        self.enemy_hp = ENEMY_HP
        self.items = [1, 1]
        self.links = self.turn = 0
        self.mode = "dodge"
        self.command = 1
        self.cursor = 0
        self.time = 0
        self.wave = Wave(0)
        self.pending = 0
        self.drain_time = 0
        self.damage = 0
        self.dodged = False
        self.ending = ""
        self.sounds = []
        self.result = ""
        self.face = 0

    @property
    def phase(self):
        # 糸をほどいても、人形を傷つけても、操り手がハートを狙うようになる。
        damage = ENEMY_HP - self.enemy_hp
        return min(3, max(self.links, damage // 20))

    @property
    def options(self):
        if self.mode == "eat":
            return tuple(f"{name} ×{self.items[i]}" for i, (name, _) in enumerate(FOOD))
        if self.mode == "end":
            return ("もう一度", "おわる")
        return COMMANDS

    @property
    def marker(self):
        seconds = 1.16 - 0.1 * self.phase
        return 1 - abs((self.time / seconds) % 2 - 1)

    def switch(self, mode):
        self.mode = mode
        self.cursor = 0
        self.time = 0

    def move(self, direction):
        if self.mode == "menu":
            self.command = (self.command + direction) % len(COMMANDS)
        elif self.mode in ("eat", "end"):
            self.cursor = (self.cursor + direction) % len(self.options)
        else:
            return
        self.sounds.append("move")

    def back(self):
        if self.mode in ("untie", "eat", "aim", "release"):
            self.switch("menu")
            self.sounds.append("move")

    def show_result(self, text, face=0):
        self.result = text
        self.face = face
        self.wave = Wave(self.turn, self.phase, finale=self.enemy_hp == 0)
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
            if self.links < len(PARTS):
                self.switch("untie")
            else:
                self.command = 3
        elif self.command == 2:
            self.switch("eat")
        elif self.links < len(PARTS):
            self.sounds.append("no")
            self.command = 1
        else:
            self.switch("release")

    def attack(self):
        # 初撃は糸を引いてかわす
        if not self.dodged:
            self.dodged = True
            self.damage = 0
            self.show_result("攻撃をかわされた", 1)
            return
        accuracy = 1 - abs(2 * self.marker - 1)
        self.damage = 4 + round(11 * accuracy)
        previous = self.phase
        self.damage = min(self.enemy_hp, self.damage)
        self.enemy_hp -= self.damage
        self.sounds.append("hit")
        if self.enemy_hp == 0:
            self.show_result("人形から糸が外れた", 2)
        elif self.phase > previous:
            self.show_result(("左腕が下がった", "右腕が下がった", "糸が張りつめた")[self.phase - 1], 3)
        else:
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
        elif self.mode in ("untie", "release"):
            self.wave = Wave(
                self.turn, self.phase, untie=self.mode == "untie", finale=self.mode == "release"
            )
            self.switch("dodge")
        elif self.mode == "eat":
            self.eat()
        elif self.mode == "aim":
            self.attack()
        elif self.mode == "result":
            self.switch("dodge")
        elif self.mode == "end":
            self.switch(("retry", "quit")[self.cursor])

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
        if round(self.wave.elapsed / STEP) >= round(self.wave.duration / STEP):
            self.turn += 1
            if self.wave.finale:
                self.finish("勝利" if self.enemy_hp == 0 else "解放", 2)
                return
            self.result = ""
            if self.wave.knots:
                part = PARTS[self.links]
                if self.wave.collected == len(self.wave.knots):
                    self.links += 1
                    self.result = f"{part}の糸がほどけた"
                    self.sounds.append("chime")
                else:
                    self.result = f"{part}の糸はほどけなかった"
                    self.sounds.append("no")
            self.switch("menu")
            self.face = 2 if self.links == len(PARTS) else 0
            self.command = 3 if self.links == len(PARTS) else 1

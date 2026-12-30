"""不気味な人形との戦闘。"""

from attacks import STEP, Wave

MAX_HP = 20
ENEMY = "不気味な人形"
ENEMY_HP = 96
ATTACKS = ("先制", "交差", "糸キリ", "連弾", "糸車", "巻き戻し", "青い糸", "大口径", "縫い針")
FOOD = (("あめ玉", 8), ("炭酸水", 14))
COMMANDS = ("たたかう", "こうどう", "アイテム", "みのがす")
COMMAND_MODES = ("aim", "act", "eat", "mercy")


class Battle:
    def __init__(self):
        self.hp = MAX_HP
        self.enemy_hp = ENEMY_HP
        self.items = [1, 1]
        self.turn = 0
        self.mode = "dodge"
        self.command = 0
        self.cursor = 0
        self.time = 0
        self.wave = Wave("先制")
        self.pending = 0
        self.guarding = False
        self.guard_hits = 0
        self.drain_time = 0
        self.since_hit = 1.0
        self.damage = 0
        self.dodged = False
        self.ending = ""
        self.sounds = []
        self.result = ""
        self.face = 0

    @property
    def phase(self):
        return min(3, (ENEMY_HP - self.enemy_hp) * 4 // ENEMY_HP)

    @property
    def options(self):
        if self.mode == "act":
            return ("しらべる", "ぼうぎょ")
        if self.mode == "mercy":
            return ("みのがす", "もどる")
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
        elif self.mode in ("act", "eat", "mercy", "end"):
            self.cursor = (self.cursor + direction) % len(self.options)
        else:
            return
        self.sounds.append("move")

    def back(self):
        if self.mode == "check":
            self.switch("act")
            self.sounds.append("move")
        elif self.mode in COMMAND_MODES:
            self.switch("menu")
            self.sounds.append("move")

    @property
    def next_attack(self):
        # 長引いたら連弾以降の攻撃を繰り返す。
        index = self.turn
        if index >= len(ATTACKS):
            index = 3 + (index - 3) % (len(ATTACKS) - 3)
        return ATTACKS[index] if self.enemy_hp else "最後の糸"

    @property
    def result_duration(self):
        if self.wave.finale:
            return 1.5
        if self.command == 0 and self.damage == 0:
            return 1.0
        return 0.8

    def show_result(self, text, face=0):
        self.result = text
        self.face = face
        self.wave = Wave(self.next_attack, self.phase)
        self.switch("result")

    def finish(self, result, face):
        self.ending = result
        self.hp -= self.pending
        self.pending = 0
        self.face = face
        self.switch("end")
        self.sounds.append("lose" if self.hp == 0 else "chime")

    def attack(self):
        # 初撃だけはかわす
        if not self.dodged:
            self.dodged = True
            self.damage = 0
            self.show_result("人形が攻撃をかわした", 1)
            return
        accuracy = 1 - abs(2 * self.marker - 1)
        self.damage = 4 + round(11 * accuracy)
        self.damage = min(self.enemy_hp, self.damage)
        self.enemy_hp -= self.damage
        self.sounds.append("hit")
        if not self.enemy_hp:
            self.show_result("人形の動きが止まった", 2)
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
            self.switch(COMMAND_MODES[self.command])
        elif self.mode == "act":
            if self.cursor == 0:
                self.switch("check")
            else:
                self.guarding = True
                self.guard_hits = 0
                self.show_result("ぼうぎょ　ダメージ半減")
        elif self.mode == "check":
            self.switch("act")
        elif self.mode == "mercy":
            if self.cursor:
                self.switch("menu")
            else:
                self.show_result("人形は攻撃をやめない")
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
        self.since_hit += STEP
        if self.pending and self.mode != "end":
            self.drain_time += STEP
            if self.drain_time >= 0.38:
                self.pending -= 1
                self.hp -= 1
                self.drain_time = 0
        if self.mode == "result" and round(self.time / STEP) >= round(self.result_duration / STEP):
            self.switch("dodge")
            return
        if self.mode != "dodge":
            return
        hit = self.wave.step(dx, dy, slow)
        self.sounds.extend(self.wave.sounds)
        self.wave.sounds.clear()
        if hit and self.guarding:
            # 連続ダメージも含め、1、3、5…回目を防ぐ。
            self.guard_hits += 1
            if self.guard_hits == 1:
                self.sounds.append("chime")
            hit = self.guard_hits % 2 == 0
        if hit:
            if self.wave.contact == 1:
                self.hp -= 1
                self.sounds.append("hurt")
                if self.since_hit >= 0.40:
                    self.since_hit = 0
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
            self.guarding = False
            if self.wave.finale:
                self.finish("勝利", 2)
                return
            self.result = ""
            self.switch("menu")
            self.face = self.command = 0

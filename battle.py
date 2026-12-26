"""糸遣いとの一戦。入力と状態の更新を描画から分けている。"""

from dataclasses import dataclass

from attacks import DURATION, STEP, Wave

MAX_HP = 20
ENEMY_HP = 39
FOOD = (("あめ玉", 8), ("炭酸水", 14))
COMMANDS = ("攻撃", "行動", "道具", "解放")


@dataclass(frozen=True)
class Scene:
    speech: str
    hint: str
    choices: tuple[str, str, str]
    correct: int
    replies: tuple[str, str, str]


ACTIONS = (
    Scene(
        "動ける？",
        "左腕の糸だけが 張っている。",
        ("右腕", "左腕", "胴体"),
        1,
        ("そっち？", "あ、軽い。", "そこじゃない。"),
    ),
    Scene(
        "次は？",
        "右腕の糸が きしむ。",
        ("右腕", "左腕", "胴体"),
        0,
        ("あとひとつ。", "もう外れた。", "まだ早い。"),
    ),
    Scene(
        "落ちるよ。",
        "最後の結び目は 背中にある。",
        ("右腕", "左腕", "胴体"),
        2,
        ("ほら、空っぽ。", "もうないよ。", "……。"),
    ),
)


class Battle:
    def __init__(self, hard=False):
        self.hard = hard
        self.hp = MAX_HP
        self.enemy_hp = ENEMY_HP
        self.items = [1, 1]
        self.links = self.turn = 0
        self.mode = "menu"
        self.command = 1
        self.cursor = 0
        self.time = 0
        self.wave = None
        self.damage = 0
        self.dodged = False
        self.ending = ""
        self.sounds = []
        self.message = "糸遣いが 現れた。\n十字棒が ゆっくりと傾く。"
        self.speech = "じゃ、倍速で。" if hard else "よけてみて。"
        self.face = 0

    @property
    def scene(self):
        return ACTIONS[min(2, self.links)]

    @property
    def options(self):
        if self.mode == "talk":
            return self.scene.choices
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
        elif self.mode in ("talk", "eat", "end"):
            self.cursor = (self.cursor + direction) % len(self.options)
        else:
            return
        self.sounds.append("move")

    def back(self):
        if self.mode in ("talk", "eat", "aim"):
            self.switch("menu")
            self.sounds.append("move")

    def respond(self, speech, message, face=0):
        self.speech, self.message, self.face = speech, message, face
        self.switch("reply")

    def finish(self, result, speech, last_line, face):
        self.ending = result
        self.speech = speech
        self.message = last_line
        self.face = face
        self.switch("end")
        self.sounds.append("lose" if self.hp == 0 else "chime")

    def choose_command(self):
        if self.command == 0:
            self.switch("aim")
        elif self.command == 1:
            if self.links < 3:
                self.switch("talk")
            else:
                self.speech = "離して。"
                self.message = "「解放」で 人形を下ろせる。"
                self.command = 3
        elif self.command == 2:
            self.switch("eat")
        elif self.links < 3:
            self.speech = "まだ。"
            self.message = f"「行動」で 結び目をほどこう。\n残り {3 - self.links}か所。"
            self.command = 1
        else:
            self.finish("解放", "……ありがと。", "人形が 自分の足で立った。", 2)

    def answer(self):
        scene = self.scene
        speech = scene.replies[self.cursor]
        if self.cursor == scene.correct:
            self.links += 1
            self.sounds.append("chime")
            message = "結び目をひとつ ほどいた。" if self.links < 3 else "最後の結び目を ほどいた。"
            self.respond(speech, message + "\n赤い線から離れて ビームをよけろ。", 2)
        else:
            self.respond(speech, "糸がうまく ほどけない。\n赤い線から離れて ビームをよけろ。", 1)

    def attack(self):
        # 初撃は糸を引いてかわす
        if not self.dodged:
            self.dodged = True
            self.damage = 0
            self.respond(
                "おっと。",
                "ボタンを押す 一瞬前に、\n糸がぴんと張った。 かすりもしない。",
                1,
            )
            return
        accuracy = 1 - abs(2 * self.marker - 1)
        self.damage = 4 + round(11 * accuracy)
        self.enemy_hp = max(0, self.enemy_hp - self.damage)
        self.sounds.append("hit")
        if self.enemy_hp == 0:
            self.finish("勝利", "まいった。", "糸遣いを倒した。", 3)
            return
        self.respond(
            "浅いよ。" if self.damage < 13 else "……っ！",
            f"糸遣いに {self.damage} のダメージ！\n十字棒が 大きくしなった。",
            3,
        )

    def eat(self):
        name, amount = FOOD[self.cursor]
        if not self.items[self.cursor] or self.hp == MAX_HP:
            self.sounds.append("no")
            return
        self.items[self.cursor] -= 1
        gained = min(amount, MAX_HP - self.hp)
        self.hp += gained
        self.respond("俺の分は？", f"{name}で HPが {gained} 回復した。\n糸遣いが こちらを見ている。", 1)

    def confirm(self):
        if self.mode == "dodge":
            return
        self.sounds.append("select")
        if self.mode == "menu":
            self.choose_command()
        elif self.mode == "talk":
            self.answer()
        elif self.mode == "eat":
            self.eat()
        elif self.mode == "aim":
            self.attack()
        elif self.mode == "reply":
            self.wave = Wave(self.turn, self.hard)
            self.switch("dodge")
        elif self.mode == "end":
            self.switch(("retry", "restart", "quit")[self.cursor])

    def step(self, dx=0, dy=0, slow=False):
        self.time += STEP
        if self.mode in ("talk", "reply", "end"):
            speech = self.scene.speech if self.mode == "talk" else self.speech
            letters = int(self.time * 29)
            if letters < len(speech) and letters % 2 and letters > int((self.time - STEP) * 29):
                self.sounds.append("voice")
        if self.mode != "dodge":
            return
        hit = self.wave.step(dx, dy, slow)
        self.sounds.extend(self.wave.sounds)
        self.wave.sounds.clear()
        if hit:
            self.hp = max(0, self.hp - (3 if self.hard else 2))
            self.sounds.append("hurt")
            if self.hp == 0:
                self.finish("敗北", "もう一回？", "HPが 0 になった。", 1)
                return
        if self.wave.elapsed >= DURATION:
            self.turn += 1
            self.switch("menu")
            self.face = 0
            self.command = 1
            if self.links == 3:
                self.command = 3
                self.speech = "離して。"
                self.message = "すべての結び目が ほどけた。\n「解放」で 人形を下ろせる。"
                self.face = 2
            elif self.hp <= 6 and any(self.items):
                self.speech = "顔、真っ青。"
                self.message = "「道具」で 体力を回復できる。"
            else:
                self.message = self.scene.hint
                self.speech = self.scene.speech

"""前のセーブと戦う場面。入力と状態の更新を描画から分けている。"""

from dataclasses import dataclass

from attacks import DURATION, STEP, Wave

MAX_HP = 20
ENEMY_HP = 39
FOOD = (("あめ玉", 8), ("炭酸水", 14))
COMMANDS = ("攻撃", "対話", "道具", "残す")


@dataclass(frozen=True)
class Scene:
    speech: str
    hint: str
    choices: tuple[str, str, str]
    correct: int
    replies: tuple[str, str, str]


STORY = (
    Scene(
        "この先、\n覚えてる？",
        "こいつは 同じ道を歩いたらしい。",
        ("道を尋ねる", "足跡を重ねる", "先に進む"),
        1,
        ("忘れたの？", "歩幅まで\nいっしょだ。", "また置いて\nいくんだ。"),
    ),
    Scene(
        "俺さ、何て\n名前だっけ。",
        "最初に入力した 名前を思い出す。",
        ("名を呼ぶ", "番号を読む", "黙る"),
        0,
        ("そうだ。\n俺の名前だ。", "番号じゃ\nないって。", "忘れたふり？"),
    ),
    Scene(
        "セーブ欄は\nひとつだよ。",
        "写真の裏に まだ余白がある。",
        ("譲る", "取り返す", "二人で写る"),
        2,
        ("君はどう\nするのさ。", "まだやる？", "…そっち、\nちょい詰めて。"),
    ),
)

HARD_STORY = (
    Scene(
        "まだ消せると\n思ってる？",
        "名札の裏に 薄い筆圧が残っている。",
        ("消しゴム", "破る", "なぞる"),
        2,
        ("跡は残る。", "二枚になる。", "汚い字だな。\n俺たちの。"),
    ),
    Scene(
        "君の番だ。",
        "マイクに 昔の自分の声が入っている。",
        ("叫ぶ", "声を合わせる", "録音を消す"),
        1,
        ("うるさいよ。", "ひとりに\n聞こえる。", "もう一回。"),
    ),
    Scene(
        "で、どうやって\n帰るの？",
        "鏡の向こうで 手を差し出している。",
        ("手を取る", "ドアを探す", "背を向ける"),
        0,
        ("…離すなよ。", "壁だよ。", "おいって。"),
    ),
)


class Battle:
    def __init__(self, name, kept, hard=False, memory=""):
        self.name = name
        self.kept = kept
        self.hard = hard
        self.story = HARD_STORY if hard else STORY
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
        self.message = f"名札に「{name}」とある。\n前のセーブの 自分だ。"
        self.speech = memory or ("手加減なし。\nだよね？" if hard else "遅いよ。\n俺、何回目？")
        self.face = 0

    @property
    def scene(self):
        return self.story[min(2, self.links)]

    @property
    def options(self):
        if self.mode == "talk":
            return self.scene.choices
        if self.mode == "eat":
            return tuple(f"{name} ×{self.items[i]}" for i, (name, _) in enumerate(FOOD))
        if self.mode == "end":
            return ("やり直す", "名前から", "おわる")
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
                self.speech = "準備できた？"
                self.message = "あとは「残す」を選ぶだけだ。"
                self.command = 3
        elif self.command == 2:
            self.switch("eat")
        elif self.links < 3:
            self.speech = "俺のこと、\n覚えてる？"
            self.message = f"「対話」で あと{3 - self.links}つ思い出せば、\nこの記録を 残せる。"
            self.command = 1
        elif all(self.kept) and not self.dodged:
            self.finish("集合写真", "もうちょい\n寄って！", "一枚の写真に 街のみんなが写った。", 2)
        else:
            self.finish("二重写し", "撮り直す？", "ふたりの輪郭が 少しだけ欠けている。", 2)

    def answer(self):
        scene = self.scene
        speech = scene.replies[self.cursor]
        if self.cursor == scene.correct:
            self.links += 1
            self.sounds.append("chime")
            message = "同じことを 思い出した。"
            if self.links == 2 and not self.hard:
                message = f"「{self.name}」と呼ぶと 振り向いた。"
            if self.links == 3:
                message = "最後の記憶が つながった。"
            self.respond(speech, message + "\n星を動かして 白い弾をよけろ。", 2)
        else:
            self.respond(speech, "記憶が 食い違っている。\n星を動かして 白い弾をよけろ。", 1)

    def attack(self):
        # 同じ操作をしたことのある相手には、最初の一撃を読まれる
        if not self.dodged:
            self.dodged = True
            self.damage = 0
            self.respond(
                "あ、それ。\n俺もやった。",
                "ボタンを押す 一瞬前に、\n糸がぴんと張った。 かすりもしない。",
                1,
            )
            return
        accuracy = 1 - abs(2 * self.marker - 1)
        self.damage = 4 + round(11 * accuracy)
        self.enemy_hp = max(0, self.enemy_hp - self.damage)
        self.sounds.append("hit")
        if self.enemy_hp == 0:
            if not any(self.kept):
                self.finish("空き容量", "これで、\n軽くなった？", "街は消えた。 保存するものはない。", 3)
            else:
                self.finish("上書き", "次は君だよ。", "次のロードで 君もこの街に落ちる。", 1)
            return
        self.respond(
            "まだ映るよ。" if self.damage < 13 else "…やるね。",
            f"記録に {self.damage} のダメージ！\n輪郭が 少しずれた。",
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
        self.respond("俺の分は？", f"{name}で HPが {gained} 回復した。\n同じ味を 覚えているらしい。", 1)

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
        if self.wave.step(dx, dy, slow):
            self.hp = max(0, self.hp - (3 if self.hard else 2))
            self.sounds.append("hurt")
            if self.hp == 0:
                self.finish(
                    "ロード待ち", "また明日。\n…あ、今か。", "最後に残した 記録まで戻される。", 1
                )
                return
        if self.wave.elapsed >= DURATION:
            self.turn += 1
            self.switch("menu")
            self.face = 0
            self.command = 1
            if self.links == 3:
                self.command = 3
                self.speech = "撮るよ。"
                self.message = "ふたりとも フレームに入った。\n「残す」で 戦いを終えられる。"
                self.face = 2
            elif self.hp <= 6 and any(self.items):
                self.speech = "顔、真っ青。"
                self.message = "「道具」で 体力を回復できる。"
            else:
                self.message = self.scene.hint
                self.speech = self.scene.speech

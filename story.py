"""上書きされる進行状況と、やり直しても残る記憶を別々に持つ。"""

import json
import os
from pathlib import Path

from battle import Battle

KANA = (
    "アイウエオカキクケコ",
    "サシスセソタチツテト",
    "ナニヌネノハヒフヘホ",
    "マミムメモヤユヨワヲ",
    "ラリルレロンーッャュ",
    "ガギグゲゴザジズゼゾ",
    "ダヂヅデドバビブベボ",
    "パピプペポョァィゥォ",
)
LATIN = ("ABCDEFGHIJ", "KLMNOPQRST", "UVWXYZ0123", "456789!?-_")
PAGES = (
    (
        "上書きのあとで",
        "ロードするたびに、選ばなかった\n一日が どこかに残る。\n\nその一日が積み重なって、\n小さな街になった。",
        (),
    ),
    (
        "店じまい",
        "「その写真、まだ持ってたのか」\n\n通学路の駄菓子屋。\n写真の中でだけ、店は開いている。",
        ("写真を残す", "消して進む"),
    ),
    (
        "帰り道",
        "「明日も ここで待ってる」\n\n留守電の声には 聞き覚えがある。\n日付は もう来ないはずの昨日だ。",
        ("声を残す", "消して進む"),
    ),
    (
        "残り１件",
        "この街から 持ち出せる記録はひとつ。\n\n出口には 糸でつられた木の人形。\n右に動くと、そいつも右に動いた。",
        (),
    ),
)
SPECIAL = {
    "ゼロ": "弾幕が激しくなる。 それでも？",
    "ZERO": "弾幕が激しくなる。 それでも？",
    "リセット": "その名前、消したはずだよ。",
    "キミ": "じゃあ、俺はだれ？",
    "SAVE": "それは、俺の仕事だよ。",
}


def save_path():
    root = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
    return root / "AfterSave" / "save.json"


def load(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


class Story:
    def __init__(self, path):
        self.path = path
        self.data = load(path)
        self.error = False
        self.name = ""
        self.kept = []
        self.grid = KANA
        self.row = self.col = self.cursor = self.page = 0
        self.sounds = []
        self.battle = None
        self.elapsed = 0
        self.mode = "name"
        slot = self.data.get("slot")
        if (
            isinstance(slot, dict)
            and isinstance(slot.get("name"), str)
            and slot["name"]
            and type(slot.get("page")) is int
            and slot["page"] in range(len(PAGES) + 1)
            and isinstance(slot.get("kept"), list)
            and all(type(i) is bool for i in slot["kept"])
            and len(slot["kept"]) == sum(bool(p[2]) for p in PAGES[: slot["page"]])
        ):
            self.mode = "resume"

    def save(self):
        try:
            self.path.parent.mkdir(exist_ok=True, parents=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self.path)
            self.error = False
        except OSError:
            self.error = True

    def checkpoint(self):
        self.data["slot"] = {"name": self.name, "page": self.page, "kept": self.kept.copy()}
        self.save()

    def reset(self):
        self.data.pop("slot", None)
        self.name = ""
        self.kept = []
        self.row = self.col = self.page = self.cursor = 0
        self.battle = None
        self.mode = "name"
        self.elapsed = 0
        self.save()

    def enter_battle(self):
        last = self.data.get("last", "")
        times = self.data.get("visits", 0)
        if not isinstance(times, int) or times < 0:
            times = 0
        speech = ""
        if times:
            speech = f"これで{min(times + 1, 999)}回。\n数えてたよ。"
            if last in ("空き容量", "上書き"):
                speech = "俺を消したの、\n覚えてる？"
            elif last == "集合写真":
                speech = "あの写真、\nまだ持ってる？"
            elif last == "ロード待ち":
                speech = "さっきと同じ\n避け方する？"
            elif last == "二重写し":
                speech = "撮り直しに\n来たんだ。"
            elif self.data.get("cut"):
                speech = "今度も、まず\n攻撃する？"
        self.data["visits"] = times + 1
        self.mode = "battle"
        self.battle = Battle(self.name, self.kept, self.name in ("ゼロ", "ZERO"), speech)
        self.checkpoint()

    def move(self, dx, dy):
        if self.mode == "battle":
            self.battle.move(dx or dy)
            return
        if self.mode == "name":
            if dy:
                self.row = (self.row + dy) % (len(self.grid) + 1)
            self.col = (self.col + dx) % (3 if self.row == len(self.grid) else len(self.grid[self.row]))
        elif self.mode in ("resume", "reset", "check") or (self.mode == "page" and PAGES[self.page][2]):
            self.cursor = 1 - self.cursor
        self.sounds.append("move")

    def back(self):
        if self.mode == "battle":
            if self.battle.mode in ("reply", "end"):
                self.battle.time = max(self.battle.time, 1)
            else:
                self.battle.back()
        elif self.mode == "name":
            self.name = self.name[:-1]
        elif self.mode == "check":
            self.mode = "name"
        elif self.mode == "reset":
            self.mode, self.cursor = "resume", 0
        elif self.mode == "page":
            self.elapsed = 100

    def name_key(self):
        if self.row != len(self.grid):
            if len(self.name) < 6:
                self.name += self.grid[self.row][self.col]
            if len(self.name) == 6:
                self.row, self.col = len(self.grid), 2
        elif self.col == 0:
            self.grid = LATIN if self.grid == KANA else KANA
            self.row = self.col = 0
        elif self.col == 1:
            self.name = self.name[:-1]
        elif self.name:
            self.mode = "check"
            self.cursor = 0
        else:
            self.sounds.append("no")

    def confirm(self):
        if self.mode == "battle":
            b = self.battle
            first = not b.dodged
            b.confirm()
            if b.mode == "quit":
                self.mode = "quit"
            elif b.mode == "restart":
                self.reset()
            elif b.mode == "retry":
                self.enter_battle()
            elif first and b.dodged:
                self.data["cut"] = True
                self.save()
            self.record_end()
            return
        self.sounds.append("select")
        if self.mode == "resume":
            if self.cursor:
                self.mode = "reset"
                self.cursor = 0
                return
            slot = self.data["slot"]
            self.name, self.kept, self.page = slot["name"][:6], slot["kept"].copy(), slot["page"]
            if self.page == len(PAGES):
                self.enter_battle()
            else:
                self.mode = "page"
                self.elapsed = 0
        elif self.mode == "reset":
            if self.cursor:
                self.reset()
            else:
                self.mode = "resume"
                self.cursor = 0
        elif self.mode == "name":
            self.name_key()
        elif self.mode == "check":
            if self.cursor:
                self.mode = "name"
            else:
                self.mode = "page"
                self.elapsed = 0
                self.checkpoint()
        elif self.mode == "page":
            _, content, choices = PAGES[self.page]
            if self.elapsed * 36 < len(content):
                self.elapsed = 100
                return
            if choices:
                self.kept.append(self.cursor == 0)
            self.page += 1
            self.cursor = 0
            self.elapsed = 0
            if self.page == len(PAGES):
                self.enter_battle()
            else:
                self.checkpoint()

    def record_end(self):
        if self.battle and self.battle.mode == "end" and self.data.get("last") != self.battle.ending:
            self.data["last"] = self.battle.ending
            self.save()

    def step(self, dx, dy, slow):
        if self.mode == "battle":
            self.battle.step(dx, dy, slow)
            self.record_end()
        else:
            self.elapsed += 1 / 120

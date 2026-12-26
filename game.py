"""戦闘の開始・再戦とオプションの保存。"""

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
SPECIAL = {
    "ゼロ": "高難度で始めますか？",
    "ZERO": "高難度で始めますか？",
    "イト": "糸遣いと同じ名前で始めますか？",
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


class Game:
    def __init__(self, path):
        self.path = path
        self.data = load(path)
        self.error = False
        self.name = ""
        self.grid = KANA
        self.row = self.col = self.cursor = 0
        self.sounds = []
        self.mode = "battle"
        self.battle = Battle(bool(self.data.get("hard", False)))

    def save(self):
        try:
            self.path.parent.mkdir(exist_ok=True, parents=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self.path)
            self.error = False
        except OSError:
            self.error = True

    def reset(self, hard=None):
        if hard is None:
            hard = self.battle.hard
        self.data["hard"] = hard
        self.mode = "battle"
        self.battle = Battle(hard)
        self.save()

    def edit_name(self):
        self.name = ""
        self.grid = KANA
        self.row = self.col = self.cursor = 0
        self.mode = "name"

    def move(self, dx, dy):
        if self.mode == "battle":
            self.battle.move(dx or dy)
            return
        if self.mode == "name":
            if dy:
                self.row = (self.row + dy) % (len(self.grid) + 1)
            self.col = (self.col + dx) % (3 if self.row == len(self.grid) else len(self.grid[self.row]))
        elif self.mode == "check":
            self.cursor = 1 - self.cursor
        self.sounds.append("move")

    def back(self):
        if self.mode == "battle":
            if self.battle.mode in ("reply", "end"):
                self.battle.time = max(self.battle.time, 1)
            else:
                self.battle.back()
        elif self.mode == "name":
            if self.name:
                self.name = self.name[:-1]
            else:
                self.mode = "battle"
        elif self.mode == "check":
            self.mode = "name"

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
            self.battle.confirm()
            if self.battle.mode == "quit":
                self.mode = "quit"
            elif self.battle.mode == "restart":
                self.reset(not self.battle.hard)
            elif self.battle.mode == "retry":
                self.reset()
        elif self.mode == "name":
            self.sounds.append("select")
            self.name_key()
        elif self.mode == "check":
            if self.cursor:
                self.mode = "name"
            else:
                self.data["player"] = self.name
                self.reset(self.name in ("ゼロ", "ZERO"))

    def step(self, dx, dy, slow):
        if self.mode == "battle":
            self.battle.step(dx, dy, slow)

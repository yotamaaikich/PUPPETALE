"""戦闘の開始・再戦とオプションの保存。"""

import json
import os
from pathlib import Path

from attacks import STEP
from battle import Battle

# 戦闘前の台詞（UNDERTALE）。各行の表示開始は秒単位。
OPENINGS = (
    (
        (0.0, "it's a beautiful day outside."),
        (1.8, "birds are singing, flowers are blooming..."),
        (4.1, "on days like these, kids like you..."),
        (6.8, "Should be burning in hell."),
    ),
    (
        (0.0, "anyway, as i was saying, it's a nice day out."),
        (2.7, "why not relax and take a load off?"),
    ),
    (
        (0.0, "ready?"),
        (1.1, "here we go."),
    ),
)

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
        self.mode = "opening"
        self.opening_index = 0
        self.opening_time = 0.0
        self.battle = Battle(bool(self.data.get("hard", False)))

    @property
    def opening(self):
        return OPENINGS[self.opening_index]

    @property
    def opening_end(self):
        return self.opening[-1][0] + 2.2

    def save(self):
        try:
            self.path.parent.mkdir(exist_ok=True, parents=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self.path)
            self.error = False
        except OSError:
            self.error = True

    def reset(self, hard=None, *, opening_index=0):
        if hard is None:
            hard = self.battle.hard
        self.data["hard"] = hard
        self.mode = "opening"
        self.opening_index = opening_index
        self.opening_time = 0.0
        self.battle = Battle(hard)
        self.save()

    def retry(self):
        index = 0
        # 初回は最初の弾幕を切り抜けた場合にだけ次の台詞に進む。
        if self.battle.ending == "敗北" and (self.battle.turn > 0 or self.opening_index > 0):
            index = min(self.opening_index + 1, len(OPENINGS) - 1)
        self.reset(opening_index=index)

    def edit_name(self):
        self.name = ""
        self.grid = KANA
        self.row = self.col = self.cursor = 0
        self.mode = "name"

    def move(self, dx, dy):
        if self.mode == "opening":
            return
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
        if self.mode == "opening":
            self.mode = "battle"
        elif self.mode == "battle":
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
        if self.mode == "opening":
            for start, _ in self.opening:
                if start > self.opening_time:
                    self.opening_time = start
                    return
            self.mode = "battle"
        elif self.mode == "battle":
            self.battle.confirm()
            if self.battle.mode == "quit":
                self.mode = "quit"
            elif self.battle.mode == "restart":
                self.reset(not self.battle.hard)
            elif self.battle.mode == "retry":
                self.retry()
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
        if self.mode == "opening":
            self.opening_time += STEP
            if self.opening_time >= self.opening_end:
                self.mode = "battle"
        elif self.mode == "battle":
            self.battle.step(dx, dy, slow)

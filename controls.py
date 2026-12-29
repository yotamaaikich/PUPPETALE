"""キーボードとゲームパッドの操作を同じ入力に変換する。"""

import pygame as pg

ACTIONS = ("up", "down", "left", "right", "ok", "back", "menu")
LABELS = ("上", "下", "左", "右", "決定", "戻る", "メニュー")
DEFAULT = [pg.K_UP, pg.K_DOWN, pg.K_LEFT, pg.K_RIGHT, pg.K_z, pg.K_x, pg.K_c]
WASD = (pg.K_w, pg.K_s, pg.K_a, pg.K_d)  # 上、下、左、右
PAD = [11, 12, 13, 14, 0, 1, 7]
ALTERNATE = {
    pg.K_RETURN: "ok",
    pg.K_KP_ENTER: "ok",
    pg.K_BACKSPACE: "back",
    pg.K_LSHIFT: "back",
    pg.K_RSHIFT: "back",
    pg.K_LCTRL: "menu",
    pg.K_RCTRL: "menu",
}
SYSTEM = (pg.K_ESCAPE, pg.K_F4, pg.K_m, pg.K_F1)
LETTER_KEYS = {
    pg.KSCAN_Z: pg.K_z, pg.KSCAN_X: pg.K_x, pg.KSCAN_C: pg.K_c,
    pg.KSCAN_W: pg.K_w, pg.KSCAN_A: pg.K_a, pg.KSCAN_S: pg.K_s, pg.KSCAN_D: pg.K_d,
}


class Controls:
    def __init__(self, game):
        self.game = game
        self.keys = self.mapping("keys", DEFAULT)
        self.buttons = self.mapping("buttons", PAD)
        self.devices = {}
        self.axes = (0, 0)
        self.page = ""
        self.cursor = 0
        self.waiting = False
        self.muted = bool(game.data.get("mute"))
        self.quit = False
        for i in range(pg.joystick.get_count()):
            self.connect(i)

    def mapping(self, field, default):
        values = self.game.data.get(field)
        if (
            isinstance(values, list)
            and len(values) == len(default)
            and all(type(i) == int and i >= 0 for i in values)
            and len(set(values)) == len(values)
        ):
            return values.copy()
        return default.copy()

    def connect(self, i):
        try:
            pad = pg.joystick.Joystick(i)
            self.devices[pad.get_instance_id()] = pad
        except pg.error:
            pass

    def save(self):
        self.game.data.update(keys=self.keys, buttons=self.buttons, mute=self.muted)
        self.game.save()

    @property
    def rows(self):
        if self.page == "pause":
            return (
                "戻る",
                "キー設定",
                "パッド設定",
                "音　" + ("OFF" if self.muted else "ON"),
                "やり直す",
                "名前入力",
                "終了",
            )
        if self.page == "reset":
            return ("やめる", "戦闘をやり直す")
        return (*LABELS, "初期設定に戻す", "戻る")

    def open(self, page):
        self.page = page
        self.cursor = 0
        self.waiting = False

    def act(self, action):
        if self.page:
            if action in ("menu", "back"):
                self.open("" if self.page == "pause" else "pause")
            elif action in ("up", "down"):
                self.cursor = (self.cursor + (1 if action == "down" else -1)) % len(self.rows)
            elif action == "ok":
                if self.page == "pause":
                    if self.cursor == 3:
                        self.muted = not self.muted
                        self.save()
                    elif self.cursor == 5:
                        self.game.edit_name()
                        self.open("")
                    elif self.cursor == 6:
                        self.quit = True
                    else:
                        self.open(("", "keys", "buttons", "", "reset")[self.cursor])
                elif self.page == "reset":
                    if self.cursor:
                        self.game.reset()
                    self.open("" if self.cursor else "pause")
                elif self.cursor == len(ACTIONS) + 1:
                    self.open("pause")
                elif self.cursor == len(ACTIONS):
                    if self.page == "keys":
                        self.keys = DEFAULT.copy()
                    else:
                        self.buttons = PAD.copy()
                    self.save()
                else:
                    self.waiting = True
            return
        if action == "menu":
            self.open("pause")
        elif action == "ok":
            self.game.confirm()
        elif action == "back":
            self.game.back()
        elif action in ACTIONS[:4]:
            self.game.move(
                int(action == "right") - int(action == "left"),
                int(action == "down") - int(action == "up"),
            )

    def assign(self, values, code):
        if code in values:
            values[values.index(code)] = values[self.cursor]
        values[self.cursor] = code
        self.save()
        self.waiting = False

    def keys_for(self, index):
        # WASDを別の操作に割り当てている場合は、その設定を優先する。
        primary = self.keys[index]
        if index < len(WASD) and WASD[index] not in self.keys:
            return primary, WASD[index]
        return (primary,)

    def event(self, e):
        if e.type == pg.JOYDEVICEADDED:
            self.connect(e.device_index)
        elif e.type == pg.JOYDEVICEREMOVED:
            self.devices.pop(e.instance_id, None)
        elif e.type == pg.WINDOWFOCUSLOST:
            self.open("pause")
        elif e.type == pg.KEYDOWN:
            code = e.key
            if code == pg.K_UNKNOWN:
                code = LETTER_KEYS.get(getattr(e, "scancode", None))
                if code is None:
                    return
            if code == pg.K_ESCAPE:
                self.waiting = False
            elif self.waiting:
                if self.page == "keys" and code not in SYSTEM and code not in ALTERNATE:
                    self.assign(self.keys, code)
            elif code == pg.K_F1:
                self.open("pause")
            elif code == pg.K_m:
                self.muted = not self.muted
                self.save()
            elif code in ALTERNATE:
                self.act(ALTERNATE[code])
            else:
                for i, action in enumerate(ACTIONS):
                    if code in self.keys_for(i):
                        self.act(action)
                        break
        elif e.type == pg.JOYBUTTONDOWN:
            if self.waiting and self.page == "buttons":
                self.assign(self.buttons, e.button)
            elif not self.waiting and e.button in self.buttons:
                self.act(ACTIONS[self.buttons.index(e.button)])

    def movement(self):
        held = pg.key.get_pressed()
        dirs = [any(held[key] for key in self.keys_for(i)) for i in range(4)]
        ax, ay = 0, 0
        for pad in self.devices.values():
            if pad.get_numhats():
                x, y = pad.get_hat(0)
                ax, ay = x, -y
            if pad.get_numaxes() >= 2 and not (ax or ay):
                ax, ay = [int(pad.get_axis(i) > 0.5) - int(pad.get_axis(i) < -0.5) for i in range(2)]
            for i, b in enumerate(self.buttons[:4]):
                if 0 <= b < pad.get_numbuttons() and pad.get_button(b):
                    dirs[i] = True
        if not self.waiting and (ax, ay) != self.axes and (ax or ay):
            self.act("left" if ax < 0 else "right" if ax > 0 else "up" if ay < 0 else "down")
        self.axes = (ax, ay)
        slow = held[pg.K_LSHIFT] or held[pg.K_RSHIFT] or held[self.keys[5]]
        return ax or dirs[3] - dirs[2], ay or dirs[1] - dirs[0], slow

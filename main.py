from array import array
from math import sin, tau
from pathlib import Path

import pygame as pg

from attacks import STEP
from controls import Controls
from game import Game, save_path
from screen import SIZE, Screen

ASSETS = Path(__file__).with_name("assets")
EFFECT_LEVELS = {"charge": 260, "jump": 600, "beam": 650}


class Audio:
    def __init__(self):
        self.muted = False
        self.music_started = False
        self.effects = {}
        if not pg.mixer.get_init():
            return
        for name, freq, end, length in (
            ("move", 440, 640, 0.045),
            ("select", 550, 960, 0.065),
            ("no", 120, 74, 0.10),
            ("chime", 1100, 400, 0.16),
            ("hit", 300, 43, 0.23),
            ("hurt", 160, 32, 0.15),
            ("jump", 240, 735, 0.11),
            ("lose", 200, 35, 0.65),
            ("charge", 170, 1050, 0.27),
            ("beam", 710, 52, 0.31),
        ):
            # 短い矩形波を徐々に減衰させる
            samples = array("h")
            rate, _, channels = pg.mixer.get_init()
            level = EFFECT_LEVELS.get(name, 1900)
            phase = 0
            count = int(rate * length)
            for i in range(count):
                phase += (freq + (end - freq) * i / count) / rate
                tone = 1 if sin(tau * phase) > 0 else -1
                if name == "beam":
                    tone = sin(tau * phase) + 0.65 * sin(tau * phase * 0.49)
                value = int(level * (1 - i / count) * tone)
                samples.extend([value] * channels)
            self.effects[name] = pg.mixer.Sound(buffer=samples)
        pg.mixer.music.load(ASSETS / "loop.ogg")
        pg.mixer.music.set_volume(0.35)

    def battle_music(self, playing):
        if not self.effects or self.music_started == playing:
            return
        if playing:
            pg.mixer.music.play(-1)
        else:
            pg.mixer.music.stop()
        self.music_started = playing

    def toggle(self):
        self.muted = not self.muted
        if self.effects:
            pg.mixer.music.set_volume(0 if self.muted else 0.35)

    def play(self, sounds):
        if not self.muted and self.effects:
            for name in sounds:
                self.effects[name].play()
        sounds.clear()


def use_game_keys():
    # 名前も画面上の文字を選ぶので、日本語入力の変換はゲーム内では不要。
    pg.key.stop_text_input()
    if pg.display.get_driver() == "windows":
        import ctypes

        # 他のアプリやWindows全体の入力モードは変更しない。
        hwnd = pg.display.get_wm_info().get("window")
        if hwnd:
            associate = ctypes.windll.imm32.ImmAssociateContext
            associate.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
            associate.restype = ctypes.c_void_p
            associate(hwnd, None)


def set_window(size, flags):
    window = pg.display.set_mode(size, flags)
    use_game_keys()
    return window


def main():
    pg.mixer.pre_init(44100, -16, 2, 512)
    pg.init()
    pg.display.set_caption("PUPPETALE")
    sw, sh = pg.display.get_desktop_sizes()[0]
    scale = max(1, min(4, int(sw * 0.95 / SIZE[0]), int((sh - 90) / SIZE[1])))
    window = set_window((SIZE[0] * scale, SIZE[1] * scale), pg.RESIZABLE)
    screen = Screen(ASSETS)
    pg.display.set_icon(pg.image.load(ASSETS / "icon.png"))
    audio = Audio()
    game = Game(save_path())
    controls = Controls(game)
    clock = pg.time.Clock()
    elapsed = pending = exit_time = 0
    fullscreen = False
    saved_size = window.get_size()
    while not controls.quit:
        dt = min(0.1, clock.tick(60) / 1000)
        for event in pg.event.get():
            if event.type == pg.QUIT:
                controls.quit = True
            elif event.type == pg.KEYDOWN and event.key == pg.K_F4:
                if fullscreen:
                    window = set_window(saved_size, pg.RESIZABLE)
                else:
                    saved_size = window.get_size()
                    window = set_window((sw, sh), pg.FULLSCREEN)
                fullscreen = not fullscreen
            elif event.type == pg.WINDOWFOCUSGAINED:
                use_game_keys()
            else:
                controls.event(event)
        if controls.quit or game.mode == "quit":
            break
        if audio.muted != controls.muted:
            audio.toggle()
        exit_time = exit_time + dt if pg.key.get_pressed()[pg.K_ESCAPE] else 0
        if exit_time >= 1:
            break
        dx, dy, slow = controls.movement()
        if not controls.page:
            elapsed += dt
            pending += dt
            while pending >= STEP:
                game.step(dx, dy, slow)
                pending -= STEP
            audio.play(game.sounds)
            if game.mode in ("opening", "battle"):
                audio.battle_music(game.mode == "battle")
            if game.mode == "battle":
                audio.play(game.battle.sounds)
        surface = screen.render(game, controls, elapsed, exit_time)
        target = surface.get_rect().fit(window.get_rect())
        window.fill("black")
        window.blit(pg.transform.scale(surface, target.size), target)
        pg.display.flip()
    pg.quit()


if __name__ == "__main__":
    main()

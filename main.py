from array import array
from math import sin, tau
from pathlib import Path

import pygame as pg

from attacks import STEP
from controls import Controls
from screen import SIZE, Screen
from story import Story, save_path

ASSETS = Path(__file__).with_name("assets")


class Audio:
    def __init__(self):
        self.muted = False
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
            ("lose", 200, 35, 0.65),
            ("voice", 250, 180, 0.029),
        ):
            # 短い矩形波を徐々に減衰させる
            samples = array("h")
            rate, _, channels = pg.mixer.get_init()
            phase = 0
            count = int(rate * length)
            for i in range(count):
                phase += (freq + (end - freq) * i / count) / rate
                level = 600 if name == "voice" else 1900
                value = int(level * (1 - i / count)) * (1 if sin(tau * phase) > 0 else -1)
                samples.extend([value] * channels)
            self.effects[name] = pg.mixer.Sound(buffer=samples)
        pg.mixer.music.load(ASSETS / "loop.ogg")
        pg.mixer.music.set_volume(0.35)
        pg.mixer.music.play(-1)

    def toggle(self):
        self.muted = not self.muted
        if self.effects:
            pg.mixer.music.set_volume(0 if self.muted else 0.35)

    def play(self, sounds):
        if not self.muted and self.effects:
            for name in sounds:
                self.effects[name].play()
        sounds.clear()


def main():
    pg.mixer.pre_init(44100, -16, 2, 512)
    pg.init()
    pg.display.set_caption("上書きのあとで")
    sw, sh = pg.display.get_desktop_sizes()[0]
    scale = max(1, min(4, int(sw * 0.95 / SIZE[0]), int((sh - 90) / SIZE[1])))
    window = pg.display.set_mode((SIZE[0] * scale, SIZE[1] * scale), pg.RESIZABLE)
    screen = Screen(ASSETS)
    pg.display.set_icon(pg.image.load(ASSETS / "icon.png"))
    audio = Audio()
    story = Story(save_path())
    controls = Controls(story)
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
                    window = pg.display.set_mode(saved_size, pg.RESIZABLE)
                else:
                    saved_size = window.get_size()
                    window = pg.display.set_mode((sw, sh), pg.FULLSCREEN)
                fullscreen = not fullscreen
            else:
                controls.event(event)
        if controls.quit or story.mode == "quit":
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
                story.step(dx, dy, slow)
                pending -= STEP
            audio.play(story.sounds)
            if story.battle:
                audio.play(story.battle.sounds)
        surface = screen.render(story, controls, elapsed, exit_time)
        target = surface.get_rect().fit(window.get_rect())
        window.fill("black")
        window.blit(pg.transform.scale(surface, target.size), target)
        pg.display.flip()
    pg.quit()


if __name__ == "__main__":
    main()

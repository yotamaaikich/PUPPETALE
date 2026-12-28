import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pygame as pg

from attacks import DURATION, FINAL_DURATION, STEP, Beam, Wave
from battle import ENEMY_HP, MAX_HP, Battle
from controls import Controls
from game import OPENINGS, Game


class GameTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "save.json"

    def test_opening_ignores_old_save(self):
        self.path.write_text('{"slot":{"name":"A","page":3},"visits":5}', encoding="utf8")
        game = Game(self.path)
        self.assertEqual(game.mode, "opening")
        for _ in range(round((game.opening_end - 0.1) / STEP)):
            game.step(0, 0, False)
        self.assertEqual(game.mode, "opening")
        self.assertEqual(game.battle.time, 0)
        for _ in range(15):
            game.step(0, 0, False)
        self.assertEqual(game.mode, "battle")
        self.assertEqual(game.battle.mode, "dodge")
        self.assertEqual(game.battle.hp, MAX_HP)
        self.assertEqual(game.battle.links, 0)

    def test_advance_opening(self):
        game = Game(self.path)
        for start, _ in game.opening:
            self.assertEqual(game.mode, "opening")
            self.assertEqual(game.opening_time, start)
            game.confirm()
        self.assertEqual(game.mode, "battle")
        self.assertEqual(game.battle.mode, "dodge")

    def test_first_wave_loss_repeats_opening(self):
        game = Game(self.path)
        game.back()
        self.assertEqual(game.mode, "battle")
        game.battle.finish("敗北", 1)
        game.confirm()
        self.assertEqual(game.mode, "opening")
        self.assertEqual(game.opening, OPENINGS[0])
        self.assertEqual(game.battle.mode, "dodge")

    def test_defeat_changes_opening(self):
        game = Game(self.path)
        for survived, expected in [(1, 1), (0, 2), (3, 2)]:
            game.back()
            game.battle.turn = survived
            game.battle.finish("敗北", 1)
            game.confirm()
            self.assertEqual(game.mode, "opening")
            self.assertEqual(game.opening, OPENINGS[expected])
            self.assertEqual(game.opening_time, 0)
        self.assertEqual(Game(self.path).opening, OPENINGS[0])

    def test_new_fight_resets_opening(self):
        for ending in ("勝利", "解放"):
            game = Game(self.path)
            game.reset(opening_index=2)
            game.battle.links = 3
            game.back()
            game.battle.finish(ending, 1)
            self.assertEqual(game.battle.options, ("もう一度", "おわる"))
            game.confirm()
            self.assertEqual(game.opening, OPENINGS[0])
            self.assertEqual(game.battle.phase, 0)

    def test_exit_after_defeat(self):
        game = Game(self.path)
        game.back()
        game.battle.finish("敗北", 1)
        game.move(1, 0)
        game.confirm()
        self.assertEqual(game.mode, "quit")

    def test_old_difficulty_and_name_do_not_change_first_wave(self):
        self.path.write_text('{"hard":true,"mute":true,"player":"ZERO"}', encoding="utf8")
        game = Game(self.path)
        self.assertEqual(game.battle.wave.phase, 0)
        game.edit_name()
        game.name = "ゼロ"
        game.move(0, -1)
        game.move(-1, 0)
        game.confirm()
        game.confirm()
        saved = Game(self.path)
        self.assertEqual(saved.data["player"], "ゼロ")
        self.assertTrue(saved.data["mute"])
        self.assertNotIn("hard", saved.data)
        self.assertEqual(saved.battle.phase, 0)

    def test_unreadable_save(self):
        self.path.write_text("{", encoding="utf8")
        self.assertEqual(Game(self.path).mode, "opening")


class ControlsTest(unittest.TestCase):
    def setUp(self):
        pg.joystick.init()
        self.addCleanup(pg.joystick.quit)
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "save.json"

    def test_confirm_uses_key_not_text(self):
        for key, text in [(pg.K_z, "z"), (pg.K_z, "ｚ"), (pg.K_UNKNOWN, "")]:
            game = Game(self.path)
            controls = Controls(game)
            event = pg.event.Event(pg.KEYDOWN, key=key, scancode=pg.KSCAN_Z, unicode=text)
            controls.event(event)
            self.assertEqual(game.opening_time, game.opening[1][0])
            game.back()
            game.battle.switch("menu")
            game.battle.command = 0
            controls.event(event)
            self.assertEqual(game.battle.mode, "aim")
            controls.event(event)
            self.assertEqual(game.battle.mode, "result")

    def test_enter_and_remapped_confirm(self):
        game = Game(self.path)
        controls = Controls(game)
        controls.keys[4] = pg.K_v
        controls.event(pg.event.Event(pg.KEYDOWN, key=pg.K_UNKNOWN, scancode=pg.KSCAN_Z))
        self.assertEqual(game.opening_time, 0)
        for i, key in enumerate((pg.K_v, pg.K_RETURN, pg.K_KP_ENTER), start=1):
            controls.event(pg.event.Event(pg.KEYDOWN, key=key))
            self.assertEqual(game.opening_time, game.opening[i][0])


class BattleTest(unittest.TestCase):
    def after_opening(self):
        game = Battle()
        self.assertEqual(game.mode, "dodge")
        game.wave.elapsed = DURATION - STEP / 2
        game.step()
        self.assertEqual(game.turn, 1)
        self.assertEqual(game.mode, "menu")
        return game

    def test_confirm_cannot_skip_first_wave(self):
        game = Battle()
        game.confirm()
        game.back()
        self.assertEqual(game.mode, "dodge")
        self.assertEqual(game.wave.pattern, 0)

    def test_release(self):
        game = self.after_opening()
        game.command = 3
        game.confirm()
        self.assertEqual(game.mode, "menu")
        for count in range(3):
            game.confirm()
            self.assertEqual(game.mode, "untie")
            game.confirm()
            self.assertEqual(game.mode, "dodge")
            self.assertEqual(game.links, count)
            for _ in range(3):
                game.wave.x, game.wave.y = game.wave.target
                game.wave.lockout = 0
                game.wave.collect()
            self.assertIsNone(game.wave.target)
            game.confirm()
            self.assertEqual(game.links, count)
            game.wave.elapsed = DURATION - STEP / 2
            game.step()
            self.assertEqual(game.phase, count + 1)
        self.assertEqual(game.links, 3)
        game.confirm()
        self.assertEqual(game.mode, "release")
        game.back()
        self.assertEqual(game.mode, "menu")
        game.confirm()
        game.confirm()
        self.assertTrue(game.wave.finale)
        game.wave.elapsed = DURATION
        game.confirm()
        game.step()
        self.assertEqual(game.mode, "dodge")
        game.wave.elapsed = FINAL_DURATION - STEP / 2
        game.step()
        self.assertEqual(game.ending, "解放")

    def test_unfinished_string(self):
        game = self.after_opening()
        game.links = 1
        game.confirm()
        self.assertEqual(game.mode, "untie")
        game.confirm()
        game.wave.collected = 2
        game.wave.elapsed = DURATION - STEP / 2
        game.step()
        self.assertEqual(game.links, 1)
        self.assertEqual(game.mode, "menu")
        self.assertIn("ほどけなかった", game.result)

    def test_hit_drops_only_one_knot_per_contact(self):
        wave = Wave(1, untie=True)
        wave.collected = 2
        wave.beams.append(Beam(-7, 72, 72, 72, 12, 0))
        for _ in range(20):
            wave.step(0, 0)
        self.assertEqual(wave.collected, 1)
        wave.collected = 3
        wave.contact = 0
        wave.step(0, 0)
        self.assertEqual(wave.collected, 3)

    def test_knot_must_light_up(self):
        wave = Wave(1, untie=True)
        wave.x, wave.y = wave.target
        wave.step(0, 0)
        wave.x, wave.y = wave.target
        wave.step(0, 0)
        self.assertEqual(wave.collected, 1)
        wave.lockout = STEP / 2
        wave.step(0, 0)
        self.assertEqual(wave.collected, 2)

    def test_finale_can_be_lost(self):
        game = self.after_opening()
        game.links = 3
        game.command = 3
        game.confirm()
        game.confirm()
        game.hp = 1
        for _ in range(160):
            game.step()
        self.assertEqual(game.ending, "敗北")

    def test_attack(self):
        game = self.after_opening()
        for damage in (0, 15, 30, 45, 60, 75, ENEMY_HP):
            game.switch("menu")
            game.command = 0
            game.confirm()
            game.time = (1.16 - game.phase * 0.1) / 2
            game.confirm()
            self.assertEqual(game.enemy_hp, ENEMY_HP - damage)
            self.assertEqual(game.phase, min(3, damage // 20))
            self.assertEqual(game.wave.phase, game.phase)
        self.assertEqual(game.ending, "")
        self.assertTrue(game.wave.finale)
        game.confirm()
        game.wave.elapsed = FINAL_DURATION - STEP / 2
        game.step()
        self.assertEqual(game.ending, "勝利")

    def test_progress_changes_pressure_without_reset_on_heal(self):
        game = self.after_opening()
        warnings = []
        for unlocked in range(4):
            game.links = unlocked
            game.show_result("")
            game.wave.axis(0, 15, 0.6)
            warnings.append(game.wave.beams[0].warning)
        self.assertTrue(all(a > b for a, b in zip(warnings, warnings[1:])))
        game.hp = 4
        game.eat()
        self.assertEqual(game.wave.phase, 3)
        self.assertTrue(all(Wave(i).pattern >= 3 for i in range(7, 22)))

    def test_heal(self):
        g = self.after_opening()
        g.command = 2
        g.confirm()
        g.confirm()
        self.assertEqual(g.items, [1, 1])
        g.hp -= 2
        g.confirm()
        self.assertEqual(g.hp, MAX_HP)
        self.assertEqual(g.items, [0, 1])
        g.switch("eat")
        g.hp -= 1
        g.confirm()
        self.assertEqual(g.hp, MAX_HP - 1)

    def test_retry(self):
        g = Battle()
        g.hp = 2
        for _ in range(3):
            g.confirm()
        for _ in range(180):
            g.step()
        self.assertEqual(g.ending, "敗北")
        g.confirm()
        self.assertEqual(g.mode, "retry")


class GravityTest(unittest.TestCase):
    def test_pull_and_jump_in_each_direction(self):
        for gx, gy in ((0, 1), (-1, 0), (1, 0), (0, -1)):
            w = Wave(1)
            w.pull(gx, gy)
            for _ in range(40):
                w.move(0, 0, False)
            self.assertTrue(w.grounded)
            x, y = w.x, w.y
            for _ in range(20):
                w.move(-gx, -gy, False)
            self.assertGreater((x - w.x) * gx + (y - w.y) * gy, 35)
            for _ in range(70):
                w.move(-gx, -gy, False)
            self.assertTrue(w.grounded)
            self.assertEqual((w.x, w.y), (x, y))

    def test_short_and_long_jump(self):
        peaks = []
        for hold in (3, 45):
            w = Wave(0)
            for _ in range(40):
                w.move(0, 0, False)
            heights = []
            for i in range(90):
                w.move(0, -int(i < hold), False)
                heights.append(w.y)
            peaks.append(min(heights))
        self.assertGreater(peaks[0] - peaks[1], 25)

    def test_platform_carries_player_and_allows_jump(self):
        w = Wave(2)
        for _ in range(15):
            w.step(0, 0)
        self.assertTrue(w.riding)
        x, y = w.x, w.y
        w.step(0, 0)
        self.assertLess(w.x, x)
        w.step(0, -1)
        self.assertFalse(w.riding)
        self.assertLess(w.y, y)

    def test_free_movement_returns(self):
        w = Wave(0)
        for _ in range(270):
            w.step(0, 0)
        self.assertEqual(w.gravity, (0, 0))
        y = w.y
        w.step(0, -1)
        w.step(0, 0)
        self.assertAlmostEqual(w.y, y - 133 * STEP)

    def test_finale_gravity_order(self):
        w = Wave(4, finale=True)
        seen = [w.gravity]
        while w.elapsed < w.duration:
            w.step(0, 0)
            if w.gravity != seen[-1]:
                seen.append(w.gravity)
        self.assertEqual(seen, [(0, 1), (0, 0), (-1, 0), (1, 0), (0, -1)])


class BeamTest(unittest.TestCase):
    def test_timing(self):
        beam = Beam(-10, 10, 50, 10, 12, 0.6)
        self.assertFalse(beam.hits(50, 10))
        beam.age = 0.6
        self.assertTrue(beam.hits(50, 10))
        beam.age = 0.9
        self.assertFalse(beam.hits(50, 10))

    def test_perpendicular_distance(self):
        beam = Beam(-10, -10, 45, 45, 10, 0.5, age=0.55)
        self.assertTrue(beam.hits(50, 59))
        self.assertFalse(beam.hits(50, 60))
        beam = Beam(100, -10, 100, 30, 10, 0.5, age=0.55)
        self.assertTrue(beam.hits(106, 70))
        self.assertFalse(beam.hits(107, 70))

    def test_sustained_damage(self):
        g = Battle()
        g.wave = Wave(1)
        g.wave.beams.append(Beam(-7, 72, 72, 72, 10, 0, hold=0.3))
        for _ in range(12):
            g.step()
        self.assertEqual((g.hp, g.pending), (19, 1))
        for _ in range(50):
            g.step(0, -1)
        self.assertEqual((g.hp, g.pending), (18, 0))
        self.assertEqual(g.wave.contact, 0)

    def test_cross_gaps(self):
        for i in (0, 1):
            w = Wave(1)
            w.cross(i)
            for b in w.beams:
                b.age = b.warning
            self.assertEqual(any(b.hits(30, 30) for b in w.beams), bool(i))
            self.assertEqual(any(b.hits(72, 30) for b in w.beams), not i)

    def test_thread(self):
        w = Wave(5)
        w.thread(0)
        b = w.beams[0]
        b.age = b.warning + b.hold / 2
        b.advance()
        self.assertFalse(b.hits(72, 72, moving=False))
        self.assertTrue(b.hits(72, 72, moving=True))

    def test_wheel(self):
        w = Wave(3)
        w.wheel(0)
        b = w.beams[0]
        b.age = b.warning
        self.assertTrue(b.hits(120, 72))
        for _ in range(60):
            b.advance()
        self.assertTrue(b.hits(72, 72))
        self.assertFalse(b.hits(120, 72))
        self.assertLess(b.dy, 0)

    def test_rewind(self):
        w = Wave(4)
        for i in range(5):
            w.x += 10
            w.rewind(i)
        points = list(w.path)
        for i, target in enumerate(reversed(points)):
            w.rewind(i + 5)
            self.assertEqual((w.beams[-1].x, w.beams[-1].y), target)
        self.assertEqual(w.path, [])

    def test_aim_is_fixed(self):
        w = Wave(0)
        w.opening(0)
        x = w.beams[0].x
        for _ in range(60):
            self.assertFalse(w.step(1, 0))
        self.assertNotEqual(w.x, x)
        self.assertEqual(w.beams[0].x, x)

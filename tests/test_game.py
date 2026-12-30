import unittest
from collections import defaultdict
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pygame as pg

from attacks import DURATION, FINAL_DURATION, STEP, Beam, Needle, Wave
from battle import ATTACKS, ENEMY_HP, MAX_HP, Battle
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
        self.assertEqual(game.battle.enemy_hp, ENEMY_HP)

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
        game = Game(self.path)
        game.reset(opening_index=2)
        game.battle.enemy_hp = 0
        game.back()
        game.battle.finish("勝利", 2)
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

    def movement(self, controls, *keys):
        pressed = defaultdict(bool, dict.fromkeys(keys, True))
        with patch.object(pg.key, "get_pressed", return_value=pressed):
            return controls.movement()

    def test_wasd_and_arrows(self):
        controls = Controls(Game(self.path))
        controls.devices.clear()
        for key, arrow, direction in (
            (pg.K_w, pg.K_UP, (0, -1, False)),
            (pg.K_s, pg.K_DOWN, (0, 1, False)),
            (pg.K_a, pg.K_LEFT, (-1, 0, False)),
            (pg.K_d, pg.K_RIGHT, (1, 0, False)),
        ):
            for held in ((key,), (arrow,), (key, arrow)):
                self.assertEqual(self.movement(controls, *held), direction)
        self.assertEqual(self.movement(controls, pg.K_w, pg.K_d, pg.K_LSHIFT), (1, -1, True))
        self.assertEqual(self.movement(controls, pg.K_a, pg.K_RIGHT), (0, 0, False))

    def test_wasd_menu_and_scancode(self):
        game = Game(self.path)
        controls = Controls(game)
        game.back()
        game.battle.switch("menu")
        controls.event(pg.event.Event(pg.KEYDOWN, key=pg.K_d, unicode="ｄ"))
        self.assertEqual(game.battle.command, 1)
        controls.event(pg.event.Event(pg.KEYDOWN, key=pg.K_UNKNOWN, scancode=pg.KSCAN_A))
        self.assertEqual(game.battle.command, 0)
        controls.open("pause")
        controls.event(pg.event.Event(pg.KEYDOWN, key=pg.K_s))
        self.assertEqual(controls.cursor, 1)
        controls.event(pg.event.Event(pg.KEYDOWN, key=pg.K_w))
        self.assertEqual(controls.cursor, 0)

    def test_custom_binding_overrides_wasd(self):
        controls = Controls(Game(self.path))
        controls.open("keys")
        controls.cursor = 4
        controls.act("ok")
        controls.event(pg.event.Event(pg.KEYDOWN, key=pg.K_w))
        game = Game(self.path)
        controls = Controls(game)
        controls.devices.clear()
        self.assertEqual(self.movement(controls, pg.K_w), (0, 0, False))
        self.assertEqual(self.movement(controls, pg.K_UP), (0, -1, False))
        controls.event(pg.event.Event(pg.KEYDOWN, key=pg.K_w))
        self.assertEqual(game.opening_time, game.opening[1][0])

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
        self.assertEqual(game.wave.name, "先制")

    def test_commands(self):
        game = self.after_opening()
        self.assertEqual(game.options, ("たたかう", "こうどう", "アイテム", "みのがす"))
        for mode in ("aim", "act", "eat", "mercy", "aim"):
            game.confirm()
            self.assertEqual(game.mode, mode)
            game.back()
            self.assertEqual(game.mode, "menu")
            game.move(1)

    def test_mercy_continues_battle(self):
        g = self.after_opening()
        g.move(-1)
        g.confirm()
        g.move(1)
        g.confirm()
        self.assertEqual(g.mode, "menu")
        g.confirm()
        g.confirm()
        self.assertEqual(g.mode, "result")
        g.confirm()
        self.assertEqual((g.mode, g.wave.name), ("dodge", "交差"))
        self.assertEqual((g.ending, g.enemy_hp, g.turn), ("", ENEMY_HP, 1))
        for _ in range(110):
            g.step()
        self.assertLess(g.hp, MAX_HP)

    def test_result_advances_without_confirm(self):
        for command, seconds in ((0, 1), (1, 0.8), (2, 0.8), (3, 0.8)):
            g = self.after_opening()
            g.hp = 12
            g.move(command)
            g.confirm()
            if command == 1:
                g.move(1)
            g.confirm()
            for _ in range(round(seconds / STEP) - 1):
                g.step()
            self.assertEqual(g.mode, "result")
            g.step()
            self.assertEqual((g.mode, g.wave.name, g.wave.elapsed), ("dodge", "交差", 0))

    def test_attack_and_finale_auto_advance(self):
        for hp, seconds, attack in ((96, 0.8, "交差"), (1, 1.5, "最後の糸")):
            g = self.after_opening()
            g.dodged = True
            g.enemy_hp = hp
            g.confirm()
            g.confirm()
            for _ in range(round(seconds / STEP)):
                g.step()
            self.assertEqual((g.mode, g.wave.name, g.wave.elapsed), ("dodge", attack, 0))

    def test_check_and_guard(self):
        g = self.after_opening()
        g.move(1)
        g.confirm()
        g.confirm()
        self.assertEqual((g.mode, g.next_attack), ("check", "交差"))
        g.back()
        self.assertEqual((g.mode, g.turn), ("act", 1))
        g.move(1)
        g.confirm()
        g.confirm()
        self.assertTrue(g.guarding)
        g.wave.beams.append(Beam(-7, 72, 72, 72, 12, 0))
        for frame in range(25):
            g.step()
            self.assertTrue(g.guarding)
            self.assertEqual(g.hp - g.pending, MAX_HP - (frame >= 11))
        self.assertEqual(g.guard_hits, 3)

    def test_guard_halves_damage_across_separate_hits(self):
        g = self.after_opening()
        g.move(1)
        g.confirm()
        g.move(1)
        g.confirm()
        g.confirm()
        for hits in range(1, 8):
            g.wave.beams.append(Beam(-7, 72, 72, 72, 12, 0))
            g.step()
            g.wave.beams.clear()
            g.step()
            self.assertEqual(g.hp, MAX_HP - hits // 2)
        g.wave.elapsed = g.wave.duration - STEP
        g.step()
        self.assertFalse(g.guarding)

    def test_unused_guard_expires(self):
        g = self.after_opening()
        g.move(1)
        g.confirm()
        g.move(1)
        g.confirm()
        g.confirm()
        g.wave.elapsed = g.wave.duration - STEP / 2
        g.step()
        self.assertFalse(g.guarding)

    def test_finale_can_be_lost(self):
        game = self.after_opening()
        game.dodged = True
        game.enemy_hp = 1
        game.confirm()
        game.confirm()
        self.assertTrue(game.wave.finale)
        game.confirm()
        game.hp = 1
        for _ in range(160):
            game.step()
        self.assertEqual(game.ending, "敗北")

    def test_attack(self):
        game = self.after_opening()
        for damage in (0, 15, 30, 45, 60, 75, 90, ENEMY_HP):
            game.switch("menu")
            game.command = 0
            game.confirm()
            game.time = (1.16 - game.phase * 0.1) / 2
            game.confirm()
            self.assertEqual(game.enemy_hp, ENEMY_HP - damage)
            self.assertEqual(game.phase, min(3, damage // 24))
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
        for phase in range(4):
            game.enemy_hp = ENEMY_HP - phase * 24
            game.show_result("")
            game.wave.axis(0, 15, 0.6)
            warnings.append(game.wave.beams[0].warning)
        self.assertTrue(all(a > b for a, b in pairwise(warnings)))
        game.hp = 4
        game.eat()
        self.assertEqual(game.wave.phase, 3)
        for i in range(1, 22):
            game.turn = i
            game.show_result("")
            if i < len(ATTACKS):
                self.assertEqual(game.wave.name, ATTACKS[i])
            else:
                self.assertIn(game.wave.name, ATTACKS[3:])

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
            w = Wave("交差")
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
            w = Wave("先制")
            for _ in range(40):
                w.move(0, 0, False)
            heights = []
            for i in range(90):
                w.move(0, -int(i < hold), False)
                heights.append(w.y)
            peaks.append(min(heights))
        self.assertGreater(peaks[0] - peaks[1], 25)

    def test_side_needles_hit_in_both_directions(self):
        for direction in (-1, 1):
            needle = Needle(100, 50, direction)
            self.assertTrue(needle.hits(100, 50))
            self.assertTrue(needle.hits(100 - direction * 30, 50))
            self.assertFalse(needle.hits(100 + direction * 12, 50))
            self.assertFalse(needle.hits(100, 57))

    def test_blue_needle_only_hits_when_moving(self):
        w = Wave("縫い針")
        w.stitches(1)
        needle = w.needles[0]
        self.assertFalse(needle.hits(needle.tip, needle.y, moving=False))
        self.assertTrue(needle.hits(needle.tip, needle.y, moving=True))

    def test_side_attack_does_not_carry_player(self):
        w = Wave("糸キリ")
        self.assertEqual(w.name, "糸キリ")
        x = w.x
        hits = sum(w.step(0, 0) for _ in range(145))
        self.assertGreater(hits, 0)
        self.assertEqual(w.x, x)
        self.assertEqual(w.y, w.height - 4)

    def test_moving_arena_and_side_gravity(self):
        for phase in range(4):
            w = Wave("糸キリ", phase)
            start = (w.width, w.height, w.center_x)
            seen = [w.gravity]
            walls = []
            for _ in range(round(w.duration / STEP)):
                w.step(0, 0)
                if w.gravity != seen[-1]:
                    seen.append(w.gravity)
                self.assertTrue(4 <= w.x <= w.width - 4)
                self.assertTrue(4 <= w.y <= w.height - 4)
                if w.gravity[0] and w.grounded:
                    self.assertEqual(w.x, 4 if w.gravity[0] < 0 else w.width - 4)
                    walls.append((w.width, w.height, w.center_x))
            self.assertEqual(seen, [(0, 1), (-1, 0), (1, 0), (0, 1)])
            self.assertIn((84, 84, 158), walls)
            self.assertIn((84, 84, 242), walls)
            self.assertEqual((w.width, w.height, w.center_x), start)

    def test_hit_effect_does_not_repeat_for_continuous_damage(self):
        g = Battle()
        g.wave = Wave("交差")
        g.wave.beams.append(Beam(-7, 72, 72, 72, 10, 0, hold=0.7))
        g.step()
        self.assertEqual(g.since_hit, 0)
        for _ in range(60):
            g.step()
        self.assertAlmostEqual(g.since_hit, 0.5)
        self.assertGreater(g.pending, 0)

    def test_free_movement_returns(self):
        w = Wave("先制")
        for _ in range(270):
            w.step(0, 0)
        self.assertEqual(w.gravity, (0, 0))
        y = w.y
        w.step(0, -1)
        w.step(0, 0)
        self.assertAlmostEqual(w.y, y - 133 * STEP)

    def test_finale_gravity_order(self):
        w = Wave("最後の糸", 3)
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
        g.wave = Wave("交差")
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
            w = Wave("交差")
            w.cross(i)
            for b in w.beams:
                b.age = b.warning
            self.assertEqual(any(b.hits(30, 30) for b in w.beams), bool(i))
            self.assertEqual(any(b.hits(72, 30) for b in w.beams), not i)

    def test_thread(self):
        w = Wave("青い糸")
        w.thread(0)
        b = w.beams[0]
        b.age = b.warning + b.hold / 2
        b.advance()
        self.assertFalse(b.hits(72, 72, moving=False))
        self.assertTrue(b.hits(72, 72, moving=True))

    def test_wheel(self):
        w = Wave("糸車")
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
        w = Wave("巻き戻し")
        for i in range(5):
            w.x += 10
            w.rewind(i)
        points = list(w.path)
        for i, target in enumerate(reversed(points)):
            w.rewind(i + 5)
            self.assertEqual((w.beams[-1].x, w.beams[-1].y), target)
        self.assertEqual(w.path, [])

    def test_plush_attacks(self):
        for name, kind in (("糸車", "owl"), ("交差", "bear"), ("巻き戻し", "rabbit")):
            w = Wave(name)
            w.attack(0)
            self.assertEqual(w.beams[0].plush, kind)

    def test_volley_moves_between_shots(self):
        w = Wave("連弾", 1)
        shots, overlap = [], 0
        for _ in range(round(w.duration / STEP)):
            w.step(0, 0)
            firing = [b for b in w.beams if b.active]
            overlap = max(overlap, len(firing))
            for b in firing:
                self.assertTrue(b.hits(w.width / 2, w.height / 2))
                if b.age - STEP < b.warning:
                    shots.append((b.sx, b.sy))
        self.assertGreaterEqual(overlap, 3)
        self.assertGreater(len(shots), 20)
        self.assertGreater(shots[1][1], shots[0][1])
        self.assertAlmostEqual(shots[0][0], shots[20][0])
        self.assertAlmostEqual(shots[0][1], shots[20][1])

    def test_finale_reverses_volley(self):
        w = Wave("最後の糸", 3)
        shots = []
        for _ in range(round(w.duration / STEP)):
            w.step(1, 1)
            self.assertTrue(4 <= w.x <= w.width - 4 and 4 <= w.y <= w.height - 4)
            for b in w.beams:
                if b.radial and b.age == STEP:
                    self.assertTrue(w.in_ring)
                    shots.append(b.sy)
        self.assertLess(shots[1], shots[0])
        self.assertFalse(w.in_ring)

    def test_aim_is_fixed(self):
        w = Wave("先制")
        w.opening(0)
        x = w.beams[0].x
        for _ in range(60):
            self.assertFalse(w.step(1, 0))
        self.assertNotEqual(w.x, x)
        self.assertEqual(w.beams[0].x, x)

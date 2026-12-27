import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from attacks import DURATION, STEP, Beam, Wave
from battle import ENEMY_HP, MAX_HP, Battle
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
        self.assertEqual(game.battle.mode, "menu")
        self.assertEqual(game.battle.hp, MAX_HP)
        self.assertEqual(game.battle.links, 0)

    def test_advance_opening(self):
        game = Game(self.path)
        for start, _ in game.opening:
            self.assertEqual(game.mode, "opening")
            self.assertEqual(game.opening_time, start)
            game.confirm()
        self.assertEqual(game.mode, "battle")
        self.assertEqual(game.battle.mode, "menu")

    def test_first_wave_loss_repeats_opening(self):
        game = Game(self.path)
        game.back()
        self.assertEqual(game.mode, "battle")
        game.battle.finish("敗北", 1)
        game.confirm()
        self.assertEqual(game.mode, "opening")
        self.assertEqual(game.opening, OPENINGS[0])
        self.assertEqual(game.battle.mode, "menu")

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
        for ending, choice in [("勝利", 0), ("解放", 0), ("敗北", 1)]:
            game = Game(self.path)
            game.reset(opening_index=2)
            game.back()
            game.battle.finish(ending, 1)
            game.battle.cursor = choice
            game.confirm()
            self.assertEqual(game.opening, OPENINGS[0])
            self.assertEqual(game.battle.hard, choice == 1)

    def test_name_and_difficulty(self):
        game = Game(self.path)
        game.edit_name()
        game.name = "ゼロ"
        game.move(0, -1)
        game.move(-1, 0)
        game.confirm()
        game.confirm()
        self.assertTrue(Game(self.path).battle.hard)
        game.reset(False)
        self.assertFalse(Game(self.path).battle.hard)

    def test_unreadable_save(self):
        self.path.write_text("{", encoding="utf8")
        self.assertEqual(Game(self.path).mode, "opening")


class BattleTest(unittest.TestCase):
    def test_release(self):
        game = Battle()
        game.command = 3
        game.confirm()
        self.assertEqual(game.mode, "menu")
        for choice in (1, 0, 2):
            game.confirm()
            game.move(choice)
            game.confirm()
            self.assertEqual(game.mode, "result")
            game.confirm()
            game.wave.elapsed = DURATION - STEP / 2
            game.step()
        self.assertEqual(game.links, 3)
        game.confirm()
        self.assertEqual(game.ending, "解放")

    def test_wrong_knot(self):
        game = Battle()
        game.confirm()
        self.assertEqual(game.mode, "untie")
        game.confirm()
        self.assertEqual(game.links, 0)
        self.assertEqual(game.result, "解除失敗")
        game.confirm()
        self.assertEqual(game.mode, "dodge")

    def test_attack(self):
        game = Battle()
        for damage in (0, 15, 30, ENEMY_HP):
            game.switch("menu")
            game.command = 0
            game.confirm()
            game.time = 0.58
            game.confirm()
            self.assertEqual(game.enemy_hp, ENEMY_HP - damage)
        self.assertEqual(game.ending, "勝利")

    def test_heal(self):
        g = Battle()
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
        for _ in range(150):
            g.step()
        self.assertEqual(g.ending, "敗北")
        g.confirm()
        self.assertEqual(g.mode, "retry")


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

    def test_cooldown(self):
        wave = Wave(0)
        wave.beams.append(Beam(-10, wave.y, 100, wave.y, 10, 0, hold=1.2))
        self.assertTrue(wave.step(0, 0))
        self.assertFalse(any(wave.step(0, 0) for _ in range(90)))
        self.assertTrue(any(wave.step(0, 0) for _ in range(10)))

    def test_rewind(self):
        w = Wave(2)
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
        w.snipe(0)
        x = w.beams[0].x
        for _ in range(60):
            self.assertFalse(w.step(1, 0))
        self.assertNotEqual(w.x, x)
        self.assertEqual(w.beams[0].x, x)

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from attacks import DURATION, STEP, Bullet, Wave
from battle import ENEMY_HP, MAX_HP, Battle
from story import Story


class StoryTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "save.json"

    def test_resume_and_reset(self):
        game = Story(self.path)
        game.confirm()
        game.move(0, -1)
        game.move(-1, 0)
        game.confirm()
        game.confirm()
        for page in range(4):
            game.back()
            if page == 1:
                game.move(1, 0)
            game.confirm()
        self.assertEqual(game.battle.kept, [False, True])
        other = Story(self.path)
        self.assertEqual(other.mode, "resume")
        other.confirm()
        self.assertEqual(other.battle.name, "ア")
        self.assertEqual(other.battle.kept, game.battle.kept)
        self.assertNotEqual(other.battle.speech, game.battle.speech)
        other.reset()
        restart = Story(self.path)
        self.assertEqual(restart.mode, "name")
        self.assertEqual(restart.data["visits"], 2)

    def test_name(self):
        game = Story(self.path)
        game.name = "ゼロ"
        game.kept = [True, True]
        game.enter_battle()
        self.assertTrue(game.battle.hard)

    def test_unreadable_save(self):
        self.path.write_text("{", encoding="utf-8")
        self.assertEqual(Story(self.path).mode, "name")


class BattleTest(unittest.TestCase):
    def setUp(self):
        self.game = Battle("テスト", [True, True])

    def test_keep(self):
        g = self.game
        g.command = 3
        g.confirm()
        self.assertEqual(g.mode, "menu")
        for answer in (1, 0, 2):
            g.confirm()
            g.move(answer)
            g.confirm()
            self.assertEqual(g.mode, "reply")
            g.confirm()
            # 会話のテストなので、回避の最終フレームまで進める
            g.wave.elapsed = DURATION - STEP / 2
            g.step()
        self.assertEqual(g.links, 3)
        g.confirm()
        self.assertEqual(g.ending, "集合写真")

    def test_first_miss(self):
        g = self.game
        g.command = 0
        for damage in (0, 15):
            g.switch("menu")
            g.confirm()
            g.time = 0.58
            g.confirm()
            self.assertEqual(g.enemy_hp, ENEMY_HP - damage)
        g.links = 3
        g.command = 3
        g.switch("menu")
        g.confirm()
        self.assertEqual(g.ending, "二重写し")

    def test_attack_routes(self):
        for kept, title in (([False, False], "空き容量"), ([False, True], "上書き")):
            g = Battle("テスト", kept)
            g.enemy_hp = 1
            g.dodged = True
            g.command = 0
            g.confirm()
            g.confirm()
            self.assertEqual(g.ending, title)

    def test_heal(self):
        g = self.game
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
        g = self.game
        g.hp = 2
        for _ in range(3):
            g.confirm()
        g.wave.bullets.append(Bullet("drop", g.wave.x, g.wave.y, 0, 0, 3))
        g.step()
        self.assertEqual(g.ending, "ロード待ち")
        g.confirm()
        self.assertEqual(g.mode, "retry")


class WaveTest(unittest.TestCase):
    def test_cooldown(self):
        w = Wave(0)
        w.bullets.append(Bullet("drop", w.x, w.y, 0, 0, 3))
        self.assertTrue(w.step(0, 0))
        self.assertFalse(any(w.step(0, 0) for _ in range(90)))
        self.assertTrue(any(w.step(0, 0) for _ in range(10)))

    def test_rewind(self):
        w = Wave(2)
        for _ in range(330):
            w.step(1, 0)
        last = w.path[-1]
        count = len(w.path)
        for _ in range(38):
            w.step(-1, 0)
        self.assertLess(len(w.path), count)
        self.assertTrue(any(abs(b.x - last[0]) < 1 for b in w.bullets if b.kind == "spark"))

    def test_beam(self):
        w = Wave(3)
        w.echo(0)
        x = w.beams[0].x
        for _ in range(50):
            w.step(1, 0)
        self.assertNotEqual(w.x, x)
        self.assertEqual(w.beams[0].x, x)
        self.assertFalse(w.beams[0].active)
        for _ in range(55):
            w.step(0, 0)
        self.assertTrue(w.beams[0].active)

"""配信する抽せん結果と最新回の整合性を確認する。"""
import unittest

from scripts.drawlib import check_all, read_draws, read_meta


class DrawHistoryTest(unittest.TestCase):
    def test_complete_history(self):
        draws = read_draws()
        self.assertTrue(draws)
        self.assertEqual(check_all(draws, start=1), [])
        self.assertEqual(draws[-1]['r'], read_meta()['latest'])

"""fetch_latest.py のテスト（ネットワークなし）。 python -m unittest discover -s tests"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "fetch_latest.py"
CSV = ROOT / "tests" / "fixtures" / "paypay_miniloto_20261205.csv"  # 第1313〜1415回
BEFORE_DEADLINE = "2026-12-09T20:59:00+09:00"  # 第1416回(12/8)の翌日21時の直前
AFTER_DEADLINE = "2026-12-09T21:00:00+09:00"


class FetchLatestTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        # CSVの収録範囲に合わせ、週次更新後も同じ履歴で検証する。
        draws = json.loads((ROOT / "data" / "draws.json").read_text())
        history = [x for x in draws if x["r"] <= 1415]
        self.assertEqual(history[-1]["r"], 1415)
        (self.dir / "draws.json").write_text(json.dumps(history))
        (self.dir / "meta.json").write_text(json.dumps({"latest": 1415}))

    def tearDown(self):
        shutil.rmtree(self.dir)

    def drop_last(self, k: int):
        p = self.dir / "draws.json"
        p.write_text(json.dumps(json.loads(p.read_text())[:-k]))

    def csv_with(self, old: str, new: str) -> Path:
        t = CSV.read_bytes().decode("cp932")
        self.assertIn(old, t)
        p = self.dir / "src.csv"
        p.write_bytes(t.replace(old, new).encode("cp932"))
        return p

    def run_fetch(self, src: Path = CSV, now: str = BEFORE_DEADLINE):
        r = subprocess.run([sys.executable, str(SCRIPT), "--data-dir", str(self.dir),
                            "--source-file", str(src), "--now", now],
                           capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def draws(self):
        return json.loads((self.dir / "draws.json").read_text())

    def test_no_new_before_deadline_is_ok(self):
        code, out = self.run_fetch()
        self.assertEqual(code, 0, out)
        self.assertIn("新しい回なし", out)

    def test_no_new_after_deadline_fails(self):
        code, out = self.run_fetch(now=AFTER_DEADLINE)
        self.assertEqual(code, 1, out)

    def test_adds_new_round(self):
        self.drop_last(2)
        code, out = self.run_fetch()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.draws()[-1], {"r": 1415, "d": "20261201", "n": [13, 14, 22, 24, 31], "b": 30})
        meta = json.loads((self.dir / "meta.json").read_text())
        self.assertEqual(meta["latest"], 1415)
        self.assertIn("第1414〜1415回を追加", meta["note"])
        self.assertIn("1ソースのみ", meta["note"])
        self.assertTrue(meta["updatedAt"].endswith("+09:00"))

    def assert_rejected(self, src: Path):
        self.drop_last(1)
        before = (self.dir / "draws.json").read_bytes()
        code, out = self.run_fetch(src)
        self.assertEqual(code, 1, out)
        self.assertEqual((self.dir / "draws.json").read_bytes(), before, "失敗時は書き込まない")

    def test_rejects_bonus_in_main(self):
        self.assert_rejected(self.csv_with('"31","30","19,698,700"', '"31","13","19,698,700"'))

    def test_rejects_non_tuesday(self):
        self.assert_rejected(self.csv_with('"2026/12/01"', '"2026/12/02"'))

    def test_rejects_out_of_range(self):
        self.assert_rejected(self.csv_with('"13","14","22","24","31","30"', '"13","14","22","24","32","30"'))

    def test_rejects_duplicate_main(self):
        self.assert_rejected(self.csv_with('"13","14","22","24","31","30"', '"13","14","22","22","31","30"'))

    def test_rejects_mismatch_with_existing(self):
        self.assert_rejected(self.csv_with('"02","10","11","24","31","03"', '"02","10","12","24","31","03"'))

    def test_rejects_gap(self):
        self.drop_last(1)
        t = CSV.read_bytes().decode("cp932").splitlines()
        p = self.dir / "src.csv"
        self.drop_last(1)  # 既存は第1413回まで
        p.write_bytes("\n".join(l for l in t if not l.startswith("第1414回")).encode("cp932"))
        code, out = self.run_fetch(p)
        self.assertEqual(code, 1, out)
        self.assertIn("連続していない", out)

    def test_rejects_html(self):
        p = self.dir / "src.csv"
        p.write_bytes(b"<html>maintenance</html>")
        code, out = self.run_fetch(p)
        self.assertEqual(code, 1, out)


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""claude.ai版 miniloto.html の `const RAW="..."` を data/draws.json に変換する（一度きりの移行用）。

使い方:
    python scripts/convert_raw.py src/miniloto-original.html

出力:
    data/draws.json  … 1回分1オブジェクトの配列、1行1件
    data/meta.json   … updatedAt / latest / note
"""
from __future__ import annotations

import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from drawlib import DATA_DIR, check_all, write_draws, write_meta  # noqa: E402

JST = timezone(timedelta(hours=9))


def parse_raw(html: str) -> list[dict]:
    m = re.search(r'const RAW="([^"]*)"', html)
    if not m:
        raise SystemExit("RAW が見つからない")
    out = []
    for rec in m.group(1).split(";"):
        a = [int(x) for x in rec.split(",")]
        if len(a) != 8:
            raise SystemExit(f"項目数が8でない: {rec}")
        out.append({"r": a[0], "d": f"{a[1]:08d}", "n": sorted(a[2:7]), "b": a[7]})
    return out


def main() -> int:
    src = Path(sys.argv[1] if len(sys.argv) > 1 else "src/miniloto-original.html")
    draws = parse_raw(src.read_text(encoding="utf-8"))
    errors = check_all(draws, start=1)
    print(f"件数: {len(draws)}")
    print(f"回号: {draws[0]['r']}〜{draws[-1]['r']}")
    if len(draws) != 1415:
        errors.append(f"件数が1415ではない: {len(draws)}")
    if errors:
        print("検証NG:")
        for e in errors:
            print("  -", e)
        return 1
    print("検証OK: 回号連続 / 本数字5個 1〜31 重複なし / ボーナス 1〜31 本数字と重複なし / 日付は前回より後")
    write_draws(draws)
    write_meta(
        {
            "updatedAt": datetime.now(JST).isoformat(timespec="seconds"),
            "latest": draws[-1]["r"],
            "note": f"claude.ai版の内蔵データ（第1回〜第{draws[-1]['r']}回）から移行",
        }
    )
    print(f"書き出し: {DATA_DIR / 'draws.json'} / {DATA_DIR / 'meta.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

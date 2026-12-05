"""draws.json / meta.json の読み書きと検証（convert_raw.py と fetch_latest.py で共用）。"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DRAWS = DATA_DIR / "draws.json"
META = DATA_DIR / "meta.json"


def to_date(d: str) -> date:
    return date(int(d[:4]), int(d[4:6]), int(d[6:8]))


def check_one(x: dict) -> list[str]:
    """1回分の形式チェック。問題があればメッセージのリストを返す。"""
    e = []
    r = x.get("r")
    tag = f"第{r}回"
    if not isinstance(r, int) or r < 1:
        e.append(f"{tag}: 回号が不正")
    d = x.get("d")
    if not (isinstance(d, str) and len(d) == 8 and d.isdigit()):
        e.append(f"{tag}: 日付の形式が不正 ({d!r})")
    else:
        try:
            to_date(d)
        except ValueError:
            e.append(f"{tag}: 存在しない日付 ({d})")
    n = x.get("n")
    if not (isinstance(n, list) and len(n) == 5 and all(isinstance(v, int) for v in n)):
        e.append(f"{tag}: 本数字が5個の整数でない ({n!r})")
    else:
        if any(not 1 <= v <= 31 for v in n):
            e.append(f"{tag}: 本数字が1〜31の範囲外 ({n})")
        if len(set(n)) != 5:
            e.append(f"{tag}: 本数字が重複 ({n})")
    b = x.get("b")
    if not isinstance(b, int) or not 1 <= b <= 31:
        e.append(f"{tag}: ボーナスが1〜31の範囲外 ({b!r})")
    elif isinstance(n, list) and b in n:
        e.append(f"{tag}: ボーナスが本数字と重複 ({b})")
    return e


def check_all(draws: list[dict], start: int | None = None, prev: dict | None = None,
              require_tuesday: bool = False) -> list[str]:
    """列全体のチェック：各回の形式、回号の連続、日付が前回より後（任意で火曜日）。"""
    errors: list[str] = []
    last = prev
    expect = start if start is not None else (prev["r"] + 1 if prev else None)
    for x in draws:
        errs = check_one(x)
        errors += errs
        if errs:
            last = x
            if expect is not None:
                expect += 1
            continue
        if expect is not None and x["r"] != expect:
            errors.append(f"回号が連続していない: 第{expect}回のはずが第{x['r']}回")
        expect = x["r"] + 1
        dd = to_date(x["d"])
        if require_tuesday and dd.weekday() != 1:
            errors.append(f"第{x['r']}回: 抽せん日 {x['d']} が火曜日ではない")
        if last and not check_one(last) and dd <= to_date(last["d"]):
            errors.append(f"第{x['r']}回: 抽せん日 {x['d']} が前回 {last['d']} より後になっていない")
        last = x
    return errors


def read_draws() -> list[dict]:
    return json.loads(DRAWS.read_text(encoding="utf-8"))


def write_draws(draws: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps({"r": x["r"], "d": x["d"], "n": x["n"], "b": x["b"]}, separators=(",", ":"))
             for x in draws]
    DRAWS.write_text("[\n" + ",\n".join(lines) + "\n]\n", encoding="utf-8")


def read_meta() -> dict:
    try:
        return json.loads(META.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def write_meta(meta: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    META.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

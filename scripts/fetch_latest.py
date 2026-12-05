#!/usr/bin/env python3
"""ミニロトの最新当せん番号を取得して data/draws.json / data/meta.json を更新する。

取得元（2026-12-05 に調査して決定）
------------------------------------
* PayPay銀行「当せん番号の分析（ミニロト）」ページ
  https://www.paypay-bank.co.jp/lottery/analysis/miniloto.html
  の「CSVダウンロード」リンク先：
  https://login.paypay-bank.co.jp/lottery/co/minilotojnb.csv
  - CP932（Shift_JIS）の CSV。直近約100回分、新しい回が上。
  - 列：回号("第1415回"), 抽せん日("2026/12/01"), 曜日, 本数字1〜5, ボーナス, 1〜4等の金額・口数
  - 調査時点で第1313〜1415回の103行すべてが draws.json と一致した。

【1ソースのみ】
  みずほ銀行（www.mizuhobank.co.jp）は、調査した環境から全ページが
  Akamai の 403 Access Denied になり、データURLを特定できなかった。
  推測でURLを決め打ちしない方針のため、みずほは使っていない。
  宝くじ公式サイト（takarakuji-official.jp）は当せん番号を掲載しておらず、
  ロトの当せん番号はみずほ銀行へリンクしているだけだった。
  → 本数字・ボーナスは PayPay銀行 CSV の1ソースのみで採用している。
     そのことを meta.json の note にも書く。

終了コード
----------
0: 追加あり / まだ取り込む時期ではない（新しい回なしで期限前）
1: 取得失敗・形式異常・検証NG（何も書き込まない）/ 期限（次回抽せん日の翌日21時JST）を過ぎても新しい回がない
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import drawlib  # noqa: E402

JST = timezone(timedelta(hours=9))
SOURCE_NAME = "PayPay銀行CSV"
SOURCE_URL = "https://login.paypay-bank.co.jp/lottery/co/minilotojnb.csv"
UA = "Mozilla/5.0 (compatible; miniloto-predictor/1.0; +https://github.com/)"
SINGLE_SOURCE_NOTE = "取得元はPayPay銀行CSVの1ソースのみ（みずほ銀行は取得不可のため照合なし）"


class FetchError(Exception):
    pass


def fetch_bytes(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/csv,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            if res.status != 200:
                raise FetchError(f"HTTP {res.status}: {url}")
            return res.read()
    except FetchError:
        raise
    except Exception as e:  # URLError, HTTPError, timeout など
        raise FetchError(f"{url} の取得に失敗: {e}") from e


def parse_paypay_csv(raw: bytes) -> list[dict]:
    """PayPay銀行CSVを [{"r","d","n","b"}] に変換（回号の昇順）。形式が想定と違えば FetchError。"""
    try:
        text = raw.decode("cp932")
    except UnicodeDecodeError as e:
        raise FetchError(f"CSVをCP932として読めない: {e}") from e
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or not rows[0] or rows[0][0].strip() != "回号":
        raise FetchError(f"CSVのヘッダーが想定と違う: {rows[0][:3] if rows else '(空)'}")
    out = []
    for i, a in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in a):
            continue
        try:
            r = int(a[0].strip().removeprefix("第").removesuffix("回"))
            y, m, d = (int(v) for v in a[1].strip().split("/"))
            n = [int(v) for v in a[3:8]]
            b = int(a[8])
        except (ValueError, IndexError) as e:
            raise FetchError(f"CSV {i}行目を読めない: {a[:9]} ({e})") from e
        out.append({"r": r, "d": f"{y:04d}{m:02d}{d:02d}", "n": sorted(n), "b": b})
    if not out:
        raise FetchError("CSVにデータ行がない")
    out.sort(key=lambda x: x["r"])
    return out


def deadline_for(latest: dict) -> datetime:
    """次回抽せん日（最新回の7日後）の翌日21時 JST。"""
    d = drawlib.to_date(latest["d"]) + timedelta(days=8)
    return datetime(d.year, d.month, d.day, 21, 0, tzinfo=JST)


def run(now: datetime, source_bytes: bytes | None = None) -> int:
    draws = drawlib.read_draws()
    pre = drawlib.check_all(draws, start=1)
    if pre:
        print("既存の draws.json が壊れている:", *pre[:10], sep="\n  - ")
        return 1
    latest = draws[-1]
    print(f"既存データ: 第1回〜第{latest['r']}回（{latest['d']}）")

    try:
        raw = source_bytes if source_bytes is not None else fetch_bytes(SOURCE_URL)
        fetched = parse_paypay_csv(raw)
    except FetchError as e:
        print(f"[NG] {SOURCE_NAME}: {e}")
        return 1
    print(f"{SOURCE_NAME}: 第{fetched[0]['r']}回〜第{fetched[-1]['r']}回（{len(fetched)}件）")

    # 取得元の健全性チェック：既存と重なる回は完全一致しているはず
    have = {x["r"]: x for x in draws}
    mismatch = [x for x in fetched if x["r"] in have and have[x["r"]] != x]
    if mismatch:
        for x in mismatch[:5]:
            print(f"[NG] 既存と不一致 第{x['r']}回: 取得={x} 既存={have[x['r']]}")
        print("取得元のデータが既存と食い違うので、何も書き込まない。")
        return 1

    new = [x for x in fetched if x["r"] > latest["r"]]
    if new:
        errors = drawlib.check_all(new, prev=latest, require_tuesday=True)
        if errors:
            print("[NG] 新しい回の検証に失敗。何も書き込まない:", *errors, sep="\n  - ")
            return 1
        drawlib.write_draws(draws + new)
        rs = [x["r"] for x in new]
        what = f"第{rs[0]}回を追加" if len(rs) == 1 else f"第{rs[0]}〜{rs[-1]}回を追加"
        drawlib.write_meta({
            "updatedAt": now.astimezone(JST).isoformat(timespec="seconds"),
            "latest": rs[-1],
            "note": f"{what}（{SINGLE_SOURCE_NOTE}）",
        })
        for x in new:
            print(f"[追加] 第{x['r']}回 {x['d']} {x['n']} ({x['b']})")
        return 0

    dl = deadline_for(latest)
    if now >= dl:
        print(f"[NG] 新しい回なし。期限 {dl.isoformat()} を過ぎても第{latest['r'] + 1}回が取れていない。")
        return 1
    print(f"新しい回なし（第{latest['r'] + 1}回の取り込み期限 {dl.isoformat()} より前なので正常終了）。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--source-file", help="取得の代わりにこのCSVファイルを読む（テスト用）")
    ap.add_argument("--data-dir", help="data/ の代わりに使うディレクトリ（テスト用）")
    ap.add_argument("--now", help="現在時刻を上書き（ISO8601、テスト用）")
    args = ap.parse_args()
    if args.data_dir:
        drawlib.DATA_DIR = Path(args.data_dir)
        drawlib.DRAWS = drawlib.DATA_DIR / "draws.json"
        drawlib.META = drawlib.DATA_DIR / "meta.json"
    now = datetime.fromisoformat(args.now) if args.now else datetime.now(JST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=JST)
    src = Path(args.source_file).read_bytes() if args.source_file else None
    return run(now, src)


if __name__ == "__main__":
    sys.exit(main())

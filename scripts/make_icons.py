#!/usr/bin/env python3
"""PWA用アイコン（赤背景＋白いボール）を標準ライブラリだけで生成する。

出力: icons/icon-192.png, icons/icon-512.png, icons/apple-touch-icon.png(180px)
ボールは中心から半径36%に収めているので、maskable（丸く切り抜かれる端末）でも欠けない。
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RED = (0xC8, 0x10, 0x2E)
SS = 4  # スーパーサンプリング（縁をなめらかにする）


def ball_color(nx: float, ny: float) -> tuple[float, float, float]:
    """ボール上の点（-1..1 の正規化座標）の色。左上にハイライト、右下へ少し影。"""
    hx, hy = nx + 0.34, ny + 0.44
    h = (hx * hx + hy * hy) ** 0.5
    t = min(max((h - 0.25) / 1.45, 0.0), 1.0)  # 0=白 → 1=縁の影
    c0, c1 = (255, 255, 255), (0xC9, 0xB3, 0xA6)
    mid = (0xF4, 0xE9, 0xE1)
    if t < 0.45:
        k = t / 0.45
        return tuple(c0[i] + (mid[i] - c0[i]) * k for i in range(3))
    k = (t - 0.45) / 0.55
    return tuple(mid[i] + (c1[i] - mid[i]) * k for i in range(3))


def render(size: int) -> bytes:
    cx = cy = size / 2
    R = size * 0.36
    rows = []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            acc = [0.0, 0.0, 0.0]
            for sy in range(SS):
                for sx in range(SS):
                    px = x + (sx + 0.5) / SS
                    py = y + (sy + 0.5) / SS
                    nx, ny = (px - cx) / R, (py - cy) / R
                    if nx * nx + ny * ny <= 1:
                        c = ball_color(nx, ny)
                    else:
                        # ボールの下に落ちる薄い影
                        sx2, sy2 = (px - cx) / R, (py - cy - R * 0.08) / R
                        c = tuple(v * 0.82 for v in RED) if sx2 * sx2 + sy2 * sy2 <= 1 else RED
                    for i in range(3):
                        acc[i] += c[i]
            row += bytes(int(round(v / (SS * SS))) for v in acc)
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def main() -> None:
    out = ROOT / "icons"
    out.mkdir(exist_ok=True)
    for name, size in (("icon-192.png", 192), ("icon-512.png", 512), ("apple-touch-icon.png", 180)):
        (out / name).write_bytes(render(size))
        print("wrote", out / name)


if __name__ == "__main__":
    main()

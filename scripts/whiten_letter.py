#!/usr/bin/env python3
"""お手紙の切り抜きの紙を白にそろえる（2026-12-19）. 返信ページ（tool/index.html の paperToWhite）と同じ計算.

ワールドの便箋は光りすぎないよう灰色なので、撮った写真の紙も灰色になる。掲示板はさらに 72% に暗くして表示するので、
そのままだと二重に暗い。各色の明るい側 95% の値を 248 に合わせる（倍率は 1.9 まで）。

  python scripts/whiten_letter.py src/letter_002.png [...]     # 上書きする。そのあと add_reply.py build
"""
import sys

import numpy as np
from PIL import Image


def whiten(im):
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    for c in range(3):
        ch = a[..., c].ravel()[::4].astype(np.uint8)
        hist = np.bincount(ch, minlength=256)
        k = int(np.searchsorted(np.cumsum(hist), len(ch) * 0.95))
        g = min(1.9, 248 / k) if k > 60 else 1.0
        if g > 1.01:
            a[..., c] = np.minimum(255, a[..., c] * g)
    return Image.fromarray(a.astype(np.uint8))


if __name__ == "__main__":
    for p in sys.argv[1:]:
        whiten(Image.open(p)).save(p)
        print("whitened", p)

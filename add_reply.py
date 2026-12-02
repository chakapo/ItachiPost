#!/usr/bin/env python3
"""イタチ郵便局: index.json にお返事を1行足す.

使い方:
  python add_reply.py 3 "表示名" public              # replies/reply_003.png を置いてから
  python add_reply.py 3 "表示名" dm --image 返事.png  # 画像をコピーして reply_003.png にする
  python add_reply.py 3 "表示名" public --date 2026-12-10
  python add_reply.py next                           # 次の空きスロット番号
  python add_reply.py list                           # 登録済みの一覧
  python add_reply.py remove 3                       # index.json から外す（画像は消さない）

同じ表示名に 7 日以内のお返事があると警告して止まります（--force で無視）。
既に使っているスロットも --force なしでは上書きしません。
"""
import argparse
import datetime
import json
import shutil
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INDEX = ROOT / "index.json"
REPLIES = ROOT / "replies"
SLOTS = 200          # Unity の PostReplyLoader の slotCount と同じにする
MAX_SIZE = 2048      # VRChat Image Loading の上限
DAYS = 7


def load():
    if not INDEX.exists():
        return {"version": 1, "replies": []}
    with INDEX.open(encoding="utf-8") as f:
        return json.load(f)


def save(data):
    # 1 行 1 件にして、git の差分を読みやすくする
    lines = ["{", '  "version": %d,' % data.get("version", 1), '  "replies": [']
    rs = sorted(data["replies"], key=lambda r: r["slot"])
    for i, r in enumerate(rs):
        lines.append("    " + json.dumps(r, ensure_ascii=False) + ("," if i < len(rs) - 1 else ""))
    lines += ["  ]", "}", ""]
    INDEX.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def slot_png(slot):
    return REPLIES / ("reply_%03d.png" % slot)


def cmd_next(data):
    used = {r["slot"] for r in data["replies"]}
    for s in range(SLOTS):
        if s not in used and not slot_png(s).exists():
            print(s)
            return 0
    print("空きスロットがありません（%d 個とも使用中）" % SLOTS)
    return 1


def cmd_list(data):
    for r in sorted(data["replies"], key=lambda r: (r.get("date", ""), r["slot"])):
        mark = "" if slot_png(r["slot"]).exists() else "  ← 画像なし!"
        print("%03d  %-6s  %s  %s%s" % (r["slot"], r.get("type", ""), r.get("date", ""), r.get("to", ""), mark))
    return 0


def cmd_remove(data, slot):
    before = len(data["replies"])
    data["replies"] = [r for r in data["replies"] if r["slot"] != slot]
    if len(data["replies"]) == before:
        print("スロット %d は index.json にありません" % slot)
        return 1
    save(data)
    print("スロット %d を index.json から外しました（replies/ の画像は残っています）" % slot)
    return 0


def cmd_add(data, a):
    if not 0 <= a.slot < SLOTS:
        sys.exit("スロットは 0〜%d です" % (SLOTS - 1))
    if a.type not in ("public", "dm"):
        sys.exit('種類は public か dm です')
    name = a.to.strip()
    if not name:
        sys.exit("表示名が空です")
    date = a.date or datetime.date.today().isoformat()
    try:
        d = datetime.date.fromisoformat(date)
    except ValueError:
        sys.exit("日付は 2026-12-10 の形で書いてください")

    problems = []
    if any(r["slot"] == a.slot for r in data["replies"]):
        problems.append("スロット %d は index.json で使用中です" % a.slot)
    for r in data["replies"]:
        if r.get("to", "").strip() != name or not r.get("date"):
            continue
        try:
            gap = abs((d - datetime.date.fromisoformat(r["date"])).days)
        except ValueError:
            continue
        if gap < DAYS:
            problems.append("「%s」さんには %s にもお返事しています（%d 日差、スロット %d）" % (name, r["date"], gap, r["slot"]))
    if problems and not a.force:
        print("\n".join("  ! " + p for p in problems))
        sys.exit("止めました。それでも追加するなら --force を付けてください")

    dst = slot_png(a.slot)
    if a.image:
        src = Path(a.image)
        if not src.exists():
            sys.exit("画像がありません: %s" % src)
        if dst.exists() and not a.force:
            sys.exit("%s が既にあります（上書きするなら --force）" % dst.name)
        REPLIES.mkdir(exist_ok=True)
        shutil.copyfile(src, dst)
    if not dst.exists():
        sys.exit("%s がありません。先に画像を置くか --image で指定してください" % dst.relative_to(ROOT))
    size = png_size(dst)
    if size is None:
        sys.exit("%s は PNG ではありません" % dst.name)
    if max(size) > MAX_SIZE:
        sys.exit("%s は %dx%d です。VRChat は %d px までしか読めません。縮小してください" % (dst.name, size[0], size[1], MAX_SIZE))

    data["replies"] = [r for r in data["replies"] if r["slot"] != a.slot]
    data["replies"].append({"slot": a.slot, "to": name, "type": a.type, "date": date})
    save(data)
    print("追加しました: スロット %d / %s / %s / %s（%dx%d）" % (a.slot, name, a.type, date, size[0], size[1]))
    if a.type == "dm":
        print("  ※ DM の画像も GitHub 上では誰でも見られます。Discord の非公開チャンネルにも同じ画像を送ってください")
    print("次は: git add -A && git commit -m \"reply %03d\" && git push" % a.slot)
    return 0


def main():
    argv = sys.argv[1:]
    data = load()
    if argv[:1] == ["next"]:
        return cmd_next(data)
    if argv[:1] == ["list"]:
        return cmd_list(data)
    if argv[:1] == ["remove"] and len(argv) == 2:
        return cmd_remove(data, int(argv[1]))
    p = argparse.ArgumentParser(description="index.json にお返事を足す")
    p.add_argument("slot", type=int)
    p.add_argument("to", help="相手の VRChat 表示名（完全一致）")
    p.add_argument("type", help="public か dm")
    p.add_argument("--date", help="既定は今日 (YYYY-MM-DD)")
    p.add_argument("--image", help="この PNG を replies/reply_NNN.png にコピーする")
    p.add_argument("--force", action="store_true", help="7日ルール・使用中スロットの警告を無視")
    return cmd_add(data, p.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())

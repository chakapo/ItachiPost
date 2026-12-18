#!/usr/bin/env python3
"""イタチ郵便局: お手紙とお返事を1組足して、掲示板のページ画像を作り直す（2026-12-18 からのページ方式）.

使い方:
  python add_reply.py add "表示名" --letter 手紙.png --reply 返事.png   # 1組足す
  python add_reply.py add "表示名" --letter a.png --reply b.png --date 2026-12-20
  python add_reply.py list                                             # 登録済みの一覧
  python add_reply.py remove 3                                         # 番号 3 の組を外す（元画像は src/ に残る）
  python add_reply.py pin 3 / unpin 3                                  # ピン留め（表示数の上限を超えても掲示板に残す）
  python add_reply.py build                                            # ページ画像と index.json を作り直すだけ

仕組み:
  - entries.json が元帳です（ワールドは読みません）。元画像は src/letter_NNN.png / src/reply_NNN.png にコピーされます。
  - 古い順に 3 組ずつ 1 ページにして、pages/page_000.png（2048x2046）を作ります。
    1 ページの中は上から 1 組目・2 組目・3 組目の帯で、各帯の左半分が手紙、右半分が返事（それぞれ 1024x682）。
  - index.json はワールドが読む目次です。中身が変わったページは rev が 1 増え、ワールドが読み直します。

同じ表示名に 7 日以内のお返事があると警告して止まります（--force で無視）。

表示数（2026-12-18）: 掲示板に載るのは「新しい順に SHOW 組」＋「ピン留めした組」だけ。
それより古い組は entries.json と src/ に残り、ページ画像からだけ外れます（unpin や上限変更で戻せます）。
"""
import argparse
import datetime
import hashlib
import io
import json
import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
ENTRIES = ROOT / "entries.json"
INDEX = ROOT / "index.json"
SRC = ROOT / "src"
PAGES = ROOT / "pages"
PER_PAGE = 3          # Unity の PostReplyBoard / PostReplyLoader と同じ
SLOTS = 200           # Unity の PostReplyLoader の slotCount と同じ（= ページ数の上限）
CELL_W, CELL_H = 1024, 682
PAGE_W, PAGE_H = CELL_W * 2, CELL_H * PER_PAGE   # 2048 x 2046（VRChat の上限 2048 以内）
PAD = 14              # セルの内側の余白（隣のセルがにじまないように）
DAYS = 7
SHOW = 15             # 掲示板に載せる新しい組の数（ピン留めは別枠）


# ------------------------------------------------------------------ data
def load():
    if not ENTRIES.exists():
        return {"version": 2, "next_id": 0, "entries": [], "pages": []}
    with ENTRIES.open(encoding="utf-8") as f:
        return json.load(f)


def save(data):
    lines = ["{", '  "version": 2,', '  "next_id": %d,' % data["next_id"], '  "entries": [']
    es = data["entries"]
    for i, e in enumerate(es):
        lines.append("    " + json.dumps(e, ensure_ascii=False) + ("," if i < len(es) - 1 else ""))
    lines += ["  ],", '  "pages": [']
    ps = data["pages"]
    for i, p in enumerate(ps):
        lines.append("    " + json.dumps(p, ensure_ascii=False) + ("," if i < len(ps) - 1 else ""))
    lines += ["  ]", "}", ""]
    ENTRIES.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def ordered(data):
    return sorted(data["entries"], key=lambda e: (e["date"], e["id"]))


# ------------------------------------------------------------------ images
def fit_into(page, src_path, x0, y0):
    """src を CELL の内側（余白 PAD）に縦横比を保って収め、中央に置く."""
    im = Image.open(src_path).convert("RGBA")
    bw, bh = CELL_W - PAD * 2, CELL_H - PAD * 2
    s = min(bw / im.width, bh / im.height)
    w, h = max(1, round(im.width * s)), max(1, round(im.height * s))
    im = im.resize((w, h), Image.LANCZOS)
    bg = Image.new("RGBA", (w, h), (255, 255, 255, 255))   # 透明部分は白に
    bg.alpha_composite(im)
    page.paste(bg.convert("RGB"), (x0 + (CELL_W - w) // 2, y0 + (CELL_H - h) // 2))


def render_page(entries):
    page = Image.new("RGB", (PAGE_W, PAGE_H), (255, 255, 255))
    for k, e in enumerate(entries):
        y = k * CELL_H
        fit_into(page, ROOT / e["letter"], 0, y)
        fit_into(page, ROOT / e["reply"], CELL_W, y)
    buf = io.BytesIO()
    page.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def visible(data):
    """新しい SHOW 組 + ピン留め. 古い順に並べて返す."""
    es = ordered(data)
    plain = [e for e in es if not e.get("pinned")]
    keep = {e["id"] for e in plain[-SHOW:]} | {e["id"] for e in es if e.get("pinned")}
    return [e for e in es if e["id"] in keep]


def build(data):
    es = visible(data)
    pages = [es[i:i + PER_PAGE] for i in range(0, len(es), PER_PAGE)]
    if len(pages) > SLOTS:
        sys.exit("ページが %d を超えました。Unity の slotCount と SLOTS を増やしてください" % SLOTS)
    PAGES.mkdir(exist_ok=True)
    old = data.get("pages", [])
    new_meta, index_pages, changed = [], [], []
    for i, group in enumerate(pages):
        png = render_page(group)
        sha = hashlib.sha1(png).hexdigest()
        rev = old[i]["rev"] if i < len(old) else 0
        path = PAGES / ("page_%03d.png" % i)
        if i >= len(old) or old[i].get("sha") != sha or not path.exists():
            rev += 1
            path.write_bytes(png)
            changed.append(i)
        new_meta.append({"rev": rev, "sha": sha})
        index_pages.append({"rev": rev, "entries": [{"to": e["to"], "date": e["date"]} for e in group]})
    # pages that no longer exist: delete the image but keep the rev, so a page that comes back gets a NEW rev
    # (a player still in the world may hold the old picture under the old rev)
    for i in range(len(pages), len(old)):
        p = PAGES / ("page_%03d.png" % i)
        if p.exists():
            p.unlink()
        new_meta.append({"rev": old[i]["rev"], "sha": None})
    data["pages"] = new_meta
    save(data)
    lines = ["{", '  "version": 2,', '  "pages": [']
    for i, p in enumerate(index_pages):
        lines.append("    " + json.dumps(p, ensure_ascii=False) + ("," if i < len(index_pages) - 1 else ""))
    lines += ["  ]", "}", ""]
    INDEX.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    hidden = len(data["entries"]) - len(es)
    print("ページ %d 枚（%d 組%s）。描き直したページ: %s" % (len(pages), len(es), "、表示外 %d 組" % hidden if hidden else "",
                                                ", ".join("page_%03d" % i for i in changed) or "なし"))


# ------------------------------------------------------------------ commands
def cmd_add(data, a):
    name = a.to.strip()
    if not name:
        sys.exit("表示名が空です")
    date = a.date or datetime.date.today().isoformat()
    try:
        d = datetime.date.fromisoformat(date)
    except ValueError:
        sys.exit("日付は 2026-12-20 の形で書いてください")
    for label, p in (("手紙", a.letter), ("返事", a.reply)):
        if not Path(p).exists():
            sys.exit("%sの画像がありません: %s" % (label, p))
        try:
            with Image.open(p) as im:
                im.verify()
        except Exception:
            sys.exit("%sの画像を開けません: %s" % (label, p))

    problems = []
    for e in data["entries"]:
        if e["to"].strip() != name:
            continue
        gap = abs((d - datetime.date.fromisoformat(e["date"])).days)
        if gap < DAYS:
            problems.append("「%s」さんには %s にもお返事しています（%d 日差、番号 %d）" % (name, e["date"], gap, e["id"]))
    if problems and not a.force:
        print("\n".join("  ! " + p for p in problems))
        sys.exit("止めました。それでも追加するなら --force を付けてください")

    n = data["next_id"]
    SRC.mkdir(exist_ok=True)
    letter = "src/letter_%03d.png" % n
    reply = "src/reply_%03d.png" % n
    for src, dst in ((a.letter, letter), (a.reply, reply)):
        if Path(src).suffix.lower() == ".png":
            shutil.copyfile(src, ROOT / dst)
        else:
            Image.open(src).save(ROOT / dst, "PNG")
    e = {"id": n, "to": name, "date": date, "letter": letter, "reply": reply}
    if a.msg:
        e["msg"] = a.msg              # Discord のメッセージ ID（返信ページが返信済みの判定に使う）
    data["entries"].append(e)
    data["next_id"] = n + 1
    print("追加しました: 番号 %d / %s / %s" % (n, name, date))
    build(data)
    print('次は: git add -A && git commit -m "reply %03d" && git push' % n)
    return 0


def cmd_list(data):
    es = ordered(data)
    shown = [e["id"] for e in visible(data)]
    for e in es:
        miss = [k for k in ("letter", "reply") if not (ROOT / e[k]).exists()]
        if e["id"] in shown:
            i = shown.index(e["id"]); where = "p%03d-%d" % (i // PER_PAGE, i % PER_PAGE + 1)
        else:
            where = "表示外"
        print("%-7s 番号 %03d  %s  %s%s%s" % (where, e["id"], e["date"], e["to"], "  [ピン]" if e.get("pinned") else "",
                                           "  ← 画像なし: " + ",".join(miss) if miss else ""))
    if not es:
        print("（まだありません）")
    return 0


def cmd_remove(data, n):
    before = len(data["entries"])
    data["entries"] = [e for e in data["entries"] if e["id"] != n]
    if len(data["entries"]) == before:
        print("番号 %d はありません" % n)
        return 1
    print("番号 %d を外しました（src/ の元画像は残っています）" % n)
    build(data)
    return 0


def cmd_redo(data, a):
    """送ったお返事を描き直した画像に差し替える（番号・日付・並び順はそのまま）。"""
    for e in data["entries"]:
        if e["id"] == a.id:
            break
    else:
        print("番号 %d はありません" % a.id)
        return 1
    if not Path(a.reply).exists():
        sys.exit("返事の画像がありません: %s" % a.reply)
    with Image.open(a.reply) as im:
        im.verify()
    dst = ROOT / e["reply"]
    if Path(a.reply).suffix.lower() == ".png":
        shutil.copyfile(a.reply, dst)
    else:
        Image.open(a.reply).save(dst, "PNG")
    if a.to and a.to.strip():
        e["to"] = a.to.strip()
    print("番号 %d のお返事を差し替えました / %s" % (e["id"], e["to"]))
    build(data)
    return 0


def cmd_pin(data, n, on):
    for e in data["entries"]:
        if e["id"] == n:
            if on:
                e["pinned"] = True
            else:
                e.pop("pinned", None)
            print("番号 %d を%sしました" % (n, "ピン留め" if on else "ピン留め解除"))
            build(data)
            return 0
    print("番号 %d はありません" % n)
    return 1


def main():
    p = argparse.ArgumentParser(description="イタチ郵便局: お手紙とお返事のページ画像を作る")
    sub = p.add_subparsers(dest="cmd", required=True)
    pa = sub.add_parser("add", help="1組足す")
    pa.add_argument("to", help="相手の VRChat 表示名")
    pa.add_argument("--letter", required=True, help="お手紙の画像（スクショを便箋の部分で切り抜いたもの）")
    pa.add_argument("--reply", required=True, help="お返事の画像")
    pa.add_argument("--date", help="既定は今日 (YYYY-MM-DD)")
    pa.add_argument("--force", action="store_true", help="7日ルールの警告を無視")
    pa.add_argument("--msg", help="Discord のメッセージ ID（返信ページ用）")
    sub.add_parser("list", help="一覧")
    pr = sub.add_parser("remove", help="1組外す")
    pr.add_argument("id", type=int)
    for c in ("pin", "unpin"):
        pp = sub.add_parser(c, help="ピン留め" if c == "pin" else "ピン留め解除")
        pp.add_argument("id", type=int)
    pd = sub.add_parser("redo", help="送ったお返事を差し替える")
    pd.add_argument("id", type=int)
    pd.add_argument("--reply", required=True, help="新しいお返事の画像")
    pd.add_argument("--to", help="宛名も直すとき")
    sub.add_parser("build", help="ページ画像と index.json を作り直す")
    a = p.parse_args()
    data = load()
    if a.cmd == "add":
        return cmd_add(data, a)
    if a.cmd == "list":
        return cmd_list(data)
    if a.cmd == "remove":
        return cmd_remove(data, a.id)
    if a.cmd == "redo":
        return cmd_redo(data, a)
    if a.cmd in ("pin", "unpin"):
        return cmd_pin(data, a.id, a.cmd == "pin")
    build(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())

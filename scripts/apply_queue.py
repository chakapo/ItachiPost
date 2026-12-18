#!/usr/bin/env python3
"""イタチ郵便局: 返信ページ（tool/）が queue/ に置いた依頼を add_reply.py で処理する（2026-12-18, GitHub Actions 用）.

依頼 = queue/<qid>.json（＋画像 queue/<qid>_letter.png / queue/<qid>_reply.png）:
  {"op": "add",   "id": "<投稿ID>", "msg": "<DiscordメッセージID>", "name": "宛名", "notify": true}
  {"op": "redo",  "id": "<投稿ID>", "name": "宛名"}
  {"op": "pin" | "unpin", "entry": 番号}
  {"op": "remove", "entry": 番号}        掲示板から消す（src/ の画像も消す。その投稿は返信ページで「未返信」に戻る）
処理できた依頼は消す。失敗した依頼は queue/failed/<qid>.json に理由を付けて残す（返信ページが表示する）。
最後に git commit + push し、add で notify の依頼には Discord に「お返事が届いたよ」とだけ返信する（画像は貼らない）。

  python scripts/apply_queue.py [--no-push]        環境変数 DISCORD_BOT_TOKEN が無ければお知らせは送らない
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
Q = ROOT / "queue"
FAILED = Q / "failed"
CHANNEL = os.environ.get("CHANNEL_ID", "1583451677866991722")      # #イタチへのおてがみ
TOKEN = os.environ.get("DISCORD_BOT_TOKEN", "")
NOTICE = "お返事が届いたよ！ワールドの「作者からのお返事」掲示板で見てね"


def run(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    return r.returncode, (r.stdout + r.stderr).strip()


def entries():
    return json.loads((ROOT / "entries.json").read_text(encoding="utf-8"))["entries"]


def add_reply(*args):
    code, out = run([sys.executable, "add_reply.py", *args])
    if code != 0:
        raise RuntimeError(out)
    return out


def handle(q, j):
    op = j.get("op")
    letter, reply = Q / (q.stem + "_letter.png"), Q / (q.stem + "_reply.png")
    if op == "add":
        if any(e.get("msg") == j["id"] for e in entries()):
            raise RuntimeError("この投稿にはもう返信しています")
        add_reply("add", j["name"], "--letter", str(letter), "--reply", str(reply), "--msg", j["id"], "--force")
        n = max(e["id"] for e in entries())
        return "reply %03d (%s)" % (n, j["name"]), (j.get("msg") if j.get("notify") else None)
    if op == "redo":
        hit = [e for e in entries() if e.get("msg") == j["id"]]
        if not hit:
            raise RuntimeError("この投稿にはまだ返信していません")
        args = ["redo", str(hit[0]["id"]), "--reply", str(reply)]
        if (j.get("name") or "").strip():
            args += ["--to", j["name"].strip()]
        add_reply(*args)
        return "redo reply %03d (%s)" % (hit[0]["id"], j.get("name") or hit[0]["to"]), None
    if op in ("pin", "unpin"):
        add_reply(op, str(int(j["entry"])))
        return "%s %03d" % (op, int(j["entry"])), None
    if op == "remove":
        n = int(j["entry"])
        hit = [e for e in entries() if e["id"] == n]
        if not hit:
            raise RuntimeError("番号 %d はもう掲示板にありません" % n)
        add_reply("remove", str(n))
        for k in ("letter", "reply"):
            f = ROOT / hit[0][k]
            if f.exists():
                f.unlink()
        return "remove reply %03d (%s)" % (n, hit[0]["to"]), None
    raise RuntimeError("知らない依頼です: %r" % op)


def notify(msg_id):
    body = json.dumps({"content": NOTICE, "message_reference": {"message_id": msg_id, "fail_if_not_exists": False},
                       "allowed_mentions": {"replied_user": True}}).encode()
    req = urllib.request.Request("https://discord.com/api/v10/channels/%s/messages" % CHANNEL, data=body, method="POST",
                                 headers={"Authorization": "Bot " + TOKEN, "User-Agent": "DiscordBot (itachi-post apply, 1.0)",
                                          "Content-Type": "application/json"})
    for _ in range(3):
        try:
            urllib.request.urlopen(req, timeout=30).read()
            return
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(float(json.loads(e.read() or b"{}").get("retry_after", 1)) + 0.2)
                continue
            raise


def main():
    push = "--no-push" not in sys.argv
    items = sorted(p for p in Q.glob("*.json")) if Q.exists() else []
    done, notices = [], []
    for q in items:
        try:
            j = json.loads(q.read_text(encoding="utf-8"))
            title, note = handle(q, j)
            done.append(title)
            if note:
                notices.append(note)
            print("OK  ", q.name, title)
        except Exception as e:
            FAILED.mkdir(parents=True, exist_ok=True)
            try:
                j = json.loads(q.read_text(encoding="utf-8"))
            except Exception:
                j = {}
            j["error"] = str(e)[-1500:]
            (FAILED / q.name).write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")
            print("FAIL", q.name, str(e)[-300:])
        for p in [q, Q / (q.stem + "_letter.png"), Q / (q.stem + "_reply.png")]:
            if p.exists():
                p.unlink()
    if not items:
        print("依頼はありません")
        return
    if not push:
        return
    run(["git", "add", "-A"])
    code, out = run(["git", "commit", "-q", "-m", "; ".join(done) or "queue: failed requests"])
    if code != 0:
        print(out)
    for _ in range(3):
        code, out = run(["git", "push", "-q"])
        if code == 0:
            break
        run(["git", "pull", "-q", "--rebase"])
    else:
        sys.exit("push できませんでした: " + out)
    for m in notices:
        if not TOKEN:
            print("DISCORD_BOT_TOKEN が無いのでお知らせは送りません:", m)
            continue
        try:
            notify(m)
            print("Discord にお知らせしました:", m)
        except Exception as e:                            # お知らせの失敗で掲示板の更新は止めない
            print("Discord へのお知らせに失敗:", m, e)


if __name__ == "__main__":
    main()

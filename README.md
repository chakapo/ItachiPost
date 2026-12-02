# イタチ郵便局 — お返事置き場（GitHub Pages）

VRChat ワールド「イタチのワールド」は、このリポジトリの GitHub Pages から次の2つを読みます。

- `index.json`：お返事の一覧
- `replies/reply_000.png` 〜 `reply_199.png`：お返事の画像

GitHub Pages（`*.github.io`）は VRChat が信頼しているドメインです。そのため、「Allow Untrusted URLs」をオフにしているプレイヤーにも表示されます。

```
ItachiPost/            ← このリポジトリ（Public、Pages を有効にする）
├── index.json
├── .nojekyll          ← Pages にファイルをそのまま配信させる
├── add_reply.py
└── replies/
    ├── reply_000.png
    └── ...
```

## 最初の1回だけ

1. GitHub で **Public** リポジトリ `ItachiPost` を作り、このフォルダの中身を push します。
2. リポジトリの Settings → Pages で、Source を「Deploy from a branch」、Branch を `main` / `(root)` にします。
3. 数分待ってから、ブラウザで `https://<ユーザー名>.github.io/ItachiPost/index.json` を開き、中身が見えることを確認します。
4. Unity で `ItachiPost/System/Reply loader` を選び、**baseUrl** を `https://<ユーザー名>.github.io/ItachiPost/` にします。そのあと「**URLスロットを生成**」を押します。
   - プレハブ `Assets/ItachiPost/Prefabs/ItachiPost.prefab` を直接選んで押すと、テストシーンと本番シーンの両方に反映されます。
   - URL はワールドに焼き込まれます。baseUrl を変えたときは、ワールドのアップロードし直しが必要です。

## お返事を足す手順（毎回）

1. 返事を手書きして PNG で書き出します。
   - **長辺 2048px 以下**にしてください。VRChat はそれより大きい画像を読みません。おすすめは 1024〜1536px です。
   - 背景は白などで塗っておくのが無難です。透明でも表示はされます。
2. 空いている番号を調べます。
   ```
   python add_reply.py next
   ```
3. 画像を置いて、index.json に1行足します。`--image` を付けると、画像を `replies/reply_003.png` にコピーしてくれます。
   ```
   python add_reply.py 3 "相手の表示名" public --image 返事.png
   python add_reply.py 4 "相手の表示名" dm --image 返事.png
   ```
   - 表示名は VRChat の表示名と**完全に一致**させてください。前後の空白は無視されますが、大文字・小文字や全角・半角は区別されます。
   - 日付は今日の日付になります。変えたいときは `--date 2026-12-10` を付けます。
   - 同じ表示名に 7 日以内のお返事があると、警告を出して止まります。それでも足すときは `--force` を付けます。
4. push します。
   ```
   git add -A
   git commit -m "reply 003"
   git push
   ```
5. 1〜2分で Pages に反映されます。ワールドに入り直した人、またはワールドにいる人の次の再読み込み時（15分ごと）に表示されます。
   - GitHub Pages は最大10分ほどキャッシュするので、すぐに出ないことがあります。

その他のコマンド:

- `python add_reply.py list`：一覧を出します。画像が無いスロットには印が付きます。
- `python add_reply.py remove 3`：index.json から外して、ワールドに出さないようにします。画像は残ります。

## index.json の形

```json
{
  "version": 1,
  "replies": [
    {"slot": 0, "to": "プレイヤー表示名", "type": "public", "date": "2026-12-10"},
    {"slot": 1, "to": "プレイヤー表示名", "type": "dm", "date": "2026-12-10"}
  ]
}
```

| 項目 | 意味 |
|---|---|
| `slot` | 画像の番号（0〜199）。`replies/reply_%03d.png` |
| `to` | 相手の VRChat 表示名 |
| `type` | `public`：お返事掲示板に出す（新しい順、6枚ずつ、◀ ▶ でページ送り）<br>`dm`：その表示名の人の郵便受けにだけ「お手紙が届いてるよ」と出す（1人あたり新しい3通まで） |
| `date` | `YYYY-MM-DD`。並び順に使います |

## ⚠ DM のお返事について（大事）

- 「本人にしか見えない」のは**ワールドの中での見せ方だけ**です。
- 画像そのものは GitHub 上に公開されています。URL（`reply_004.png` など）を知っている人や、リポジトリを見た人は誰でも見られます。index.json の宛名も公開されます。
- そのため DM のお返事は、**Discord の非公開チャンネル（チケット）に同じ画像を送ることを基本にしてください**。ワールドの郵便受けは、そのおまけの演出です。
- 他の人に見られて困ることは DM のお返事に書かないでください。
- 表示名で照合しているので、次のことが起こります。
  - 相手が表示名を変えると、郵便受けに出なくなります。
  - 別の人がその表示名に変えると、その人の郵便受けに出ます。

## そのほかの注意

- スロット数（200）は、Unity 側の `slotCount` と `add_reply.py` の `SLOTS` で揃えてあります。足りなくなったら両方を増やして「URLスロットを生成」を押し、ワールドを再アップロードしてください。
- VRChat には「String / Image の読み込みは5秒に1回まで」という制限があります。そのためワールドは1枚ずつ、約5.5秒間隔で読みます。ページを送った直後は、絵が順番に出てきます。

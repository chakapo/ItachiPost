# イタチ郵便局 — お返事置き場（GitHub Pages）

VRChat ワールド「イタチのワールド」は、このリポジトリの GitHub Pages から次の2つを読みます。

- `index.json`：ページの一覧（ページごとの宛名・日付・版番号）
- `pages/page_000.png` 〜 `page_199.png`：掲示板のページ画像（1枚に「手紙＋お返事」が3組）

GitHub Pages（`*.github.io`）は VRChat が信頼しているドメインです。そのため、「Allow Untrusted URLs」をオフにしているプレイヤーにも表示されます。

```
ItachiPost/            ← このリポジトリ（Public、Pages を有効にする）
├── index.json         ← ワールドが読む目次（add_reply.py が作る）
├── entries.json       ← 元帳（ワールドは読まない。add_reply.py が管理する）
├── .nojekyll          ← Pages にファイルをそのまま配信させる
├── add_reply.py
├── src/               ← 元の画像（letter_000.png / reply_000.png ...）
└── pages/             ← 掲示板用のページ画像（add_reply.py が作る）
```

## 掲示板の見え方（2026-12-18 から）

- 掲示板には「手紙（上）＋お返事（下）」の組が横に3つ並びます。新しい組が左です。
- 右端の ▷ で古いページへ進み、最後のページの次は最初（いちばん新しいページ）に戻ります。
- VRChat は画像を5秒に1枚しか読めないので、3組を **1枚のページ画像（2048×2046）** にまとめています。1ページは約5秒で出ます。
  - ページ画像の中は、上から1組目・2組目・3組目の帯です。各帯の左半分が手紙、右半分がお返事で、それぞれ 1024×682 です。
- 「本人にしか見えないお返事」（dm）と「ひみつの便箋」は 2026-12-18 にやめました。お返事はすべて掲示板に出ます。

## 最初の1回だけ

1. GitHub で **Public** リポジトリ `ItachiPost` を作り、このフォルダの中身を push します。
2. リポジトリの Settings → Pages で、Source を「Deploy from a branch」、Branch を `main` / `(root)` にします。
3. 数分待ってから、ブラウザで `https://<ユーザー名>.github.io/ItachiPost/index.json` を開き、中身が見えることを確認します。
4. Unity で `ItachiPost/System/Reply loader` を選び、**baseUrl** を `https://<ユーザー名>.github.io/ItachiPost/` にします。そのあと「**URLスロットを生成**」を押します。
   - プレハブ `Assets/ItachiPost/Prefabs/ItachiPost.prefab` を直接選んで押すと、テストシーンと本番シーンの両方に反映されます。
   - URL はワールドに焼き込まれます。baseUrl を変えたときは、ワールドのアップロードし直しが必要です。

## お返事を足す手順（毎回）

1. 用意するもの
   - **手紙の画像**：Discord に届いたスクショを、便箋の部分（横長 3:2）で切り抜いたもの。
   - **お返事の画像**：手書きのお返事。横長 3:2（例 1536×1024）がいちばんきれいに収まります。縦横比が違っても、白い余白を付けて収めます。
   - 形式は PNG / JPG など何でも構いません。大きさの制限もありません（スクリプトが縮めます）。透明な部分は白になります。
2. 1組足します。ページ画像と index.json はスクリプトが作り直します。
   ```
   python add_reply.py add "相手の表示名" --letter 手紙.png --reply 返事.png
   ```
   - 日付は今日になります。変えたいときは `--date 2026-12-20` を付けます。
   - 同じ表示名に 7 日以内のお返事があると、警告を出して止まります。それでも足すときは `--force` を付けます。
   - Python と Pillow（`pip install pillow`）が必要です。
3. push します。
   ```
   git add -A
   git commit -m "reply 003"
   git push
   ```
4. 1〜2分で Pages に反映されます。ワールドに入り直した人、またはワールドにいる人の次の再読み込み時（15分ごと）に表示されます。
   - GitHub Pages は最大10分ほどキャッシュするので、すぐに出ないことがあります。

その他のコマンド:

- `python add_reply.py list`：一覧を出します（どのページの何番目か、画像が無いものには印）。
- `python add_reply.py remove 3`：番号 3 の組を外して、ページを作り直します。`src/` の元画像は残ります。
- `python add_reply.py build`：ページ画像と index.json を作り直すだけ。

## index.json の形

```json
{
  "version": 2,
  "pages": [
    {"rev": 2, "entries": [{"to": "Aさん", "date": "2026-12-20"}, {"to": "Bさん", "date": "2026-12-21"}, {"to": "Cさん", "date": "2026-12-22"}]},
    {"rev": 1, "entries": [{"to": "Dさん", "date": "2026-12-23"}]}
  ]
}
```

| 項目 | 意味 |
|---|---|
| `pages[i]` | `pages/page_%03d.png`。古い順で、1ページに最大3組 |
| `rev` | ページの版番号。そのページの絵が変わると増え、ワールドにいる人も読み直します |
| `entries` | そのページの組。古い順で、ページ画像の上の帯から並びます |
| `to` / `date` | 掲示板の下に「○○ さんへ　日付」と出ます |

## そのほかの注意

- 画像はすべて GitHub 上に公開されます。表示名と日付も index.json で公開されます。
- ページ数の上限（200）は、Unity 側の `slotCount` と `add_reply.py` の `SLOTS` で揃えてあります。足りなくなったら両方を増やして「URLスロットを生成」を押し、ワールドを再アップロードしてください。
- 古い `replies/` フォルダ（1組1枚の頃の形式）は、もう使っていません。

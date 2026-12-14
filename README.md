# ミニロト予想マシン（GitHub Pages版）

過去の当せん番号の出目で遊ぶミニロト予想マシン。スマホのホーム画面に追加して使える PWA。
当せん番号は毎週水曜の朝に GitHub Actions が取得して `data/draws.json` を更新し、サイトを再デプロイする。

> ミニロトの抽せんは毎回独立したランダム。過去の出目を使っても1口の当せん確率は変わらない。複数口では数字の重複を抑え、少なくとも1口が4等以上になる確率を高める。固定・除外の条件によっては数字が重なる。

## 予想を記録して振り返る

- 「抽せんして保存」は新しい予想を作って記録します。「今の予想を保存」は表示中の予想をそのまま記録します。起動時や設定変更時に表示された予想は自動保存されません。
- 保存先は同じ端末・ブラウザの localStorage（`ml-predictions-v1`）です。サイトデータを消すと履歴も消えます。手動データの書き出しには予想履歴は含まれません。
- 起動時や手動データの変更時に回号で照合し、各口の等級を更新します。手動の結果は公式データが届くと置き換わります。購入の有無や購入時刻を証明する機能はありません。
- 自動検証は起動時、集計期間・口数・当せんデータの変更時に全方式を比較します。固定・除外なしで直近100・500・1,000回から選んだ期間を再現（初期値は1,000回）し、少なくとも1口が4等以上になった回の割合順に表示します。乱数の初期値は固定です。
- 出目マップの下で数字を選ぶと、指定期間中の平均出現間隔、直近6つの間隔、一緒に本数字に出た上位5組を確認できます。ボーナス数字は集計しません。

## 総合予想・お気に入り・収支

- 総合予想はバランス型、ホット、コールド、引っ張りの数字別の重みを各方式の合計で割り、4方式を均等に平均して抽せんします。バランス型の合計・奇偶・連番による絞り込みは総合予想には適用しません。
- 検証は画面操作を続けられるよう25回ずつ計算します。予想の集計期間と検証期間は別に選べます。各回の予想にはそれ以前の履歴だけを使い、履歴が不足するときは検証可能な回だけを使います。
- 出目マップで数字を1〜4個固定し、「今の条件を保存」で除外数字も一緒に保存します。「呼び出す」で現在の設定に反映し、予想を作り直します。
- 購入記録は回号ごとに購入額と当せん金を手入力します。既存の回号を指定すると確認後に上書きします。当せん金が空欄の回は未確定です。外れは0円と入力します。確定分の当せん金合計から購入額合計を引いて収支を、購入額合計で割って回収率を表示します。
- 購入記録とお気に入りは端末の localStorage（`ml-ledger-v1`、`ml-favorites-v1`）に保存します。手動データの書き出し対象には含まれず、サイトデータを消すと消えます。

## 構成

| パス | 内容 |
|---|---|
| `index.html` | ページ本体（`scripts/build_index.py` で claude.ai 版から生成したもの。以後は直接編集してOK） |
| `data/draws.json` | 当せん番号。1回分1オブジェクト、1行1件 `{"r":回号,"d":"YYYYMMDD","n":[本数字5個],"b":ボーナス}` |
| `data/meta.json` | `{"updatedAt": ISO8601(+09:00), "latest": 回号, "note": "..."}` |
| `sw.js` | service worker。ページ本体はキャッシュ優先、`data/*.json` はネットワーク優先（失敗したらキャッシュ） |
| `manifest.webmanifest`, `icons/` | PWA 設定とアイコン（`scripts/make_icons.py` で生成） |
| `scripts/fetch_latest.py` | 最新回の取得・検証・追記（Python 3.12、標準ライブラリのみ） |
| `scripts/drawlib.py` | draws.json の読み書きと検証（共用） |
| `scripts/convert_raw.py` | claude.ai 版の `RAW` → `data/draws.json` の変換（移行時に一度だけ使用） |
| `scripts/build_index.py` | claude.ai 版 HTML → `index.html` の変換（移行時に一度だけ使用） |
| `src/miniloto-original.html` | 移行元の claude.ai 版（比較用に保存） |
| `tests/` | データ取得（`python -m unittest discover -s tests`）と予想・全組合せ検算（`node --test tests/predictor.test.js`） |
| `.github/workflows/update-and-deploy.yml` | 取得 → コミット → Pages デプロイ |

### ページを更新したとき
`sw.js` の `VERSION`（`'v1'`）を上げる。ページ本体はキャッシュ優先なので、上げないとホーム画面のアプリに古いページが残る。

## 当せん番号の取得元

**PayPay銀行「当せん番号の分析（ミニロト）」の CSV のみ（1ソース）。**

- ページ: https://www.paypay-bank.co.jp/lottery/analysis/miniloto.html
- その「CSVダウンロード」リンク先: `https://login.paypay-bank.co.jp/lottery/co/minilotojnb.csv`（CP932、直近約100回）
- 2026-12-05 時点で、CSV の第1313〜1415回（103件）が `data/draws.json` と全件一致した。

みずほ銀行は、調べた環境から全ページが 403（Akamai の Access Denied）になり、データURLを特定できなかったので使っていない。
宝くじ公式サイトは、ロトの当せん番号を自分では載せておらず、みずほ銀行にリンクしているだけだった。
1ソースであることは `fetch_latest.py` のコメントと `meta.json` の `note` にも書いてある。

### fetch_latest.py の判定
- `data/draws.json` の最新回より後の回を CSV から取り出し、全部を検証する（回号が連続／抽せん日が火曜日／前回より後／本数字5個が1〜31で重複なし／ボーナスが1〜31で本数字と重ならない）。
- 既存と重なる回が CSV と食い違っていたら、取得元がおかしいとみなして失敗にする。
- 1つでも NG なら何も書き込まずに終了コード 1。
- 新しい回がなければ、「次回抽せん日の翌日 21:00 JST」を過ぎているときだけ終了コード 1。それより前なら何も変えずに 0。

## ゆうがやる手作業（GitHub 上）

### 1. コードを main に入れる
リポジトリ（`ferrarissound-design/miniloto-predictor`）はもうあるので、作成は不要。
1. リポジトリの **Pull requests** タブを開いて、このブランチ（`claude/new-session-y234j8`）の PR を開く
2. 下書き（Draft）のままなら、**Ready for review** を押す
3. **Merge pull request** → **Confirm merge** を押す

マージすると `main` への push で `update-and-deploy` が動く。ただし手順2をやるまではデプロイが失敗することがある。

### 2. Pages の公開元を GitHub Actions にする
1. リポジトリ上部の **Settings** を開く
2. 左メニューの **Pages** を開く
3. **Build and deployment** の **Source** を **GitHub Actions** にする（「Deploy from a branch」になっていたら切り替える）

### 3. Actions に書き込み権限を与える
1. **Settings** → 左メニュー **Actions** → **General**
2. 一番下の **Workflow permissions** で **Read and write permissions** を選ぶ
3. **Save** を押す

### 4. 手動で1回動かして、緑になるか見る
1. リポジトリ上部の **Actions** タブを開く
2. 左の一覧から **update-and-deploy** を選ぶ
3. 右上の **Run workflow** → ブランチ `main` のまま **Run workflow**
4. 少し待ってページを更新し、`update` と `deploy` の両方に緑のチェックが付けばOK
   - `update` のログの「最新の当せん番号を取得」に `PayPay銀行CSV: 第1313回〜…` と出ていれば、GitHub のサーバーから取得元に届いている
   - 赤くなったら、そのステップのログを開いて `[NG]` の行を見る（取得元に届かない場合は `取得に失敗` と出る）

### 5. スマホでホーム画面に追加
公開URLは `https://ferrarissound-design.github.io/miniloto-predictor/`（4 の `deploy` ジョブの画面にも出る）。
- **iPhone（Safari）**: URL を開く → 下の共有ボタン（□に↑）→ **ホーム画面に追加** → **追加**
- **Android（Chrome）**: URL を開く → 右上の︙ → **ホーム画面に追加**（または **アプリをインストール**）

### 6. 失敗したときに通知メールが届くようにする
1. 右上の自分のアイコン → **Settings**（リポジトリではなく個人の設定）
2. 左メニューの **Notifications**
3. **System** の **Actions** で **Email** にチェックを入れ、**Only notify for failed workflows** にチェックが入っていることを確認

スケジュール実行の失敗通知は、ワークフローを最後に変更した人（＝このファイルをマージした人）に届く。

# 開発・検証

[ドキュメント目次](README.md)

## 開発環境

アプリは Python 3.10 以上の標準ライブラリだけで動きます。画面は HTML・CSS・JavaScript の静的ファイルで、ビルド処理や npm パッケージの導入は不要です。

```powershell
python app.py
```

WSL では `python3 app.py` を実行します。ACE Music が起動していなくても、画面表示・歌詞の下書き・API の入力検証などを開発できます。音源生成を含む確認には ACE Music を起動してください。

## 変更箇所の目安

| 変更したい内容 | 主なファイル・関数 |
| --- | --- |
| 冒頭の掛け声・歌詞構成 | `app.py` の `draft_lyrics()` |
| 話題ごとの韻 | `RHYME_PAIRS`、`DEFAULT_RHYME`、`rhyme_couplet()` |
| 音楽スタイル | `STYLES` のラベル・説明・おすすめ BPM・プロンプト。画面は `/api/styles` から取得。API 仕様も更新 |
| 入力上限・生成設定の検証 | `draft_lyrics()`、`generation_payload()`、`rap_payload()` |
| HTTP エンドポイント | `Handler.do_GET()` / `do_POST()` |
| 画面・進捗・プレーヤー | `static/index.html`、`style.css`、`app.js` |
| OS ごとの起動設定 | `scripts/start.ps1` / `start.sh` |
| CLI の取得バージョン | `scripts/setup.ps1` / `setup.sh` |
| 利用例 | `examples/api_client.py` |

API を変更したら、`docs/API.md` と `static/openapi.json` も合わせて更新します。これらはコードから自動生成していません。

## 自動テスト

Windows:

```powershell
python -m unittest discover -s tests -v
```

WSL:

```bash
python3 -m unittest discover -s tests -v
```

JavaScript の構文確認に Node.js を利用できる場合:

```bash
node --check static/app.js
```

Node.js はこの構文確認に使用するだけで、アプリの起動要件ではありません。

テストは実際の HTTP サーバーを空いているローカルポートで起動し、必要に応じて ACE Music への接続をモックします。モデルを読み込まずに実行できます。

現在の20テストは、歌詞化・Yo!Yo!・韻・文字数、API の会話／歌詞入力、202応答、設定の型と範囲、ACE Music の503・404の伝達、別オリジン POST の拒否、FLAC 転送、OpenAPI 配信、スタイルごとの BPM・200 BPM上限・一覧と仕様の一致、ボーカル指定のプロンプト反映と不正値の拒否などを確認します。

自動テストが成功しても、モデルが生成できることや音源の品質まで確認したことにはなりません。

## 実モデルによる確認

ACE Music とアプリを起動してから実行します。

```powershell
python examples/api_client.py examples/conversation.txt --duration 15 --output outputs/api-sample.flac
```

WSL では `python3` を使用します。クライアントは以下の順序で処理します。

1. UTF-8 の会話ファイルを読み込む。
2. `POST /api/rap` に会話と設定を送る。
3. 返された `status_url` を2秒ごとに確認する。
4. `complete` で `audio_url` から FLAC を保存する。
5. `failed`・`stopped`・`paused` または待ち時間超過をエラーとして報告する。

`outputs` がない新しい環境では、起動スクリプトで ACE Music の出力先を作成するか、存在する別の出力先を指定してください。音源確認では、HTTP の成功だけでなく、ファイル形式・長さ・再生内容も確認対象になります。

歌詞だけを確認する場合:

```powershell
python examples/api_client.py examples/conversation.txt --lyrics-only
```

## 変更を実行中のアプリへ反映する

Python コードのホットリロードはありません。アプリを Ctrl+C で終了し、再起動します。ACE Music を変更していなければ、モデルサービスを停止する必要はありません。

静的ファイルはリクエスト時に読みます。画面を再読み込みすると更新内容を取得できます。ただし、入力欄や追跡中の状態は消えるので、編集中の歌詞は先に保存してください。

## 2026年12月14日の検証記録

| 対象 | 結果 |
| --- | --- |
| Windows 11 / Python 3.11 | 自動テスト20件成功 |
| WSL2 Ubuntu 26.04 / Python 3.14 | 自動テスト20件成功 |
| ACE Music | 両 OS に CLI 0.1.2 と専用推論環境を導入 |
| GPU | RTX 3050 6 GB。WSL の PyTorch からも認識を確認 |
| Windows 初回起動 | 約258秒 |
| 最初の Windows 音源生成 | 15秒の音源を約85秒で生成。`outputs/sample.flac` |
| 新 API の実確認 | `POST /api/rap` → 状態確認 → FLAC 保存まで成功 |
| API の生成結果 | 15秒・48 kHz・2チャンネル。`outputs/api-sample.flac` |
| WSL の実モデル生成 | 未検証 |

速度はその実行時の測定値で、他環境や次回以降の保証ではありません。FLAC の形式と長さの確認は、発音・韻の聞こえ方・音楽品質の評価とは別です。

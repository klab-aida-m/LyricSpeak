# システム構成

[ドキュメント目次](README.md)

## 処理の流れ

```mermaid
flowchart LR
    B[ブラウザー] -->|歌詞化・生成操作| L[LyricSpeak :8765]
    C[API クライアント] -->|JSON| L
    L --> D[会話を歌詞に整形]
    L -->|生成・状態確認・停止| A[ACE Music :23765]
    A --> M[専用 Python 推論環境 / GPU]
    M --> S[セッション・音源ファイル]
    A -->|FLAC| L
    L -->|音源の転送| B
    L -->|音源の転送| C
```

LyricSpeak と ACE Music は別プロセスです。LyricSpeak は入力処理と HTTP の窓口を担当し、モデルの実行・生成キュー・セッションの保存は ACE Music に委ねます。

## コンポーネント

| ファイル | 責任 |
| --- | --- |
| `app.py` | 標準ライブラリの `ThreadingHTTPServer`、画面ファイルの配信、JSON API、ACE Music への接続 |
| `draft_lyrics()` | 会話の検証、行分割、韻、Yo!Yo! とセクションの追加 |
| `rhyme_couplet()` | 2行単位の話題判定と韻の選択 |
| `generation_payload()` | 歌詞・スタイル・ボーカル・BPM・秒数の検証、おまかせスタイルの抽選、ACE Music 向けリクエスト作成 |
| `rap_payload()` | `conversation` と `lyrics` の排他検証、必要なら歌詞化 |
| `ace_request()` | JSON の UTF-8 エンコードと ACE Music への HTTP 接続 |
| `static/index.html` / `style.css` | 入力・編集・プレーヤーの画面 |
| `static/app.js` | API 呼び出し、進捗のポーリング、音源 URL の設定 |
| `static/openapi.json` | 公開する API の仕様 |
| `scripts/` | OS ごとの CLI 導入・モデル取得・サービス起動 |
| `examples/api_client.py` | 会話ファイルから生成し、完成を待って音源を保存する利用例 |

## 画面と API の違い

画面は `POST /api/lyrics` で下書きを作り、編集後の歌詞を `POST /api/generate` に渡します。

プログラムからは `POST /api/rap` が入口です。`conversation` を渡せば歌詞化して生成し、`lyrics` を渡せばそのまま生成します。202 応答には生成 ID、使用した歌詞、状態確認・イベント・音声・停止の相対 URL が含まれます。

両方とも音源生成は非同期です。202 は完成通知ではありません。完了を検出して音声を取得する処理はクライアント側が担当します。

### スタイル・BPM・ボーカルの決定

スタイルの既定は `auto` です。LyricSpeak 側で10個の具体的なスタイルから1つをランダムに選びます。会話の意味を解析してスタイルを推薦する方式ではありません。BPM が未指定なら選んだスタイルのおすすめ値を使い、指定済みならその値を優先します。

`POST /api/rap` と `POST /api/generate` の受付応答には `selected_style` と `selected_bpm` を加えます。ブラウザーとサンプルクライアントはこの値を表示します。これらは受付時に追加する情報で、ACE Music から転送する `GET /api/sessions/{id}` に同じフィールドがあることは保証しません。

`voice` の既定も `auto` ですが、ボーカルについてはアプリで抽選せず、声質を追加指定しない状態です。`male`・`female`・`neutral` を指定すると、対応する声質の指示を音楽プロンプトへ加えます。

## 接続と実行方式

- アプリは `127.0.0.1` にだけバインドします。
- 既定の ACE Music 接続先は `http://127.0.0.1:23765` です。
- `ACE_MUSIC_URL` はアプリ起動時に読みます。変更後はアプリを再起動します。
- ACE Music 接続には、シェルのプロキシを利用しない HTTP opener を使います。
- 起動スクリプトは `--precision int4 --staged` を指定します。言語モデルと音声生成を段階的に実行して、同時使用する GPU メモリを抑える構成です。
- アプリは独自のジョブキュー、データベース、再試行キューを持ちません。
- アプリは既存サービスに接続します。API を呼ぶだけでは ACE Music は起動しません。

## ファイル配置

```text
LyricSpeak/
  app.py
  README.md
  docs/
  examples/
  scripts/
  static/
  tests/
  .tools/bin/
    acemusic.exe             # Windows 用
    acemusic                 # WSL / Linux 用
  .runtime/
    data/acemusic/models/
      lm-int4/
      dit/
      decoder/
    uv-cache-windows/
    uv-cache-linux/
  outputs/
    windows/
    linux/
```

`.tools/`、`.runtime/`、`outputs/` は Git 管理対象外です。ACE Music が管理する推論環境・設定・キャッシュは、上記以外の OS ごとのユーザーディレクトリにも置かれます。

検証環境での推論環境のルートは、Windows が `%LOCALAPPDATA%/acemusic/runtime`、WSL が `~/.local/share/acemusic/runtime` でした。これらの内部ハッシュ名やバージョン別の配置は固定値としてアプリへ埋め込んでいません。

## セッションと音声

起動スクリプトは ACE Music に `outputs/windows` または `outputs/linux` を出力先として渡します。検証環境ではその配下の `versions/{id}/session.json` に生成設定・入力歌詞・状態が保存され、`logs/` にモデルのログが作られました。

アプリは ACE Music の内部音声ファイル名に依存せず、`/api/sessions/{id}/flac` で音源を取得します。取得した音声は64 KiBずつクライアントへ転送し、アプリ独自の音声コピーは保存しません。サンプルクライアントは指定された出力ファイルへ保存します。

入力した会話を別の文章生成サービスへ送る処理はありません。生成に渡した歌詞は ACE Music のセッションに残るため、データを削除・保管する際はセッションも対象にします。

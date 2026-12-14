# LyricSpeak 詳細ドキュメント

LyricSpeak は、会話テキストから韻を含む歌詞の下書きを作り、ACE Music v1 Flash でラップ音源を生成するローカルアプリです。ブラウザー操作と HTTP API の両方に対応します。

このドキュメントは2026年12月14日の実装を基準にしています。コマンドは、特に記載がない限りリポジトリのルートで実行してください。

## 目次

| ドキュメント | 内容 |
| --- | --- |
| [セットアップ](SETUP.md) | Windows / WSL の導入、起動、ポート変更、既存 ACE Music への接続 |
| [使い方と歌詞の仕様](USAGE.md) | 画面操作、Yo!Yo!、韻の選び方、音源生成の設定と制限 |
| [API リファレンス](API.md) | 全 API、入出力、非同期生成、エラー、Python からの利用 |
| [システム構成](ARCHITECTURE.md) | 処理の流れ、責任分担、ファイル構成、保存データ |
| [運用・トラブル対応](OPERATIONS.md) | 終了、監視、ログ、バックアップ、よくある問題 |
| [開発・検証](DEVELOPMENT.md) | 開発環境、テスト、変更箇所、動作確認の記録 |
| [OpenAPI 定義](../static/openapi.json) | API ツールへ取り込むための機械可読な仕様 |

## 最短の利用手順

初回は [セットアップ](SETUP.md) に従って ACE Music とモデルを導入します。以降は次のコマンドで起動できます。

Windows:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

WSL:

```bash
bash scripts/start.sh
```

画面は `http://localhost:8765`、API のベース URL は `http://127.0.0.1:8765` です。

Python から会話ファイルを音源に変換する例:

```powershell
python examples/api_client.py examples/conversation.txt --duration 30 --output rap.flac
```

WSL では `python` を `python3` に置き換えてください。

## 現在の対応範囲

### 生成設定の初期値

| 設定 | 初期値・動作 |
| --- | --- |
| スタイル | おまかせ。10スタイルから生成ごとにランダムで選択 |
| BPM | 自動。選ばれたスタイルのおすすめ値を使用。手入力の値を優先 |
| ボーカル | おまかせ。男性・女性・中性的なボーカルも指定可能 |
| 長さ | 30秒 |

API とサンプルクライアントも同じ既定値です。API でスタイルを省略するか `"style": "auto"` と指定すると、おまかせになります。選択結果は受付応答の `selected_style` と `selected_bpm` で確認できます。詳細は [使い方](USAGE.md) と [API リファレンス](API.md) を参照してください。

### 機能と制限

- 入力はテキストの貼り付け、または API の JSON です。マイク入力・音声文字起こしはありません。
- 歌詞の下書きはローカルの定型処理です。外部の文章生成 API や LLM は使いません。
- 会話から作る下書きは必ず `Yo!Yo!` で始まり、話題に合う定型の韻を加えます。
- 音源は非同期で生成し、完成後に FLAC を再生・保存します。
- 起動スクリプトは RTX 3050 6 GB を想定した INT4・段階生成構成です。
- API は同じ環境内での利用を基本とし、アプリは `127.0.0.1` だけで待ち受けます。

高品質な歌詞の全面的な書き換え、生成履歴の一覧画面、API キー認証、公開サーバーとしての配備、Webhook による完了通知は現時点では実装していません。

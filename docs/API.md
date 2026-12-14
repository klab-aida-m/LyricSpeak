# LyricSpeak API

[ドキュメント目次](README.md) / [セットアップ](SETUP.md) / [運用・トラブル対応](OPERATIONS.md)

ベース URL: `http://127.0.0.1:8765`。Windows / WSL 共通。既存の起動スクリプトで API と画面を同時に起動します。既定では同じ PC 内から利用でき、認証キーは不要です。ブラウザーの別オリジンからの書き込みは拒否します。

リクエストは UTF-8 JSON、本文の上限は64,000バイト。音声以外のレスポンスは JSON です。[OpenAPI 定義](../static/openapi.json) は起動中の `/openapi.json` からも取得できます。

## 会話から音源を生成する

`POST /api/rap`

```json
{
  "conversation": "A：今日も仕事、長かったね。\nB：明日は少し早く帰ろう。",
  "style": "auto",
  "voice": "auto",
  "duration": 30
}
```

| フィールド | 指定 |
| --- | --- |
| `conversation` | 会話（1〜8,000文字）。「Yo!Yo!」から始まる、韻を加えた歌詞へ変換 |
| `lyrics` | 編集済み歌詞（1〜12,000文字）。`conversation` の代わりに指定するとそのまま使用 |
| `style` | `auto`（おまかせ・既定）、`boombap`、`trap`、`lofi`、`party`、`funk`、`jersey`、`drill`、`eurobeat`、`dnb`、`speedrap` |
| `voice` | `auto`（おまかせ・既定）、`male`（男性ボーカル）、`female`（女性ボーカル）、`neutral`（中性的なボーカル） |
| `bpm` | 整数、60〜200。省略すると選択したスタイルのおすすめ値（`boombap` は92） |
| `duration` | 秒数、整数、15〜120。既定30 |

`conversation` と `lyrics` はどちらか一方だけ指定します。会話に韻を加えた結果が12,000文字を超える場合は400です。歌詞の整形は定型表現によるローカル処理です。

`voice` は ACE Music の音楽プロンプトに声質の指示を加える指定です。`POST /api/generate` でも使用できます。特定の人物の声を選ぶ機能ではなく、生成結果の声質には幅があります。

女性ボーカルの高速ラップを指定する例:

```json
{"conversation": "今日も全力で走り出そう！", "style": "dnb", "voice": "female", "duration": 30}
```

サンプルクライアントでは `--voice female` を追加します（ほかに `auto`・`male`・`neutral`）。

スタイルの既定は `auto` です。10スタイルから生成ごとにランダムで選びます。`bpm` を省略すると選ばれたスタイルのおすすめ値を使用し、明示した場合はその値を優先します。受付応答の `selected_style` と `selected_bpm` で結果を確認できます（`/api/generate` の受付応答にも追加）。再抽選で同じスタイルになる場合もあります。

受付に成功すると **202 Accepted** を返します。音源はバックグラウンドで生成します。

```json
{
  "id": "example-session-id",
  "status": "queued",
  "selected_style": "boombap",
  "selected_bpm": 92,
  "lyrics": "Yo!Yo!\n\n[Verse]\n…",
  "status_url": "/api/sessions/example-session-id",
  "events_url": "/api/sessions/example-session-id/events",
  "audio_url": "/api/sessions/example-session-id/flac",
  "stop_url": "/api/sessions/example-session-id/stop"
}
```

返される URL はベース URL からの相対パスです。`status` は受付時点の状態で、`running` の場合もあります。生成 POST を再送すると新しい曲が作られます。保存した ID で状態を確認してください。

## 完成を待って音声を取得する

`GET /api/sessions/{id}` を2秒程度の間隔で取得し、`status` が `complete` になったら `GET /api/sessions/{id}/flac` で音声を保存します。音声の Content-Type は `audio/flac` です。

| `status` | 意味 |
| --- | --- |
| `created`, `queued` | 待機中 |
| `running` | 生成中 |
| `complete` | 完成・ダウンロード可能 |
| `failed` | 失敗。イベントの `error` を確認 |
| `stopped` | 停止済み |
| `pausing`, `paused` | 一時停止処理中・一時停止済み |

`GET /api/sessions/{id}/events?since=0` でイベントを取得できます。1回に最大256件です。次回は最後の `seq` を `since` に指定します。256件返った場合は、続きも取得してください。

`POST /api/sessions/{id}/stop` に `{}` を送ると停止を要求します。停止は即時ではありません。状態は GET で確認してください。

## 歌詞だけ作る

`POST /api/lyrics`

```json
{"conversation": "明日は夢に向かって挑戦しよう。"}
```

200 の応答:

```json
{"lyrics": "Yo!Yo!\n\n[Verse]\n…", "method": "template"}
```

ACE Music が起動していなくても使えます。編集した歌詞は `POST /api/rap` の `lyrics` に渡します。既存画面用の `POST /api/generate` も引き続き使用でき、`lyrics` と各生成設定を受け取って ACE Music のセッション JSON を200で返します。

## 接続状態とエラー

`GET /api/styles` でスタイル一覧を取得できます。ACE Music が未接続でも使用でき、各要素に `id`・`label`・`default_bpm`・`description` が含まれます。`auto` の `default_bpm` は `null`（生成時に決定）です。レスポンスの `bpm_min` は60、`bpm_max` は200です。[スタイルと BPM の一覧](USAGE.md#音源生成の設定) も参照してください。

高速ビートの生成例（BPM省略時は174）:

```json
{"conversation": "今日も全力で走り出そう！", "style": "dnb", "duration": 30}
```

`examples/api_client.py` では `--style dnb` や `--style speedrap --bpm 200` を指定できます。BPM省略時はスタイルのおすすめ値を使用します。従来の一律92 BPMを使いたい場合は `--bpm 92` を明示してください。

`GET /api/health` は200で接続状態を返します。`connected: true` かつ `info.readiness: "ready"` が音源生成可能な状態です。API 自体は ACE Music を起動しません。

エラーは `{"error": "説明"}`。ACE Music が HTTP エラーを返した場合は `upstream_status` も付きます。

| HTTP | 意味 |
| --- | --- |
| 400 | 入力・JSON・生成設定が不正 |
| 403 | ブラウザーの別オリジンからの書き込み |
| 404 | エンドポイントまたは生成 ID が存在しない |
| 409 / 429 | ACE Music 側の競合・要求数制限 |
| 502 | ACE Music へ接続できない、または応答異常 |
| 503 | ACE Music のモデルが準備できていない |

## Windows / WSL 共通のクライアント例

追加パッケージは不要です。入力ファイルは UTF-8 で保存してください。

```powershell
# Windows: 会話 → 歌詞 → 音源生成 → 完成待ち → FLAC保存
python examples/api_client.py examples/conversation.txt --duration 30 --output rap.flac
# 歌詞だけ
python examples/api_client.py examples/conversation.txt --lyrics-only
```

```bash
# WSL
python3 examples/api_client.py examples/conversation.txt --duration 30 --output rap.flac
```

Python から直接呼ぶ最小例:

```python
import json
from urllib.request import Request, urlopen

request = Request(
    "http://127.0.0.1:8765/api/rap",
    data=json.dumps({"conversation": "明日は少し早く帰ろう。", "duration": 30}).encode("utf-8"),
    headers={"Content-Type": "application/json"},
)
with urlopen(request) as response:
    song = json.load(response)
print(song["id"], song["status_url"], song["audio_url"])
```

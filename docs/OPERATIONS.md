# 運用・トラブル対応

[ドキュメント目次](README.md)

## 起動と終了

起動スクリプトは ACE Music をバックグラウンドで起動し、モデルの準備を待ってからアプリを起動します。既存サービスが指定した構成で利用できる場合は、そのサービスを再利用します。

アプリのターミナルで Ctrl+C を押すと画面・API のサーバーを終了できます。ACE Music は別プロセスなので、そのまま残ります。GPU メモリも解放したい場合は次を実行します。

Windows:

```powershell
.tools/bin/acemusic.exe service stop
```

WSL:

```bash
.tools/bin/acemusic service stop
```

1曲だけ止めたい場合は、画面の「生成を停止」または [停止 API](API.md) を使用します。サービス全体の停止とは区別してください。

## 状態確認

Windows:

```powershell
.tools/bin/acemusic.exe ps --json
Invoke-RestMethod http://127.0.0.1:8765/api/health
```

WSL:

```bash
.tools/bin/acemusic ps --json
curl -sS http://127.0.0.1:8765/api/health
```

| 接続状態 | 判断 |
| --- | --- |
| アプリの URL に接続できない | アプリが停止中、またはポートが違う |
| `connected: false` | アプリは稼働中だが ACE Music へ接続できない |
| `info.readiness: "warming"` | モデルの初期化中。完了まで待つ |
| `info.readiness: "ready"` | 音源生成を受け付けられる状態 |
| `info.readiness: "failed"` | モデル初期化に失敗。ログを確認する |

`/api/health` 自体の HTTP 200 はモデルの生成準備完了を意味しません。レスポンスの内容を確認してください。

## ログ

| 対象 | 確認先 |
| --- | --- |
| アプリの HTTP アクセス | アプリを起動したターミナル |
| Windows のモデルログ | `outputs/windows/logs/` |
| WSL のモデルログ | `outputs/linux/logs/` |
| 曲ごとの生成エラー | `/api/sessions/{id}/events?since=0` |
| Windows のサービスログ | 検証時は `%USERPROFILE%/.config/acemusic/service.log` |

Windows でモデルログの末尾を見る例:

```powershell
Get-Content outputs/windows/logs/lm.log -Tail 50
Get-Content outputs/windows/logs/audio.log -Tail 50
```

WSL:

```bash
tail -n 50 outputs/linux/logs/lm.log
tail -n 50 outputs/linux/logs/audio.log
```

サービスの保存先や内部構成は ACE Music のバージョン・環境に依存します。ログが見つからない場合は CLI の起動出力も確認してください。

## よくある問題

### 初回起動が長い

依存環境の取得に加えて、モデル読み込み・GPU 向けコンパイル・音声部分のウォームアップを行います。検証した Windows 環境の初回起動は約258秒でした。これは保証値ではありません。GPU 使用率やログが進んでいるか確認し、初期化が継続していれば待ちます。

### 502・ACE Music 未接続

起動スクリプトを実行したか、接続先ポートが合っているか確認します。別ポートのサービスを使う場合は `ACE_MUSIC_URL` を設定し、アプリを直接起動してください。起動スクリプトは接続先を23765番に設定し直します。

### 503・モデル準備中

`/api/health` の `info.readiness` が `ready` になるまで待ってから生成を再送します。`failed` ならサービスのログから原因を調べます。

### ポートが使われている

既定のアプリのポートは8765番です。[セットアップ](SETUP.md) のポート変更手順で8766番などに変更できます。ACE Music の23765番を変更するには、サービスを別ポートで起動した上でアプリの `ACE_MUSIC_URL` を合わせます。

### GPU メモリ不足

ほかのモデルや GPU を多く使うアプリを終了し、Windows / WSL の片方の ACE Music だけを起動します。起動コマンドに `--precision int4 --staged` が含まれることを確認してください。短い音源で再確認し、解決しなければモデルログを確認します。

### ダウンロードの途中で止まった

通信と空き容量を確認し、同じセットアップスクリプトを再実行します。モデル取得は公式 CLI に委ねているので、再取得が必要なものの判断も CLI が行います。失敗原因が残っている状態でモデルディレクトリを削除する必要はありません。

### WSL から GPU が見えない

まず WSL 内で `nvidia-smi` を実行します。失敗する場合はアプリより前の段階の問題なので、WSL の状態と Windows 側のドライバーを確認してください。今回の検証では WSL 内の PyTorch から RTX 3050 を認識できましたが、WSL での実音源生成は未検証です。

### Windows のブラウザーから WSL の画面へ接続できない

WSL 内で `curl -sS http://127.0.0.1:8765/api/health` が成功するか確認します。成功する場合、WSL と Windows の localhost 接続・ネットワーク設定を確認してください。アプリは `127.0.0.1` 固定のため、WSL の LAN IP を指定して外部から接続する運用には対応していません。

### API クライアントがタイムアウトした

`examples/api_client.py` は既定で900秒まで完成を待ちます。`--timeout` で変更できます。タイムアウトしても生成は継続するため、表示された ID の状態を確認してください。生成 POST を再送すると別の曲が追加されます。

### 画面を再読み込みしたら入力や進捗が消えた

ブラウザー側の保存・履歴復元は未実装です。受付済みの生成自体は ACE Music 側で継続します。API 利用では ID を保存し、`GET /api/sessions/{id}` から追跡してください。

### 歌詞が長い・途中までしか歌わない

下書きの韻と Chorus は歌詞量を増やします。音源の秒数を増やすか、Verse や Chorus を手で短くしてください。歌詞への忠実さはモデルに依存します。

### ブラウザーから API を呼ぶと403になる

別オリジンからの POST を拒否する実装です。Python などのサーバー側クライアント、または LyricSpeak と同じオリジンの画面から利用してください。クロスオリジン向けの CORS 設定とプリフライト処理は未実装です。

## バックアップとデータの扱い

### おまかせで同じスタイルが続く・BPMを固定したい

スタイルのおまかせは生成ごとのランダム選択なので、同じスタイルが続く場合があります。毎回異なるスタイルを保証する機能ではありません。スタイルを固定するには画面で具体的なスタイルを選ぶか、API の `style` に `party` などを指定します。

BPM だけ固定する場合は、おまかせのまま BPM を入力してください。API では `{"style": "auto", "bpm": 150}` のように指定します。自動設定へ戻すには画面の BPM を空欄にし、API では `bpm` を省略します。API の `null` や空文字列は自動指定として扱わず、入力エラーになります。

以前のテンポを保って使いたい場合は `style` と `bpm` の両方を明示します。ただし、同じ設定でも生成される音源が同一になるわけではありません。

### 保存対象

生成結果を残す場合は `outputs/windows` または `outputs/linux` をバックアップします。モデルの再取得を避けたい場合は `.runtime/data/acemusic/models` も対象にします。単に Git リポジトリを保存するだけでは、これらの除外対象データは含まれません。

API 経由で取得して別の場所へ保存した FLAC、編集した歌詞、API クライアントが保存した ID も必要に応じて保管します。アプリ独自の履歴データベースはありません。

メンテナンスでモデルやセッションを移動する場合は、先に生成を終了し、ACE Music を停止します。推論環境は OS ごとに作られるため、Windows の環境をそのまま WSL の Python 環境として復元しないでください。

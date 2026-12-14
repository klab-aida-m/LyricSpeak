# セットアップ

[ドキュメント目次](README.md)

## 1. 必要なもの

| 項目 | 内容 |
| --- | --- |
| アプリ実行環境 | Python 3.10 以上。アプリ本体に追加パッケージは不要 |
| 音源生成環境 | ACE Music CLI と、CLI が用意する専用 Python 推論環境 |
| GPU | このプロジェクトで実生成を確認したのは NVIDIA RTX 3050 6 GB |
| ネットワーク | 初回の CLI・依存パッケージ・モデル取得に使用 |
| ディスク | 1環境の導入には約25 GB以上の空きを目安に用意。Windows / WSL 両方の環境とキャッシュを持つ場合は追加容量が必要 |

モデルは今回の INT4 構成で約8 GiBでした。推論環境とダウンロードキャッシュは別に容量を使用します。アプリ用の Python と、ACE Music が管理する推論用 Python は別物です。

## 2. Windows での初回導入

Python と NVIDIA ドライバーが利用できることを確認します。

```powershell
python --version
nvidia-smi
```

続けてセットアップを実行します。

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
```

スクリプトは次を実行します。

1. `.tools/bin/acemusic.exe` がなければ、ACE Music v0.1.2 の Windows 用配布物と SHA-256 を取得。
2. 配布物のチェックサムを照合し、実行ファイルを展開。
3. `acemusic setup --precision int4` で推論環境を用意。
4. `.runtime/data/acemusic/models` にモデルを取得。

既に実行ファイルがある場合はダウンロードを省きます。既存の CLI を自動更新する処理はありません。`-ExecutionPolicy Bypass` は起動した PowerShell プロセスにだけ適用されます。

モデル取得を省いて推論環境を用意したい場合:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1 -SkipModels
```

これはスクリプト末尾の `download` を省く指定です。CLI 自身の `setup` が行う取得処理まで停止する指定ではありません。

## 3. Windows で起動する

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

ACE Music のモデルが準備できた後、LyricSpeak が起動します。ブラウザーで `http://localhost:8765` を開きます。

アプリのポートだけ変える場合:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start.ps1 -Port 8766
```

この場合、画面と API は8766番に変わります。ACE Music は23765番のままです。

## 4. WSL2 / Linux での初回導入

セットアップスクリプトは x86_64 の Linux を対象にしています。検証した環境は WSL2 Ubuntu 26.04 です。

WSL のターミナルで確認します。

```bash
python3 --version
curl --version
nvidia-smi
```

`bash`、`tar`、`awk`、`sha256sum` もセットアップで使用します。GPU が見えない場合は、先に WSL と Windows 側の NVIDIA ドライバーの状態を確認してください。

```bash
bash scripts/setup.sh
bash scripts/start.sh
```

Linux 用 CLI は `.tools/bin/acemusic`、モデルは Windows と同じ相対パスに配置されます。起動後は Windows のブラウザーから `http://localhost:8765` を開ける構成を基本とします。接続できない場合は [トラブル対応](OPERATIONS.md) を参照してください。

アプリのポートだけ変える場合:

```bash
bash scripts/start.sh 8766
```

## 5. Windows と WSL の使い分け

同じチェックアウトを `/mnt/c/...` から使用すると、モデルを共有できます。

| データ | Windows と WSL の扱い |
| --- | --- |
| Python アプリ・画面・ドキュメント | 共通 |
| モデル | 同じチェックアウトなら共通 |
| CLI | Windows は `acemusic.exe`、WSL は `acemusic` |
| 推論用 Python とパッケージ | OS ごとに別途導入 |
| uv キャッシュ | セットアップスクリプトでは Windows / Linux 用に別ディレクトリを指定 |
| 音源・セッション | `outputs/windows` と `outputs/linux` に分離 |

同じ GPU を使うため、Windows と WSL で同時にモデルを起動・生成する運用は避け、一方のサービスを停止して切り替えてください。Windows の実行ファイルを WSL の Linux 用 CLI として流用する必要はありません。

## 6. 既存の ACE Music に接続する

起動スクリプトは接続先を23765番に設定します。既存の別ポートの ACE Music を使う場合は、環境変数を設定して `app.py` を直接起動します。

Windows:

```powershell
$env:ACE_MUSIC_URL = 'http://127.0.0.1:23766'
python app.py --port 8765
```

WSL:

```bash
ACE_MUSIC_URL=http://127.0.0.1:23766 python3 app.py --port 8765
```

アプリを直接起動しても ACE Music 自体は起動しません。歌詞の下書き作成は ACE Music 未接続でも利用できます。

## 7. 設定一覧

| 設定 | 既定値・動作 |
| --- | --- |
| `app.py --port` | 8765。アプリと API の待ち受けポート |
| アプリの待ち受けアドレス | `127.0.0.1` 固定。`--host` オプションは未実装 |
| `ACE_MUSIC_URL` | `http://127.0.0.1:23765`。アプリが接続する ACE Music の URL |
| `ACEMUSIC_HOST` | ACE Music CLI が接続するサービス。起動スクリプト内で設定 |
| `UV_CACHE_DIR` | セットアップ中に OS ごとの `.runtime/uv-cache-*` へ設定 |
| CLI バージョン | セットアップの取得先は v0.1.2 に固定 |

`.env` の自動読み込みはありません。環境変数は起動するシェルで設定してください。

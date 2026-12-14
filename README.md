# LyricSpeak

会話を貼り付け、歌詞を編集し、ACE Music v1 Flash で日本語ラップ音源を生成するローカル Web アプリ。

導入・使い方・API・構成・運用・開発の詳細は [ドキュメント目次](docs/README.md) を参照してください。

- 「Yo!Yo!」から始まる歌詞の下書き。会話の内容を残し、話題に合わせて「感情／残響」「期待／未来」などの韻を加えます（ローカルの定型表現による変換）。
- 歌詞編集、Party rap / Drum & bass / Speed rap など10スタイル＋おまかせ（既定）、60〜200 BPM・長さの指定
- ボーカルの指定（おまかせ・男性・女性・中性的）
- 生成状態の表示、停止、完成した FLAC の再生・保存
- アプリ本体は Python 3.10+ の標準ライブラリのみ。Windows / WSL2 Linux 共通

## Windows

Python 3.10+、NVIDIA ドライバー、約25 GB以上の空き容量が必要です。初回は依存環境と約8 GBのモデルをダウンロードします。

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

ブラウザーで <http://localhost:8765> を開きます。実行ポリシーの指定はその PowerShell プロセスだけに適用されます。

## WSL2 / Linux (x86_64)

WSL2 内で `python3`、`curl`、`nvidia-smi` が使える状態にしてください。Windows 側に WSL 対応 NVIDIA ドライバーが必要です。

```bash
bash scripts/setup.sh
bash scripts/start.sh
```

Windows のブラウザーから <http://localhost:8765> を開きます。Windows と WSL の Python 環境・実行ファイルは別々です。同じチェックアウトならモデルを `.runtime/data/acemusic/models` で共有できます。両環境での同時生成は避けてください。

## 使用方法

外部プログラムからは `POST http://127.0.0.1:8765/api/rap` に `conversation` を送ると、歌詞化から音源生成まで実行できます。状態確認・FLAC取得・Pythonサンプルは [API仕様](docs/API.md) を参照してください。[OpenAPI JSON](static/openapi.json) も用意しています。

1. 会話を貼り付けて「歌詞の下書きを作る」。
2. 歌詞を編集し、スタイル・BPM・長さを選ぶ。長い会話は指定した秒数に収まるよう短くしてください。
3. 「ラップ音源を生成する」。完成すると再生・保存できます。

RTX 3050 6 GB 向けに起動スクリプトは INT4 と `--staged` を指定しています。段階生成のため完成後に再生します。生成速度・発音・歌詞への忠実さは環境とモデルに依存します。

アプリだけ起動する場合（ACE Music 未接続でも歌詞の整形は使えます）：

```bash
python app.py
# WSL: python3 app.py
```

既存サービスを使う場合は `ACE_MUSIC_URL` にアドレスを指定してアプリを起動します。標準は `http://127.0.0.1:23765`。Windows と WSL で、それぞれアプリと ACE Music を同じ環境から起動してください。

アプリは Ctrl+C で終了します。バックグラウンドの ACE Music と GPUメモリを解放するには次を実行します。

```powershell
# Windows
.tools/bin/acemusic.exe service stop
```

```bash
# WSL
.tools/bin/acemusic service stop
```

## ファイルと検証

`.tools/` に CLI、`.runtime/` にモデル、`outputs/windows` または `outputs/linux` に生成結果を置きます。ACE Music の推論環境・設定は公式 CLI の OS ごとの保存先にも作成されます。これらは Git の対象外です。入力した歌詞は ACE Music の生成セッションに保存されます。

```bash
python -m unittest discover -s tests -v
node --check static/app.js
```

テストは入力検証、歌詞化、ACE Music へのリクエスト、音源転送を確認します。実際のモデルによる音源生成とは別の検証です。

2026-12-14 の検証: Windows 11 / Python 3.11 と WSL2 Ubuntu 26.04 / Python 3.14 で6テストが成功。両環境に ACE Music 0.1.2 と推論環境を導入し、WSL の CUDA GPU 認識を確認しました。Windows の RTX 3050 6 GB で15秒・48 kHz・ステレオの FLAC を実生成し、アプリ経由で保存できました（`outputs/sample.flac`）。初回起動は約258秒、サンプル生成は約85秒。WSL 側の実音源生成は未検証です。

参照: [公式インストール](https://github.com/ACE-Music/ACE-Music-V1-Flash/blob/main/docs/INSTALL.md) / [HTTP API](https://github.com/ACE-Music/ACE-Music-V1-Flash/blob/main/docs/API.md) / [モデルとライセンス](https://huggingface.co/ACE-Music/ACE-Music-V1-Flash)

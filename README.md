# podcast-eikaiwa365

NHK「ラジオ英会話」の学習内容を再構築し、自分用の YouTube ポッドキャストを作成するプロジェクトです。

## 目的

- ラジオ英会話で学んだ表現・例文を、繰り返し聞きやすい形に再構成する
- 再構成したコンテンツを、自分専用の YouTube ポッドキャストとして配信する

## ステータス

MVP: 聴き逃し配信から 1 週間分（月〜金）を取得・文字起こしし、Claude で 7 日分の台本に再構成するところまで。

## 技術スタック

| 用途 | 採用 |
| --- | --- |
| 言語・環境 | Python 3.12+ / uv / pytest |
| 番組一覧 | らじる★らじる 聴き逃し API（`radio-api/app/v1/web/ondemand/series`） |
| 音声取得 | ffmpeg（HLS → mp3） |
| 文字起こし | faster-whisper（ローカル実行、`large-v3`） |
| 台本の再構成 | Claude Code セッションが [prompts/restructure-week.md](prompts/restructure-week.md) に従って実行（追加課金なし）。任意で Claude API 版も可 |
| 読み上げ（予定） | TTS（Google Cloud TTS / OpenAI TTS などを比較予定） |
| 動画化・投稿（予定） | ffmpeg（静止画 + 字幕）/ YouTube Data API（限定公開） |

## 使い方

聴き逃し配信は日本国内からのアクセスが前提のため、取得と文字起こしは手元の PC で実行します。

```sh
uv sync --extra transcribe
uv run eikaiwa365 fetch "https://www.nhk.or.jp/radio/ondemand/detail.html?p=PMMJ59J6N2_01"
```

続けて Claude Code に「prompts/restructure-week.md に従って data/weeks/<月曜のMMDD> を再構成して」と頼むと、7 日分の台本ができます（サブスクリプションの範囲内）。

Claude API を使う場合（従量課金、1 週間分で 1〜2 ドル程度の見込み）:

```sh
uv sync --extra api
export ANTHROPIC_API_KEY=...
uv run eikaiwa365 restructure data/weeks/<月曜のMMDD>
```

出力は `data/weeks/<MMDD>/`（`audio/`, `transcripts/`, `scripts/plan.json`, `scripts/day1.txt`〜`day7.txt`）。`data/` は git 管理外です。

テスト: `uv run pytest`

## 注意

本プロジェクトは個人の学習用途です。NHK の番組音声やテキストなどの著作物を公開・再配布しないよう注意してください。

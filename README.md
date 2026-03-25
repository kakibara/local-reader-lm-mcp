# local-reader-lm-mcp

ReaderLM-v2 をローカルで動かし、HTML→Markdown/JSON 変換を MCP ツールとして Cursor から呼び出せるサーバー。

Apple Silicon の MLX フレームワークを使って **クラウド API 不要・完全ローカル** で動作する。

---

## 機能 (MCP ツール)

| ツール名 | 説明 |
|---|---|
| `read_url` | URL を指定するとページを取得し Markdown に変換して返す |
| `html_to_markdown` | 生 HTML 文字列を Markdown に変換して返す |
| `extract_json` | URL または HTML と JSON スキーマを渡すと構造化 JSON を抽出して返す |

---

## セットアップ

### 必要環境

- macOS 14 (Sonoma) 以降
- Apple Silicon (M1 〜 M4)
- RAM 16 GB 以上推奨 (8 GB でも 4-bit 量子化なら動作可能)
- Python 3.12 以上
- [uv](https://docs.astral.sh/uv/) パッケージマネージャー

### 1. 依存パッケージのインストール

```bash
cd /Users/akiyuki.sakakibara/gits/local-reader-lm-mcp
uv sync
```

初回 MCP ツール呼び出し時にモデル (`mlx-community/jinaai-ReaderLM-v2`, 約 1 GB) が
Hugging Face Hub から自動ダウンロードされ、`~/.cache/huggingface/` にキャッシュされる。

### 2. 設定ファイルの準備 (任意)

```bash
cp .env.example .env
# .env を編集して各パラメーターを調整する
```

### 3. Cursor への登録

このプロジェクトの `.cursor/mcp.json` が既に設定済み。
Cursor を再起動すると `local-readerlm` サーバーが自動で認識される。

グローバルに使いたい場合は `~/.cursor/mcp.json` に同じ内容をマージする。

---

## 動作確認

```bash
# MCP サーバーを手動で起動してツール一覧を確認する
uv run readerlm-mcp
```

---

## パフォーマンス設定 (任意)

長文 HTML (10 万トークン超) を処理する場合、macOS の有線メモリ上限を緩和すると安定する:

```bash
# システムメモリの 75% 程度を指定 (例: 24 GB Mac の場合)
sudo sysctl iogpu.wired_limit_mb=18432
```

macOS 15 以降でのみ有効。再起動するとデフォルト値に戻る。

---

## モデルの選択

`.env` または `.cursor/mcp.json` の `READERLM_MODEL` を変更することで精度/速度を調整できる:

| モデル ID | サイズ | 推奨 RAM | 特徴 |
|---|---|---|---|
| `mlx-community/jinaai-ReaderLM-v2` | ~1 GB | 8 GB+ | 4-bit 量子化、デフォルト |
| `mlx-community/jinaai-ReaderLM-v2-8bit` | ~2 GB | 16 GB+ | 8-bit 量子化、より高精度 |

---

## プロジェクト構成

```
local-reader-lm-mcp/
├── pyproject.toml
├── .env.example
├── .cursor/mcp.json          # Cursor MCP 登録設定
├── README.md
├── README_doc.md             # ドキュメント索引
├── progress.md               # 開発進捗記録
└── src/readerlm_mcp/
    ├── __init__.py
    ├── server.py             # MCP サーバー (FastMCP)
    ├── reader_client.py      # MLX 推論クライアント
    └── html_cleaner.py       # HTML 前処理
```

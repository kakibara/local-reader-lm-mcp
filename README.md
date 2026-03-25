# local-reader-lm-mcp

[![CI](https://github.com/kakibara/local-reader-lm-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/kakibara/local-reader-lm-mcp/actions/workflows/ci.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Platform: Apple Silicon](https://img.shields.io/badge/platform-macOS%20Apple%20Silicon-lightgrey)](https://www.apple.com/mac/)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)

[ReaderLM-v2](https://huggingface.co/jinaai/ReaderLM-v2) をローカルで動かし、HTML → Markdown / JSON 変換を MCP ツールとして各種 AI エディタから呼び出せるサーバー。

Apple Silicon の [MLX](https://github.com/ml-explore/mlx) フレームワークを使って **クラウド API 不要・完全ローカル** で動作する。

---

## 機能 (MCP ツール)

| ツール名 | 説明 |
|---|---|
| `read_url` | URL を指定するとページを取得し Markdown に変換して返す |
| `html_to_markdown` | 生 HTML 文字列を Markdown に変換して返す |
| `extract_json` | URL または HTML と JSON スキーマを渡すと構造化 JSON を抽出して返す |

---

## 必要環境

- macOS 14 (Sonoma) 以降
- Apple Silicon (M1 〜 M4)
- RAM 16 GB 以上推奨 (8 GB でも 4-bit 量子化なら動作可能)
- Python 3.12 以上
- [uv](https://docs.astral.sh/uv/) パッケージマネージャー

---

## セットアップ

### 1. リポジトリのクローン

```bash
git clone https://github.com/kakibara/local-reader-lm-mcp.git
cd local-reader-lm-mcp
```

### 2. 依存パッケージのインストール

```bash
uv sync
```

初回の MCP ツール呼び出し時にモデル (`mlx-community/jinaai-ReaderLM-v2`、約 1 GB) が
Hugging Face Hub から自動ダウンロードされ `~/.cache/huggingface/` にキャッシュされる。

### 3. 設定ファイルの準備 (任意)

```bash
cp .env.example .env
# .env を編集して各パラメーターを調整する
```

### 4. MCP クライアントへの登録

以下の設定で使用する `/path/to/local-reader-lm-mcp` は、クローンしたリポジトリの絶対パスに置き換えてください。

#### Cursor

**プロジェクト単位 (推奨)**

このプロジェクトの `.cursor/mcp.json` が既に設定済み。Cursor を再起動すると `local-readerlm` サーバーが自動で認識される。

**グローバル設定 (全プロジェクトで使う場合)**

`~/.cursor/mcp.json` に以下の内容をマージする:

```json
{
  "mcpServers": {
    "local-readerlm": {
      "command": "uv",
      "args": [
        "--project",
        "/path/to/local-reader-lm-mcp",
        "run",
        "readerlm-mcp"
      ],
      "env": {
        "READERLM_MODEL": "mlx-community/jinaai-ReaderLM-v2",
        "READERLM_MAX_NEW_TOKENS": "8192",
        "READERLM_TEMPERATURE": "0.0",
        "READERLM_MAX_INPUT_TOKENS": "65536",
        "LOG_LEVEL": "INFO"
      }
    }
  }
}
```

---

#### Claude Desktop

設定ファイルを開いて `mcpServers` セクションに追記する。

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "local-readerlm": {
      "command": "uv",
      "args": [
        "--project",
        "/path/to/local-reader-lm-mcp",
        "run",
        "readerlm-mcp"
      ],
      "env": {
        "READERLM_MODEL": "mlx-community/jinaai-ReaderLM-v2",
        "READERLM_MAX_NEW_TOKENS": "8192",
        "READERLM_TEMPERATURE": "0.0",
        "READERLM_MAX_INPUT_TOKENS": "65536",
        "LOG_LEVEL": "INFO"
      }
    }
  }
}
```

設定後は Claude Desktop を再起動する。

---

#### Claude Code (CLI)

```bash
claude mcp add --scope user local-readerlm \
  -- uv --project /path/to/local-reader-lm-mcp run readerlm-mcp
```

環境変数を指定したい場合は `-e` オプションを使う:

```bash
claude mcp add --scope user local-readerlm \
  -e READERLM_MODEL=mlx-community/jinaai-ReaderLM-v2 \
  -e READERLM_MAX_NEW_TOKENS=8192 \
  -e READERLM_TEMPERATURE=0.0 \
  -e READERLM_MAX_INPUT_TOKENS=65536 \
  -- uv --project /path/to/local-reader-lm-mcp run readerlm-mcp
```

登録確認:

```bash
claude mcp list
```

---

#### Windsurf

`~/.codeium/windsurf/mcp_config.json` を編集して `mcpServers` セクションに追記する:

```json
{
  "mcpServers": {
    "local-readerlm": {
      "command": "uv",
      "args": [
        "--project",
        "/path/to/local-reader-lm-mcp",
        "run",
        "readerlm-mcp"
      ],
      "env": {
        "READERLM_MODEL": "mlx-community/jinaai-ReaderLM-v2",
        "READERLM_MAX_NEW_TOKENS": "8192",
        "READERLM_TEMPERATURE": "0.0",
        "READERLM_MAX_INPUT_TOKENS": "65536",
        "LOG_LEVEL": "INFO"
      }
    }
  }
}
```

設定後は Windsurf を再起動する。

---

#### VS Code (GitHub Copilot Agent Mode)

ワークスペースルートに `.vscode/mcp.json` を作成する:

```json
{
  "servers": {
    "local-readerlm": {
      "type": "stdio",
      "command": "uv",
      "args": [
        "--project",
        "/path/to/local-reader-lm-mcp",
        "run",
        "readerlm-mcp"
      ],
      "env": {
        "READERLM_MODEL": "mlx-community/jinaai-ReaderLM-v2",
        "READERLM_MAX_NEW_TOKENS": "8192",
        "READERLM_TEMPERATURE": "0.0",
        "READERLM_MAX_INPUT_TOKENS": "65536",
        "LOG_LEVEL": "INFO"
      }
    }
  }
}
```

> VS Code 1.99 以降 + GitHub Copilot 拡張機能が必要。Agent モードのチャットから各ツールが利用できる。

---

## 動作確認

```bash
# MCP サーバーを手動起動してツール一覧を確認する
uv run readerlm-mcp
```

---

## モデルの選択

`.env` または各クライアントの設定ファイルで `READERLM_MODEL` を変更することで精度と速度を調整できる。

| モデル ID | サイズ | 推奨 RAM | 特徴 |
|---|---|---|---|
| `mlx-community/jinaai-ReaderLM-v2` | ~1 GB | 8 GB+ | 4-bit 量子化、デフォルト |
| `mlx-community/jinaai-ReaderLM-v2-8bit` | ~2 GB | 16 GB+ | 8-bit 量子化、より高精度 |

---

## パフォーマンス設定 (任意)

長文 HTML (10 万トークン超) を処理する場合、macOS の有線メモリ上限を緩和すると安定する:

```bash
# システムメモリの 75% 程度を指定 (例: 24 GB Mac の場合)
sudo sysctl iogpu.wired_limit_mb=18432
```

> macOS 15 以降でのみ有効。再起動するとデフォルト値に戻る。

---

## 開発

```bash
# テストの実行
uv run pytest tests/ -v

# リントと書式チェック
uv tool run ruff check src/ tests/
uv tool run ruff format --check src/ tests/
```

---

## プロジェクト構成

```
local-reader-lm-mcp/
├── .github/workflows/ci.yml  # GitHub Actions CI
├── .cursor/mcp.json          # Cursor MCP 登録設定
├── src/readerlm_mcp/
│   ├── server.py             # MCP サーバー (FastMCP)
│   ├── reader_client.py      # MLX 推論クライアント
│   └── html_cleaner.py       # HTML 前処理
├── tests/                    # pytest テスト群
├── scripts/sample_client.py  # 動作確認用サンプル
├── pyproject.toml
├── .env.example
└── README.md
```

---

## ライセンス

[MIT](LICENSE)

# 開発進捗記録

## 2026-03-25

### 完了タスク

- [x] `research_readerlmv2.md` に基づきプロジェクト構成を決定
- [x] `pyproject.toml` 作成 (uv プロジェクト、依存: mcp[cli], mlx-lm, httpx, beautifulsoup4, lxml, python-dotenv)
- [x] `src/readerlm_mcp/html_cleaner.py` 実装 (Jina AI 推奨の正規表現クリーニングパイプライン)
- [x] `src/readerlm_mcp/reader_client.py` 実装 (MLX lazy singleton、html_to_markdown / extract_json)
- [x] `src/readerlm_mcp/server.py` 実装 (FastMCP による 3 ツール公開: read_url / html_to_markdown / extract_json)
- [x] `.env.example` 作成
- [x] `.cursor/mcp.json` 作成 (Cursor MCP 登録設定)
- [x] `README.md` / `README_doc.md` 作成

### 設計上の決定事項

| 項目 | 決定内容 | 理由 |
|---|---|---|
| バックエンド | MLX (mlx-lm) | Apple Silicon 最適化、最速推論 (60-90 tokens/s)、Ollama 不要 |
| モデル | mlx-community/jinaai-ReaderLM-v2 | 4-bit 量子化、~1 GB、HF Hub から自動取得 |
| モデルロード | Lazy singleton (プロセス内キャッシュ) | 初回以外の呼び出しコストを排除 |
| トランスポート | stdio | Cursor MCP の標準プロトコル |

### 次のステップ (未着手)

- [ ] `uv sync` によるインストール検証
- [ ] 実際のウェブページでの変換精度テスト
- [ ] `READERLM_MAX_INPUT_TOKENS` の上限チューニング (RAM 量別)
- [ ] ストリーミング出力対応の検討

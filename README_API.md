# readerlm_mcp — Python ライブラリ API リファレンス

Apple Silicon 上で **ReaderLM-v2**（MLX 推論）をローカル実行し、HTML を Markdown / JSON に変換する Python ライブラリです。外部 API への通信は一切行いません。

> MCP サーバーとしての利用方法は [README.md](README.md) を参照してください。

---

## 目次

1. [インストール](#インストール)
2. [クイックスタート](#クイックスタート)
3. [ハイレベル API](#ハイレベル-api)
   - [html_to_markdown](#html_to_markdown)
   - [read_url](#read_url)
   - [read_url_async](#read_url_async)
   - [extract_json](#extract_json)
   - [extract_json_async](#extract_json_async)
4. [ローレベルユーティリティ](#ローレベルユーティリティ)
   - [fetch_html / fetch_html_async](#fetch_html--fetch_html_async)
   - [clean_html](#clean_html)
   - [prepare_html](#prepare_html)
   - [estimate_token_count](#estimate_token_count)
5. [環境変数](#環境変数)
6. [エラーハンドリング](#エラーハンドリング)
7. [非同期フレームワークでの利用](#非同期フレームワークでの利用)
8. [依存関係](#依存関係)

---

## インストール

### ライブラリのみ（MCP サーバー不要）

```bash
pip install local-reader-lm-mcp
```

または `uv` を使う場合:

```bash
uv add local-reader-lm-mcp
```

### MCP サーバー込み（フル機能）

```bash
pip install "local-reader-lm-mcp[mcp]"
```

> **注意:** このパッケージは Apple Silicon（M1/M2/M3/M4）搭載 Mac でのみ動作します。`mlx-lm` が Metal GPU を使用して推論を行います。

---

## クイックスタート

```python
import readerlm_mcp as rlm

# URL を Markdown に変換
md = rlm.read_url("https://example.com")
print(md)

# HTML 文字列を Markdown に変換
md = rlm.html_to_markdown("<h1>Hello</h1><p>World</p>")
print(md)

# JSON スキーマで構造化データを抽出
schema = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string"},
    },
    "required": ["title"],
}
result = rlm.extract_json(schema, url="https://example.com")
print(result)  # JSON 文字列
```

---

## ハイレベル API

### `html_to_markdown`

HTML 文字列を Markdown に変換します（同期）。

```python
readerlm_mcp.html_to_markdown(html: str, clean: bool = True) -> str
```

**引数**

| 引数 | 型 | デフォルト | 説明 |
|------|-----|-----------|------|
| `html` | `str` | — | 変換対象の HTML 文字列（フルページ・断片いずれも可） |
| `clean` | `bool` | `True` | `True` の場合、`<script>` / `<style>` / Base64画像などのノイズを推論前に除去する |

**戻り値:** `str` — Markdown テキスト

**使用例**

```python
import readerlm_mcp as rlm

html = """
<html>
  <body>
    <h1>ニュース記事タイトル</h1>
    <p>本文テキストがここに入ります。</p>
    <script>console.log('ad tracker');</script>
  </body>
</html>
"""

md = rlm.html_to_markdown(html)
print(md)
# # ニュース記事タイトル
# 本文テキストがここに入ります。

# ノイズ除去をスキップしてそのままモデルに渡す（通常不要）
md_raw = rlm.html_to_markdown(html, clean=False)
```

---

### `read_url`

URL をフェッチしてメインコンテンツを Markdown に変換します（同期）。

```python
readerlm_mcp.read_url(url: str, clean: bool = True) -> str
```

**引数**

| 引数 | 型 | デフォルト | 説明 |
|------|-----|-----------|------|
| `url` | `str` | — | 取得するページの完全な URL |
| `clean` | `bool` | `True` | 推論前にノイズを除去するか否か |

**戻り値:** `str` — Markdown テキスト

**例外:** `httpx.HTTPStatusError` — HTTP 4xx / 5xx レスポンス時

**使用例**

```python
import readerlm_mcp as rlm

md = rlm.read_url("https://docs.python.org/3/library/asyncio.html")
print(md[:500])
```

---

### `read_url_async`

URL をフェッチしてメインコンテンツを Markdown に変換します（非同期）。

```python
await readerlm_mcp.read_url_async(url: str, clean: bool = True) -> str
```

**引数・戻り値は `read_url` と同一です。**

**使用例**

```python
import asyncio
import readerlm_mcp as rlm

async def main():
    md = await rlm.read_url_async("https://example.com")
    print(md)

asyncio.run(main())
```

---

### `extract_json`

URL または HTML 文字列から JSON スキーマに基づいて構造化データを抽出します（同期）。

```python
readerlm_mcp.extract_json(
    schema: dict[str, Any] | str,
    *,
    url: str | None = None,
    html: str | None = None,
    clean: bool = True,
) -> str
```

**引数**

| 引数 | 型 | デフォルト | 説明 |
|------|-----|-----------|------|
| `schema` | `dict` \| `str` | — | 抽出したい構造を表す JSON Schema（dict または JSON エンコード文字列） |
| `url` | `str \| None` | `None` | 取得・抽出する URL（`html` と排他） |
| `html` | `str \| None` | `None` | 抽出対象の HTML 文字列（`url` と排他） |
| `clean` | `bool` | `True` | 推論前にノイズを除去するか否か |

**戻り値:** `str` — スキーマに従った JSON 文字列

**例外:**
- `ValueError` — `url` と `html` の両方が指定された場合、またはどちらも指定されていない場合
- `httpx.HTTPStatusError` — HTTP 4xx / 5xx レスポンス時

**使用例（オブジェクト抽出）**

```python
import json
import readerlm_mcp as rlm

schema = {
    "type": "object",
    "properties": {
        "title":       {"type": "string"},
        "author":      {"type": "string"},
        "published_at": {"type": "string"},
        "summary":     {"type": "string"},
    },
    "required": ["title"],
}

result_str = rlm.extract_json(schema, url="https://example.com/article")
result = json.loads(result_str)
print(result["title"])
```

**使用例（配列抽出）**

```python
import json
import readerlm_mcp as rlm

schema = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "name":  {"type": "string"},
            "price": {"type": "string"},
            "url":   {"type": "string"},
        },
    },
}

result_str = rlm.extract_json(schema, url="https://example.com/products")
products = json.loads(result_str)
for p in products:
    print(p["name"], p["price"])
```

**使用例（HTML 文字列から抽出）**

```python
import readerlm_mcp as rlm

html = "<div><h2>商品名</h2><span class='price'>¥1,980</span></div>"
schema = {
    "type": "object",
    "properties": {
        "name":  {"type": "string"},
        "price": {"type": "string"},
    },
}

result = rlm.extract_json(schema, html=html)
print(result)  # {"name": "商品名", "price": "¥1,980"}
```

---

### `extract_json_async`

URL または HTML 文字列から構造化データを抽出します（非同期）。

```python
await readerlm_mcp.extract_json_async(
    schema: dict[str, Any] | str,
    *,
    url: str | None = None,
    html: str | None = None,
    clean: bool = True,
) -> str
```

**引数・戻り値・例外は `extract_json` と同一です。**

**使用例**

```python
import asyncio
import json
import readerlm_mcp as rlm

async def scrape_article(url: str) -> dict:
    schema = {
        "type": "object",
        "properties": {
            "title":   {"type": "string"},
            "content": {"type": "string"},
        },
    }
    result = await rlm.extract_json_async(schema, url=url)
    return json.loads(result)

data = asyncio.run(scrape_article("https://example.com"))
```

---

## ローレベルユーティリティ

高度な使い方や処理パイプラインのカスタマイズが必要な場合に直接利用できます。

### `fetch_html` / `fetch_html_async`

```python
readerlm_mcp.fetch_html(url: str, timeout: float | None = None) -> str
await readerlm_mcp.fetch_html_async(url: str, timeout: float | None = None) -> str
```

URL から生の HTML テキストを取得します。`follow_redirects=True` でリダイレクトを自動追従します。

**引数**

| 引数 | 型 | デフォルト | 説明 |
|------|-----|-----------|------|
| `url` | `str` | — | 取得する URL |
| `timeout` | `float \| None` | `None` | タイムアウト秒数。`None` の場合は環境変数 `FETCH_TIMEOUT_SECONDS`（デフォルト 30 秒）を使用 |

**使用例**

```python
import readerlm_mcp as rlm

raw_html = rlm.fetch_html("https://example.com", timeout=10.0)
print(len(raw_html), "文字の HTML を取得")
```

---

### `clean_html`

```python
readerlm_mcp.clean_html(html: str) -> str
```

HTML からノイズ要素（`<script>`, `<style>`, `<meta>`, HTMLコメント, `<link>`, Base64インライン画像, SVG本体）を除去します。トークン数を 50〜90% 削減し、モデルが本文に集中できるようにします。

**使用例**

```python
import readerlm_mcp as rlm

raw = "<html>...<script>tracker();</script><p>本文</p>...</html>"
cleaned = rlm.clean_html(raw)
print(cleaned)
```

---

### `prepare_html`

```python
readerlm_mcp.prepare_html(raw_html: str, clean: bool = True) -> str
```

推論前の標準前処理ステップです。`clean_html` を適用し、推定トークン数が上限（`READERLM_MAX_INPUT_TOKENS`）を超える場合に警告を出力します。

**使用例**

```python
import readerlm_mcp as rlm

raw_html = rlm.fetch_html("https://example.com")
prepared = rlm.prepare_html(raw_html)
# 以降、prepared を独自のパイプラインに渡す
```

---

### `estimate_token_count`

```python
readerlm_mcp.estimate_token_count(text: str) -> int
```

テキストの概算トークン数を返します（4文字 ≈ 1トークンの GPT 方式近似）。

**使用例**

```python
import readerlm_mcp as rlm

html = rlm.fetch_html("https://example.com")
tokens = rlm.estimate_token_count(html)
print(f"約 {tokens:,} トークン")
```

---

## 環境変数

| 変数名 | デフォルト | 説明 |
|--------|-----------|------|
| `FETCH_TIMEOUT_SECONDS` | `30` | HTTP フェッチのタイムアウト秒数 |
| `READERLM_MAX_INPUT_TOKENS` | `65536` | 入力トークン上限。超過時に警告を出力（推論自体は継続） |
| `LOG_LEVEL` | `INFO` | ログレベル（`DEBUG` / `INFO` / `WARNING` / `ERROR`） |

`.env` ファイルを使う場合（MCP サーバーを `python-dotenv` と組み合わせる場合のみ自動読み込みされます。ライブラリとして使う場合は自前で読み込んでください）:

```python
from dotenv import load_dotenv
load_dotenv()

import readerlm_mcp as rlm
```

---

## エラーハンドリング

```python
import json
import httpx
import readerlm_mcp as rlm

try:
    md = rlm.read_url("https://example.com/not-found")
except httpx.HTTPStatusError as e:
    print(f"HTTP エラー: {e.response.status_code}")
except httpx.RequestError as e:
    print(f"ネットワークエラー: {e}")

try:
    result = rlm.extract_json({}, url="https://example.com", html="<p>test</p>")
except ValueError as e:
    print(f"引数エラー: {e}")
    # "Provide either 'url' or 'html', not both."

# JSON のパースが必要な場合
result_str = rlm.extract_json({"type": "object", "properties": {"title": {"type": "string"}}},
                               url="https://example.com")
try:
    data = json.loads(result_str)
except json.JSONDecodeError:
    print("モデルが有効な JSON を返しませんでした")
```

---

## 非同期フレームワークでの利用

### FastAPI

```python
from fastapi import FastAPI
import readerlm_mcp as rlm
import json

app = FastAPI()

@app.get("/read")
async def read_page(url: str):
    md = await rlm.read_url_async(url)
    return {"markdown": md}

@app.get("/extract")
async def extract_data(url: str):
    schema = {
        "type": "object",
        "properties": {
            "title":   {"type": "string"},
            "summary": {"type": "string"},
        },
    }
    result = await rlm.extract_json_async(schema, url=url)
    return json.loads(result)
```

### 複数 URL の並行処理

```python
import asyncio
import readerlm_mcp as rlm

async def batch_read(urls: list[str]) -> list[str]:
    tasks = [rlm.read_url_async(url) for url in urls]
    return await asyncio.gather(*tasks)

urls = [
    "https://example.com/article/1",
    "https://example.com/article/2",
    "https://example.com/article/3",
]
results = asyncio.run(batch_read(urls))
for url, md in zip(urls, results):
    print(f"--- {url} ---")
    print(md[:200])
```

---

## 依存関係

| パッケージ | 用途 |
|-----------|------|
| `mlx-lm >= 0.21.0` | Apple Silicon (MLX) 上での ReaderLM-v2 推論 |
| `httpx >= 0.27.0` | 同期・非同期 HTTP クライアント |
| `beautifulsoup4 >= 4.12.0` | HTML パース |
| `lxml >= 5.2.0` | BeautifulSoup のバックエンドパーサー |

MCP サーバー機能も必要な場合は追加で:

| パッケージ | 用途 |
|-----------|------|
| `mcp[cli] >= 1.4.0` | MCP サーバーフレームワーク |
| `python-dotenv >= 1.0.0` | `.env` ファイルの読み込み |

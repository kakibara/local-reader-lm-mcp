"""MCP サーバーへ直接リクエストを投げる動作確認スクリプト。

MCPプロトコル (JSON-RPC 2.0 over stdio) を使ってサーバーと通信する。

使用方法:
    uv run python scripts/sample_client.py [--tool TOOL] [--url URL] [--html HTML]

オプション:
    --tool      実行するツール名 (list / read_url / html_to_markdown / extract_json)
                省略時は "list" (ツール一覧の表示)
    --url       read_url / extract_json で使う URL
    --html      html_to_markdown / extract_json で使う HTML 文字列
    --schema    extract_json で使う JSON スキーマ文字列
    --timeout   推論タイムアウト秒数 (デフォルト: 300)

例:
    # ツール一覧を表示
    uv run python scripts/sample_client.py

    # URL を Markdown に変換
    uv run python scripts/sample_client.py --tool read_url --url https://example.com

    # HTML 文字列を Markdown に変換
    uv run python scripts/sample_client.py --tool html_to_markdown \\
        --html '<h1>Hello</h1><p>World</p>'

    # URL から構造化 JSON を抽出
    uv run python scripts/sample_client.py --tool extract_json \\
        --url https://example.com \\
        --schema '{"type":"object","properties":{"title":{"type":"string"}}}'
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# プロジェクトルートを特定
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# JSON-RPC ヘルパー
# ---------------------------------------------------------------------------

def _make_request(method: str, params: dict[str, Any], req_id: int = 1) -> bytes:
    """JSON-RPC 2.0 リクエストを改行終端のバイト列として返す。"""
    payload = {
        "jsonrpc": "2.0",
        "id": req_id,
        "method": method,
        "params": params,
    }
    return (json.dumps(payload, ensure_ascii=False) + "\n").encode()


def _make_notification(method: str, params: dict[str, Any]) -> bytes:
    """JSON-RPC 2.0 通知 (id なし) を返す。"""
    payload = {
        "jsonrpc": "2.0",
        "method": method,
        "params": params,
    }
    return (json.dumps(payload, ensure_ascii=False) + "\n").encode()


def _read_response(proc: subprocess.Popen[bytes], timeout: float = 300.0) -> dict[str, Any]:
    """サーバーの stdout から1行読み取り、JSON をパースして返す。"""
    assert proc.stdout is not None
    deadline = time.monotonic() + timeout
    while True:
        if time.monotonic() > deadline:
            raise TimeoutError(f"レスポンスが {timeout} 秒以内に返りませんでした")

        # プロセスが死んでいたらエラー
        ret = proc.poll()
        if ret is not None:
            stderr_out = proc.stderr.read().decode(errors="replace") if proc.stderr else ""
            raise RuntimeError(
                f"サーバープロセスが終了しました (exit={ret})\nstderr:\n{stderr_out}"
            )

        line = proc.stdout.readline()
        if not line:
            time.sleep(0.05)
            continue

        line = line.strip()
        if not line:
            continue

        return json.loads(line)


# ---------------------------------------------------------------------------
# MCP セッション管理
# ---------------------------------------------------------------------------

class MCPSession:
    """stdio 経由で MCP サーバーと通信するシンプルなセッション。"""

    def __init__(self, timeout: float = 300.0) -> None:
        self.timeout = timeout
        self._req_id = 0
        self.proc: subprocess.Popen[bytes] | None = None

    def __enter__(self) -> "MCPSession":
        self._start()
        return self

    def __exit__(self, *_: Any) -> None:
        self._stop()

    # ------------------------------------------------------------------

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    def _start(self) -> None:
        """uv run readerlm-mcp をサブプロセスとして起動する。"""
        print("▶ MCPサーバーを起動中 …")
        self.proc = subprocess.Popen(
            ["uv", "run", "readerlm-mcp"],
            cwd=REPO_ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self._initialize()

    def _stop(self) -> None:
        if self.proc is None:
            return
        try:
            assert self.proc.stdin is not None
            self.proc.stdin.close()
        except OSError:
            pass
        self.proc.terminate()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        print("■ MCPサーバーを終了しました")

    def _send(self, data: bytes) -> None:
        assert self.proc is not None and self.proc.stdin is not None
        self.proc.stdin.write(data)
        self.proc.stdin.flush()

    def _recv(self) -> dict[str, Any]:
        assert self.proc is not None
        return _read_response(self.proc, timeout=self.timeout)

    def _initialize(self) -> None:
        """MCP ハンドシェイク (initialize → initialized 通知)。"""
        req_id = self._next_id()
        self._send(_make_request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "sample_client", "version": "0.1.0"},
            },
            req_id,
        ))
        resp = self._recv()
        _check_response(resp, req_id, label="initialize")

        # initialized 通知を送る (id なし)
        self._send(_make_notification("notifications/initialized", {}))
        print("✓ ハンドシェイク完了\n")

    # ------------------------------------------------------------------
    # 公開メソッド
    # ------------------------------------------------------------------

    def list_tools(self) -> list[dict[str, Any]]:
        """利用可能なツール一覧を取得する。"""
        req_id = self._next_id()
        self._send(_make_request("tools/list", {}, req_id))
        resp = self._recv()
        _check_response(resp, req_id, label="tools/list")
        return resp["result"].get("tools", [])

    def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        """ツールを呼び出してレスポンスを返す。"""
        req_id = self._next_id()
        self._send(_make_request(
            "tools/call",
            {"name": name, "arguments": arguments},
            req_id,
        ))
        resp = self._recv()
        _check_response(resp, req_id, label=f"tools/call:{name}")
        return resp["result"]


# ---------------------------------------------------------------------------
# ユーティリティ
# ---------------------------------------------------------------------------

def _check_response(resp: dict[str, Any], req_id: int, label: str) -> None:
    if "error" in resp:
        err = resp["error"]
        raise RuntimeError(
            f"[{label}] サーバーエラー (code={err.get('code')}): {err.get('message')}"
        )
    if resp.get("id") != req_id:
        raise RuntimeError(
            f"[{label}] 予期しない id: expected={req_id}, got={resp.get('id')}"
        )


def _pretty(obj: Any) -> str:
    if isinstance(obj, (dict, list)):
        return json.dumps(obj, ensure_ascii=False, indent=2)
    return str(obj)


def _print_result(result: Any) -> None:
    """MCP tools/call レスポンスを見やすく表示する。"""
    if isinstance(result, dict):
        content = result.get("content", [])
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                print(item["text"])
            else:
                print(_pretty(item))
    else:
        print(_pretty(result))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="MCP サーバーへ直接リクエストを投げる動作確認スクリプト",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--tool",
        choices=["list", "read_url", "html_to_markdown", "extract_json"],
        default="list",
        help="実行するツール (デフォルト: list)",
    )
    parser.add_argument("--url", help="read_url / extract_json で使う URL")
    parser.add_argument("--html", help="html_to_markdown / extract_json で使う HTML 文字列")
    parser.add_argument(
        "--schema",
        default='{"type":"object","properties":{"title":{"type":"string"},"description":{"type":"string"}}}',
        help="extract_json で使う JSON スキーマ (デフォルト: title + description を抽出)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=300.0,
        help="推論タイムアウト秒数 (デフォルト: 300)",
    )
    parser.add_argument(
        "--no-clean",
        action="store_true",
        default=False,
        help="HTMLのノイズ除去をスキップしてそのままモデルに渡す",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    with MCPSession(timeout=args.timeout) as session:
        # ── ツール一覧 ──────────────────────────────────────────────────
        if args.tool == "list":
            tools = session.list_tools()
            print(f"利用可能なツール ({len(tools)} 件):")
            for t in tools:
                name = t.get("name", "?")
                desc = t.get("description", "").split("\n")[0]
                print(f"  • {name}: {desc}")
            return

        # ── read_url ───────────────────────────────────────────────────
        if args.tool == "read_url":
            if not args.url:
                print("エラー: --url が必要です", file=sys.stderr)
                sys.exit(1)
            clean = not args.no_clean
            print(f"▶ read_url: {args.url} (clean={clean})\n{'─'*60}")
            result = session.call_tool("read_url", {"url": args.url, "clean": clean})
            _print_result(result)
            return

        # ── html_to_markdown ───────────────────────────────────────────
        if args.tool == "html_to_markdown":
            html = args.html or "<h1>Hello, World!</h1><p>This is a <b>test</b>.</p>"
            clean = not args.no_clean
            print(f"▶ html_to_markdown (clean={clean})\n入力HTML:\n{html}\n{'─'*60}")
            result = session.call_tool("html_to_markdown", {"html": html, "clean": clean})
            _print_result(result)
            return

        # ── extract_json ───────────────────────────────────────────────
        if args.tool == "extract_json":
            if not args.url and not args.html:
                print("エラー: --url または --html が必要です", file=sys.stderr)
                sys.exit(1)
            tool_args: dict[str, Any] = {"schema": args.schema}
            if args.url:
                tool_args["url"] = args.url
                print(f"▶ extract_json (url={args.url})\nschema: {args.schema}\n{'─'*60}")
            else:
                tool_args["html"] = args.html
                print(f"▶ extract_json (html)\nschema: {args.schema}\n{'─'*60}")
            result = session.call_tool("extract_json", tool_args)
            _print_result(result)
            return


if __name__ == "__main__":
    main()

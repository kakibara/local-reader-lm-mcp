"""HTTP utilities for fetching raw HTML from URLs.

Provides both synchronous and asynchronous variants so that the library
can be used in ordinary scripts (sync) as well as async frameworks and
the MCP server (async).
"""

from __future__ import annotations

import os

import httpx

_DEFAULT_TIMEOUT = float(os.environ.get("FETCH_TIMEOUT_SECONDS", "30"))
_USER_AGENT = "Mozilla/5.0 (Macintosh; Apple Silicon) local-readerlm-mcp/0.1"


def fetch_html(url: str, timeout: float | None = None) -> str:
    """Fetch *url* and return its raw HTML body (synchronous).

    Args:
        url:     Full URL to fetch.
        timeout: Request timeout in seconds (defaults to ``FETCH_TIMEOUT_SECONDS``
                 env var, or 30 s).

    Returns:
        Raw HTML string.

    Raises:
        httpx.HTTPStatusError: On 4xx / 5xx responses.
    """
    t = timeout if timeout is not None else _DEFAULT_TIMEOUT
    with httpx.Client(follow_redirects=True, timeout=t) as client:
        response = client.get(url, headers={"User-Agent": _USER_AGENT})
        response.raise_for_status()
        return response.text


async def fetch_html_async(url: str, timeout: float | None = None) -> str:
    """Fetch *url* and return its raw HTML body (asynchronous).

    Args:
        url:     Full URL to fetch.
        timeout: Request timeout in seconds (defaults to ``FETCH_TIMEOUT_SECONDS``
                 env var, or 30 s).

    Returns:
        Raw HTML string.

    Raises:
        httpx.HTTPStatusError: On 4xx / 5xx responses.
    """
    t = timeout if timeout is not None else _DEFAULT_TIMEOUT
    async with httpx.AsyncClient(follow_redirects=True, timeout=t) as client:
        response = await client.get(url, headers={"User-Agent": _USER_AGENT})
        response.raise_for_status()
        return response.text

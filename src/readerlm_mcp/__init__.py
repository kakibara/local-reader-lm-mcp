"""readerlm_mcp — HTML → Markdown / JSON via ReaderLM-v2 on Apple Silicon.

This package can be used in two ways:

1. **Python library** — import and call functions directly::

       import readerlm_mcp as rlm

       # Convert a URL to Markdown (sync)
       md = rlm.read_url("https://example.com")

       # Convert an HTML string to Markdown (sync)
       md = rlm.html_to_markdown("<h1>Hello</h1><p>World</p>")

       # Extract structured data as JSON (sync)
       schema = {"type": "object", "properties": {"title": {"type": "string"}}}
       result = rlm.extract_json(schema, url="https://example.com")

       # Async variants are also available
       md = await rlm.read_url_async("https://example.com")
       result = await rlm.extract_json_async(schema, url="https://example.com")

2. **MCP server** — run as a local MCP tool server::

       uv run readerlm-mcp
"""

from __future__ import annotations

import json
import logging
from typing import Any

from .html_cleaner import clean_html, estimate_token_count, prepare_html
from .reader_client import extract_json as _extract_json_raw
from .reader_client import html_to_markdown as _html_to_markdown_raw
from ._fetcher import fetch_html, fetch_html_async

logger = logging.getLogger(__name__)

__all__ = [
    # High-level convenience functions
    "html_to_markdown",
    "read_url",
    "read_url_async",
    "extract_json",
    "extract_json_async",
    # Low-level utilities (re-exported for advanced use)
    "clean_html",
    "estimate_token_count",
    "prepare_html",
    "fetch_html",
    "fetch_html_async",
]


# ---------------------------------------------------------------------------
# html_to_markdown
# ---------------------------------------------------------------------------


def html_to_markdown(html: str, clean: bool = True) -> str:
    """Convert an HTML string to clean Markdown using ReaderLM-v2.

    Args:
        html:  Raw HTML string (full page or fragment).
        clean: Strip scripts, styles, and noise before inference.
               Defaults to ``True``.

    Returns:
        Markdown text.

    Example::

        import readerlm_mcp as rlm
        md = rlm.html_to_markdown("<h1>Hello</h1><p>World</p>")
    """
    return _html_to_markdown_raw(prepare_html(html, clean=clean))


# ---------------------------------------------------------------------------
# read_url / read_url_async
# ---------------------------------------------------------------------------


def read_url(url: str, clean: bool = True) -> str:
    """Fetch a web page and convert its main content to Markdown (synchronous).

    Args:
        url:   Full URL of the page to read.
        clean: Strip scripts, styles, and noise before inference.
               Defaults to ``True``.

    Returns:
        Markdown text of the page's main content.

    Example::

        import readerlm_mcp as rlm
        md = rlm.read_url("https://example.com")
    """
    raw_html = fetch_html(url)
    return _html_to_markdown_raw(prepare_html(raw_html, clean=clean))


async def read_url_async(url: str, clean: bool = True) -> str:
    """Fetch a web page and convert its main content to Markdown (asynchronous).

    Args:
        url:   Full URL of the page to read.
        clean: Strip scripts, styles, and noise before inference.
               Defaults to ``True``.

    Returns:
        Markdown text of the page's main content.

    Example::

        import readerlm_mcp as rlm
        md = await rlm.read_url_async("https://example.com")
    """
    raw_html = await fetch_html_async(url)
    return _html_to_markdown_raw(prepare_html(raw_html, clean=clean))


# ---------------------------------------------------------------------------
# extract_json / extract_json_async
# ---------------------------------------------------------------------------


def extract_json(
    schema: dict[str, Any] | str,
    *,
    url: str | None = None,
    html: str | None = None,
    clean: bool = True,
) -> str:
    """Extract structured data from a URL or HTML string and return JSON (synchronous).

    Args:
        schema: JSON Schema as a ``dict`` or a JSON-encoded string that
                describes the structure to extract.
        url:    Full URL to fetch and extract from.  Mutually exclusive
                with *html*.
        html:   Raw HTML string to extract from.  Mutually exclusive with
                *url*.
        clean:  Strip scripts, styles, and noise before inference.
                Defaults to ``True``.

    Returns:
        A JSON string whose structure matches *schema*.

    Raises:
        ValueError: If neither *url* nor *html* is provided, or if both
                    are provided.

    Example::

        import readerlm_mcp as rlm
        schema = {"type": "object", "properties": {"title": {"type": "string"}}}
        result = rlm.extract_json(schema, url="https://example.com")
    """
    if url is None and html is None:
        raise ValueError("Either 'url' or 'html' must be provided.")
    if url is not None and html is not None:
        raise ValueError("Provide either 'url' or 'html', not both.")

    schema_dict: dict[str, Any] = json.loads(schema) if isinstance(schema, str) else schema

    raw_html = fetch_html(url) if url is not None else html  # type: ignore[arg-type]
    return _extract_json_raw(prepare_html(raw_html, clean=clean), schema_dict)


async def extract_json_async(
    schema: dict[str, Any] | str,
    *,
    url: str | None = None,
    html: str | None = None,
    clean: bool = True,
) -> str:
    """Extract structured data from a URL or HTML string and return JSON (asynchronous).

    Args:
        schema: JSON Schema as a ``dict`` or a JSON-encoded string.
        url:    Full URL to fetch and extract from.  Mutually exclusive
                with *html*.
        html:   Raw HTML string to extract from.  Mutually exclusive with
                *url*.
        clean:  Strip scripts, styles, and noise before inference.
                Defaults to ``True``.

    Returns:
        A JSON string whose structure matches *schema*.

    Raises:
        ValueError: If neither *url* nor *html* is provided, or if both
                    are provided.

    Example::

        import readerlm_mcp as rlm
        schema = {"type": "object", "properties": {"title": {"type": "string"}}}
        result = await rlm.extract_json_async(schema, url="https://example.com")
    """
    if url is None and html is None:
        raise ValueError("Either 'url' or 'html' must be provided.")
    if url is not None and html is not None:
        raise ValueError("Provide either 'url' or 'html', not both.")

    schema_dict: dict[str, Any] = json.loads(schema) if isinstance(schema, str) else schema

    raw_html = await fetch_html_async(url) if url is not None else html  # type: ignore[arg-type]
    return _extract_json_raw(prepare_html(raw_html, clean=clean), schema_dict)

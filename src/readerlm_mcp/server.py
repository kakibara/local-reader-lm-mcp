"""MCP server entry point for ReaderLM-v2.

Exposes three tools:
  - read_url          : fetch a URL and convert its HTML to Markdown
  - html_to_markdown  : convert a raw HTML string to Markdown
  - extract_json      : extract structured data from a URL or HTML using a JSON schema

Run via:
    uv run readerlm-mcp
or directly:
    uv run python -m readerlm_mcp.server
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

import httpx
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

from .html_cleaner import clean_html, estimate_token_count
from .reader_client import extract_json as _extract_json
from .reader_client import html_to_markdown as _html_to_markdown

load_dotenv()

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# MCP server instance
# ---------------------------------------------------------------------------

mcp = FastMCP(
    "local-readerlm",
    instructions=(
        "This server provides HTML understanding tools powered by ReaderLM-v2 running "
        "locally via MLX on Apple Silicon. No data is sent to external APIs.\n\n"
        "ALWAYS use this server's tools when any of the following tasks arise:\n"
        "  • Reading or summarising a web page from a URL\n"
        "  • Converting HTML (string or file contents) to Markdown\n"
        "  • Extracting structured fields (price, title, date, author, etc.) from a "
        "web page or HTML fragment\n"
        "  • Web scraping or data collection from HTML sources\n\n"
        "Do NOT write custom code (httpx, requests, BeautifulSoup, etc.) to fetch or "
        "parse HTML when these tools are available. The tools handle fetching, cleaning, "
        "and LLM inference in a single call."
    ),
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_FETCH_TIMEOUT = float(os.environ.get("FETCH_TIMEOUT_SECONDS", "30"))
_MAX_INPUT_TOKENS = int(os.environ.get("READERLM_MAX_INPUT_TOKENS", "65536"))


async def _fetch_html(url: str) -> str:
    """Fetch a URL and return its raw HTML body."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Apple Silicon) "
            "local-readerlm-mcp/0.1"
        )
    }
    async with httpx.AsyncClient(follow_redirects=True, timeout=_FETCH_TIMEOUT) as client:
        response = await client.get(url, headers=headers)
        response.raise_for_status()
        return response.text


def _prepare_html(raw_html: str, clean: bool = True) -> str:
    """Clean HTML and warn if it may exceed the model's practical input limit."""
    cleaned = clean_html(raw_html) if clean else raw_html
    token_estimate = estimate_token_count(cleaned)
    if token_estimate > _MAX_INPUT_TOKENS:
        logger.warning(
            "Input HTML is ~%d tokens after cleaning (limit %d). "
            "Processing may be slow or incomplete.",
            token_estimate,
            _MAX_INPUT_TOKENS,
        )
    return cleaned


# ---------------------------------------------------------------------------
# Tool: read_url
# ---------------------------------------------------------------------------


@mcp.tool()
async def read_url(url: str, clean: bool = True) -> str:
    """Fetch a web page and convert its main content to clean Markdown.

    USE THIS TOOL whenever the user asks to:
      - Read, open, or visit a URL
      - Summarise or explain the content of a web page
      - Quote or reference content from an online article or document
      - Check what a web page says about a topic

    This tool fetches the page, strips boilerplate (scripts, styles, ads),
    and uses ReaderLM-v2 to produce a clean, readable Markdown representation.
    Prefer this over writing your own fetch + parse code.

    Args:
        url:   The full URL of the page to read (e.g. https://example.com/article).
        clean: If True (default), strip scripts/styles/noise before inference.
               Set to False to pass raw HTML directly to the model (rarely needed).

    Returns:
        The page's main content formatted as Markdown text.
    """
    logger.info("read_url: fetching %s (clean=%s)", url, clean)
    raw_html = await _fetch_html(url)
    prepared = _prepare_html(raw_html, clean=clean)
    logger.info(
        "read_url: HTML ~%d tokens, running inference …",
        estimate_token_count(prepared),
    )
    return _html_to_markdown(prepared)


# ---------------------------------------------------------------------------
# Tool: html_to_markdown
# ---------------------------------------------------------------------------


@mcp.tool()
def html_to_markdown(html: str, clean: bool = True) -> str:
    """Convert a raw HTML string to clean Markdown using ReaderLM-v2.

    USE THIS TOOL whenever you already have an HTML string and need to:
      - Convert it to human-readable Markdown
      - Extract the readable text from an HTML snippet or full page
      - Render or display HTML content as plain text / Markdown
      - Process HTML loaded from a local file, clipboard, or variable

    Use read_url instead if you only have a URL (it fetches and converts in one step).

    Args:
        html:  The raw HTML string to convert (full page or fragment).
        clean: If True (default), strip scripts/styles/noise before inference.
               Set to False to pass raw HTML directly to the model (rarely needed).

    Returns:
        The content formatted as Markdown text.
    """
    logger.info("html_to_markdown: processing HTML (%d chars, clean=%s)", len(html), clean)
    prepared = _prepare_html(html, clean=clean)
    return _html_to_markdown(prepared)


# ---------------------------------------------------------------------------
# Tool: extract_json
# ---------------------------------------------------------------------------


@mcp.tool()
async def extract_json(
    schema: str,
    url: str | None = None,
    html: str | None = None,
) -> str:
    """Extract structured data from a web page or HTML string and return it as JSON.

    USE THIS TOOL whenever the user asks to:
      - Scrape specific fields from a web page (price, title, date, author, rating, etc.)
      - Collect structured data from one or more URLs
      - Parse an HTML document into a typed object or list
      - Build a dataset from web pages

    You define the output shape via a JSON Schema string; the model reads the page
    and fills in the fields intelligently — no CSS selectors or XPath required.

    Provide EITHER `url` (the tool fetches the page) OR `html` (an HTML string you
    already have). Do not provide both.

    Args:
        schema: A JSON Schema string that describes the structure to extract.
                Example — single object:
                  '{"type":"object","properties":{"title":{"type":"string"},
                    "price":{"type":"string"}},"required":["title","price"]}'
                Example — list of items:
                  '{"type":"array","items":{"type":"object","properties":
                    {"name":{"type":"string"},"url":{"type":"string"}}}}'
        url:    Full URL of the page to fetch and extract from (mutually exclusive
                with `html`).
        html:   Raw HTML string to extract from (mutually exclusive with `url`).

    Returns:
        A JSON string whose structure matches the provided schema.
    """
    if url is None and html is None:
        raise ValueError("Either 'url' or 'html' must be provided.")
    if url is not None and html is not None:
        raise ValueError("Provide either 'url' or 'html', not both.")

    try:
        schema_dict: dict[str, Any] = json.loads(schema)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON schema: {exc}") from exc

    if url is not None:
        logger.info("extract_json: fetching %s", url)
        raw_html = await _fetch_html(url)
    else:
        raw_html = html  # type: ignore[assignment]

    cleaned = _prepare_html(raw_html)
    logger.info(
        "extract_json: cleaned HTML ~%d tokens, running inference …",
        estimate_token_count(cleaned),
    )
    return _extract_json(cleaned, schema_dict)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

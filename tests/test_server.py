"""Unit tests for readerlm_mcp.server.

httpx (URL fetching) and reader_client (MLX inference) are mocked so these
tests run without a network connection or a loaded model.
"""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import readerlm_mcp.server as server


# ---------------------------------------------------------------------------
# _prepare_html
# ---------------------------------------------------------------------------


class TestPrepareHtml:
    def test_returns_cleaned_html(self):
        html = "<html><script>evil();</script><p>content</p></html>"
        result = server._prepare_html(html)
        assert "evil" not in result
        assert "<p>content</p>" in result

    def test_logs_warning_when_token_count_exceeds_limit(self, caplog):
        import logging
        large_html = "x" * (server._MAX_INPUT_TOKENS * 4 + 100)
        with caplog.at_level(logging.WARNING, logger="readerlm_mcp.server"):
            server._prepare_html(large_html)
        assert any("tokens" in record.message for record in caplog.records)

    def test_no_warning_for_small_html(self, caplog):
        import logging
        small_html = "<p>short content</p>"
        with caplog.at_level(logging.WARNING, logger="readerlm_mcp.server"):
            server._prepare_html(small_html)
        assert not caplog.records


# ---------------------------------------------------------------------------
# _fetch_html
# ---------------------------------------------------------------------------


class TestFetchHtml:
    @pytest.mark.asyncio
    async def test_returns_response_text(self):
        mock_response = MagicMock()
        mock_response.text = "<html>fetched</html>"
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_response)

        with patch("readerlm_mcp.server.httpx.AsyncClient", return_value=mock_client):
            result = await server._fetch_html("https://example.com")

        assert result == "<html>fetched</html>"

    @pytest.mark.asyncio
    async def test_raises_on_http_error(self):
        import httpx

        mock_response = MagicMock()
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "404", request=MagicMock(), response=MagicMock()
        )

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_response)

        with patch("readerlm_mcp.server.httpx.AsyncClient", return_value=mock_client):
            with pytest.raises(httpx.HTTPStatusError):
                await server._fetch_html("https://example.com/missing")


# ---------------------------------------------------------------------------
# Tool: html_to_markdown
# ---------------------------------------------------------------------------


class TestToolHtmlToMarkdown:
    def test_returns_markdown(self):
        with patch(
            "readerlm_mcp.server._html_to_markdown",
            return_value="# Title\n\nParagraph.",
        ) as mock_convert:
            result = server.html_to_markdown("<h1>Title</h1><p>Paragraph.</p>")

        assert result == "# Title\n\nParagraph."
        mock_convert.assert_called_once()

    def test_html_is_cleaned_before_inference(self):
        calls = []

        def capture(html: str) -> str:
            calls.append(html)
            return "markdown"

        with patch("readerlm_mcp.server._html_to_markdown", side_effect=capture):
            server.html_to_markdown("<script>evil();</script><p>safe</p>")

        assert len(calls) == 1
        assert "evil" not in calls[0]
        assert "<p>safe</p>" in calls[0]


# ---------------------------------------------------------------------------
# Tool: read_url
# ---------------------------------------------------------------------------


class TestToolReadUrl:
    @pytest.mark.asyncio
    async def test_fetches_url_and_returns_markdown(self):
        with (
            patch(
                "readerlm_mcp.server._fetch_html",
                new=AsyncMock(return_value="<h1>Hello</h1>"),
            ),
            patch(
                "readerlm_mcp.server._html_to_markdown",
                return_value="# Hello",
            ),
        ):
            result = await server.read_url("https://example.com")

        assert result == "# Hello"

    @pytest.mark.asyncio
    async def test_html_is_cleaned_before_inference(self):
        raw_html = "<script>tracker();</script><h1>Article</h1>"
        calls = []

        def capture(html: str) -> str:
            calls.append(html)
            return "markdown"

        with (
            patch("readerlm_mcp.server._fetch_html", new=AsyncMock(return_value=raw_html)),
            patch("readerlm_mcp.server._html_to_markdown", side_effect=capture),
        ):
            await server.read_url("https://example.com")

        assert "tracker" not in calls[0]
        assert "<h1>Article</h1>" in calls[0]


# ---------------------------------------------------------------------------
# Tool: extract_json
# ---------------------------------------------------------------------------


_VALID_SCHEMA = json.dumps({
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "author": {"type": "string"},
    },
    "required": ["title", "author"],
})


class TestToolExtractJson:
    @pytest.mark.asyncio
    async def test_raises_when_neither_url_nor_html(self):
        with pytest.raises(ValueError, match="Either 'url' or 'html' must be provided"):
            await server.extract_json(schema=_VALID_SCHEMA)

    @pytest.mark.asyncio
    async def test_raises_when_both_url_and_html_given(self):
        with pytest.raises(ValueError, match="not both"):
            await server.extract_json(
                schema=_VALID_SCHEMA,
                url="https://example.com",
                html="<p>content</p>",
            )

    @pytest.mark.asyncio
    async def test_raises_on_invalid_json_schema(self):
        with pytest.raises(ValueError, match="Invalid JSON schema"):
            await server.extract_json(schema="not-json", html="<p>hi</p>")

    @pytest.mark.asyncio
    async def test_processes_html_input(self):
        with patch(
            "readerlm_mcp.server._extract_json",
            return_value='{"title": "T", "author": "A"}',
        ) as mock_extract:
            result = await server.extract_json(
                schema=_VALID_SCHEMA,
                html="<h1>T</h1><p>by A</p>",
            )

        assert result == '{"title": "T", "author": "A"}'
        mock_extract.assert_called_once()

    @pytest.mark.asyncio
    async def test_fetches_url_and_extracts_json(self):
        with (
            patch(
                "readerlm_mcp.server._fetch_html",
                new=AsyncMock(return_value="<h1>Article</h1>"),
            ),
            patch(
                "readerlm_mcp.server._extract_json",
                return_value='{"title": "Article", "author": ""}',
            ) as mock_extract,
        ):
            result = await server.extract_json(
                schema=_VALID_SCHEMA,
                url="https://example.com/article",
            )

        assert '"title"' in result
        mock_extract.assert_called_once()

    @pytest.mark.asyncio
    async def test_schema_parsed_to_dict_and_passed(self):
        captured = []

        def capture(html: str, schema_dict: dict) -> str:
            captured.append(schema_dict)
            return "{}"

        with patch("readerlm_mcp.server._extract_json", side_effect=capture):
            await server.extract_json(schema=_VALID_SCHEMA, html="<p>x</p>")

        assert isinstance(captured[0], dict)
        assert "properties" in captured[0]

    @pytest.mark.asyncio
    async def test_html_is_cleaned_before_inference(self):
        calls = []

        def capture(html: str, schema: dict) -> str:
            calls.append(html)
            return "{}"

        with patch("readerlm_mcp.server._extract_json", side_effect=capture):
            await server.extract_json(
                schema=_VALID_SCHEMA,
                html="<style>body{}</style><p>clean</p>",
            )

        assert "<style>" not in calls[0]
        assert "<p>clean</p>" in calls[0]

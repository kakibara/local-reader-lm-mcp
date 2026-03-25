"""Unit tests for readerlm_mcp.reader_client.

mlx_lm (the heavy MLX inference library) is mocked throughout so these tests
run without loading the actual model or requiring Apple Silicon.
"""

import importlib
import sys
import types
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Helpers to reset the lazy singleton between tests
# ---------------------------------------------------------------------------


def _reset_singleton():
    """Force reader_client to reload with _model/_tokenizer set to None."""
    import readerlm_mcp.reader_client as rc
    rc._model = None
    rc._tokenizer = None


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def reset_singleton():
    """Reset singleton state before every test."""
    _reset_singleton()
    yield
    _reset_singleton()


@pytest.fixture()
def mock_mlx_lm():
    """Inject a fake mlx_lm module so no real model is loaded."""
    fake_module = types.ModuleType("mlx_lm")

    mock_model = MagicMock(name="model")
    mock_tokenizer = MagicMock(name="tokenizer")
    mock_tokenizer.apply_chat_template.return_value = "<fake_prompt>"

    fake_module.load = MagicMock(return_value=(mock_model, mock_tokenizer))
    fake_module.generate = MagicMock(return_value="  generated output  ")

    with patch.dict(sys.modules, {"mlx_lm": fake_module}):
        yield fake_module, mock_model, mock_tokenizer


# ---------------------------------------------------------------------------
# _load_model
# ---------------------------------------------------------------------------


class TestLoadModel:
    def test_loads_model_on_first_call(self, mock_mlx_lm):
        fake, mock_model, mock_tokenizer = mock_mlx_lm
        import readerlm_mcp.reader_client as rc

        model, tokenizer = rc._load_model()

        fake.load.assert_called_once_with(rc.MODEL_ID)
        assert model is mock_model
        assert tokenizer is mock_tokenizer

    def test_model_is_cached_after_first_call(self, mock_mlx_lm):
        fake, _, _ = mock_mlx_lm
        import readerlm_mcp.reader_client as rc

        rc._load_model()
        rc._load_model()

        assert fake.load.call_count == 1

    def test_raises_if_mlx_lm_missing(self):
        with patch.dict(sys.modules, {"mlx_lm": None}):
            import readerlm_mcp.reader_client as rc
            with pytest.raises(RuntimeError, match="mlx-lm is not installed"):
                rc._load_model()


# ---------------------------------------------------------------------------
# _build_prompt
# ---------------------------------------------------------------------------


class TestBuildPrompt:
    def test_calls_apply_chat_template_with_correct_messages(self, mock_mlx_lm):
        _, _, mock_tokenizer = mock_mlx_lm
        import readerlm_mcp.reader_client as rc

        result = rc._build_prompt(mock_tokenizer, "system msg", "user msg")

        mock_tokenizer.apply_chat_template.assert_called_once()
        call_args = mock_tokenizer.apply_chat_template.call_args
        messages = call_args[0][0]
        assert messages[0] == {"role": "system", "content": "system msg"}
        assert messages[1] == {"role": "user", "content": "user msg"}
        assert call_args[1]["tokenize"] is False
        assert call_args[1]["add_generation_prompt"] is True

    def test_returns_tokenizer_output(self, mock_mlx_lm):
        _, _, mock_tokenizer = mock_mlx_lm
        mock_tokenizer.apply_chat_template.return_value = "<<SYS>>system<</SYS>>[INST]user[/INST]"
        import readerlm_mcp.reader_client as rc

        result = rc._build_prompt(mock_tokenizer, "system msg", "user msg")
        assert result == "<<SYS>>system<</SYS>>[INST]user[/INST]"


# ---------------------------------------------------------------------------
# html_to_markdown
# ---------------------------------------------------------------------------


class TestHtmlToMarkdown:
    def test_returns_stripped_generated_text(self, mock_mlx_lm):
        fake, _, _ = mock_mlx_lm
        fake.generate.return_value = "  # Hello\n\nWorld  "
        import readerlm_mcp.reader_client as rc

        result = rc.html_to_markdown("<h1>Hello</h1><p>World</p>")

        assert result == "# Hello\n\nWorld"

    def test_calls_generate_with_model_and_tokenizer(self, mock_mlx_lm):
        fake, mock_model, mock_tokenizer = mock_mlx_lm
        import readerlm_mcp.reader_client as rc

        rc.html_to_markdown("<p>test</p>")

        fake.generate.assert_called_once()
        call_kwargs = fake.generate.call_args[1]
        assert fake.generate.call_args[0][0] is mock_model
        assert fake.generate.call_args[0][1] is mock_tokenizer
        assert call_kwargs["temp"] == rc.TEMPERATURE
        assert call_kwargs["max_tokens"] == rc.MAX_NEW_TOKENS
        assert call_kwargs["verbose"] is False

    def test_prompt_contains_html_content(self, mock_mlx_lm):
        fake, _, mock_tokenizer = mock_mlx_lm
        import readerlm_mcp.reader_client as rc

        rc.html_to_markdown("<p>unique_marker_xyz</p>")

        call_args = mock_tokenizer.apply_chat_template.call_args
        messages = call_args[0][0]
        user_content = messages[1]["content"]
        assert "unique_marker_xyz" in user_content

    def test_uses_markdown_system_prompt(self, mock_mlx_lm):
        _, _, mock_tokenizer = mock_mlx_lm
        import readerlm_mcp.reader_client as rc

        rc.html_to_markdown("<p>hi</p>")

        call_args = mock_tokenizer.apply_chat_template.call_args
        messages = call_args[0][0]
        system_content = messages[0]["content"]
        assert "Markdown" in system_content


# ---------------------------------------------------------------------------
# extract_json
# ---------------------------------------------------------------------------


class TestExtractJson:
    _SCHEMA = {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "author": {"type": "string"},
        },
        "required": ["title", "author"],
    }

    def test_returns_stripped_generated_text(self, mock_mlx_lm):
        fake, _, _ = mock_mlx_lm
        fake.generate.return_value = '  {"title": "T", "author": "A"}  '
        import readerlm_mcp.reader_client as rc

        result = rc.extract_json("<article>content</article>", self._SCHEMA)

        assert result == '{"title": "T", "author": "A"}'

    def test_prompt_contains_schema_fields(self, mock_mlx_lm):
        _, _, mock_tokenizer = mock_mlx_lm
        import readerlm_mcp.reader_client as rc

        rc.extract_json("<article>content</article>", self._SCHEMA)

        call_args = mock_tokenizer.apply_chat_template.call_args
        messages = call_args[0][0]
        user_content = messages[1]["content"]
        assert "title" in user_content
        assert "author" in user_content

    def test_prompt_contains_html_content(self, mock_mlx_lm):
        _, _, mock_tokenizer = mock_mlx_lm
        import readerlm_mcp.reader_client as rc

        rc.extract_json("<p>unique_marker_abc</p>", self._SCHEMA)

        call_args = mock_tokenizer.apply_chat_template.call_args
        messages = call_args[0][0]
        user_content = messages[1]["content"]
        assert "unique_marker_abc" in user_content

    def test_uses_json_system_prompt(self, mock_mlx_lm):
        _, _, mock_tokenizer = mock_mlx_lm
        import readerlm_mcp.reader_client as rc

        rc.extract_json("<p>hi</p>", self._SCHEMA)

        call_args = mock_tokenizer.apply_chat_template.call_args
        messages = call_args[0][0]
        system_content = messages[0]["content"]
        assert "JSON" in system_content

    def test_calls_generate_once(self, mock_mlx_lm):
        fake, _, _ = mock_mlx_lm
        import readerlm_mcp.reader_client as rc

        rc.extract_json("<p>hi</p>", self._SCHEMA)

        assert fake.generate.call_count == 1

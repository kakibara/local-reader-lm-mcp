"""MLX inference client for ReaderLM-v2.

The model is loaded once at first call and kept in memory for subsequent
requests (lazy singleton pattern).  This avoids the ~3-5s reload cost on every
MCP tool invocation.

Model used: mlx-community/jinaai-ReaderLM-v2
  - 4-bit quantised, ~1 GB on disk
  - Requires Apple Silicon (M1 or later) with MLX
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration (overridable via environment variables)
# ---------------------------------------------------------------------------

MODEL_ID = os.environ.get(
    "READERLM_MODEL", "mlx-community/jinaai-ReaderLM-v2"
)
MAX_NEW_TOKENS = int(os.environ.get("READERLM_MAX_NEW_TOKENS", "8192"))
TEMPERATURE = float(os.environ.get("READERLM_TEMPERATURE", "0.0"))

# ---------------------------------------------------------------------------
# Lazy singleton
# ---------------------------------------------------------------------------

_model = None
_tokenizer = None


def _load_model() -> tuple[Any, Any]:
    """Load the MLX model and tokenizer (once per process)."""
    global _model, _tokenizer
    if _model is None:
        try:
            from mlx_lm import load  # type: ignore[import]
        except ImportError as e:
            raise RuntimeError(
                "mlx-lm is not installed. Run `uv sync` to install dependencies."
            ) from e

        logger.info("Loading ReaderLM-v2 from %s …", MODEL_ID)
        _model, _tokenizer = load(MODEL_ID)
        logger.info("Model loaded successfully.")
    return _model, _tokenizer


# ---------------------------------------------------------------------------
# Prompt builders
# ---------------------------------------------------------------------------

_MARKDOWN_SYSTEM = (
    "You are a helpful assistant that converts HTML to clean Markdown. "
    "Preserve headings, lists, tables, code blocks, and links. "
    "Remove navigation bars, ads, footers, and any content unrelated to the "
    "main article body."
)

_JSON_SYSTEM = (
    "You are a helpful assistant that extracts structured information from HTML "
    "according to a given JSON schema. Output only valid JSON matching the schema."
)


def _build_prompt(tokenizer: Any, system: str, user: str) -> str:
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    return tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def _make_sampler() -> Any:
    """温度設定済みのサンプラーを返す (mlx_lm >= 0.21 対応)。"""
    try:
        from mlx_lm.sample_utils import make_sampler  # type: ignore[import]
        return make_sampler(temp=TEMPERATURE)
    except ImportError:
        return None


def html_to_markdown(html: str) -> str:
    """Convert cleaned HTML to Markdown using ReaderLM-v2 via MLX."""
    from mlx_lm import generate  # type: ignore[import]

    model, tokenizer = _load_model()
    user_content = f"Convert the following HTML to Markdown:\n\n```html\n{html}\n```"
    prompt = _build_prompt(tokenizer, _MARKDOWN_SYSTEM, user_content)

    result: str = generate(
        model,
        tokenizer,
        prompt=prompt,
        max_tokens=MAX_NEW_TOKENS,
        sampler=_make_sampler(),
        verbose=False,
    )
    return result.strip()


def extract_json(html: str, schema: dict[str, Any]) -> str:
    """Extract structured JSON from HTML according to the given JSON schema."""
    from mlx_lm import generate  # type: ignore[import]

    model, tokenizer = _load_model()
    schema_str = json.dumps(schema, ensure_ascii=False, indent=2)
    user_content = (
        "Extract the specified information from the following HTML and return "
        "it as a JSON object matching the provided schema.\n\n"
        f"```html\n{html}\n```\n\n"
        f"The JSON schema is as follows:\n```json\n{schema_str}\n```"
    )
    prompt = _build_prompt(tokenizer, _JSON_SYSTEM, user_content)

    result: str = generate(
        model,
        tokenizer,
        prompt=prompt,
        max_tokens=MAX_NEW_TOKENS,
        sampler=_make_sampler(),
        verbose=False,
    )
    return result.strip()

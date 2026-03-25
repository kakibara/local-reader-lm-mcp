"""HTML pre-processing utilities for ReaderLM-v2.

Removes noise elements (scripts, styles, ads, etc.) before feeding HTML to the
model.  Reducing token count by 50-90% lets the 512K context window cover far
more real content while keeping model attention focused on the main body.
"""

import re


def clean_html(html: str) -> str:
    """Strip non-content elements from raw HTML.

    Applies the cleaning pipeline recommended in the Jina AI official docs and
    the ReaderLM-v2 research report:

    1. Remove <script> and <style> blocks
    2. Remove <meta>, HTML comments, <link> tags
    3. Remove Base64-encoded inline images (can be hundreds of KB each)
    4. Replace <svg> bodies with a placeholder token
    """
    # <script> blocks
    html = re.sub(
        r"<[ ]*script.*?\/[ ]*script[ ]*>",
        "",
        html,
        flags=re.DOTALL | re.IGNORECASE,
    )
    # <style> blocks
    html = re.sub(
        r"<[ ]*style.*?\/[ ]*style[ ]*>",
        "",
        html,
        flags=re.DOTALL | re.IGNORECASE,
    )
    # <meta> tags
    html = re.sub(r"<[ ]*meta.*?>", "", html, flags=re.DOTALL | re.IGNORECASE)
    # HTML comments
    html = re.sub(r"<[ ]*!--.*?--[ ]*>", "", html, flags=re.DOTALL | re.IGNORECASE)
    # <link> tags
    html = re.sub(r"<[ ]*link.*?>", "", html, flags=re.DOTALL | re.IGNORECASE)
    # Base64-encoded images
    html = re.sub(
        r'<img[^>]+src="data:image/[^;]+;base64,[^"]+"[^>]*>', "", html
    )
    # SVG bodies → placeholder (keeps the tag but drops potentially huge paths)
    html = re.sub(
        r"(<svg[^>]*>)(.*?)(<\/svg>)",
        r"\1this is a placeholder\3",
        html,
        flags=re.DOTALL,
    )
    return html


def estimate_token_count(text: str) -> int:
    """Rough token estimate: ~4 characters per token (GPT-style approximation)."""
    return len(text) // 4

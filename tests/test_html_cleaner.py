"""Unit tests for readerlm_mcp.html_cleaner.

All tests are pure (no network, no model) since html_cleaner only uses the
standard library.
"""

import pytest

from readerlm_mcp.html_cleaner import clean_html, estimate_token_count


# ---------------------------------------------------------------------------
# clean_html — <script> removal
# ---------------------------------------------------------------------------


class TestScriptRemoval:
    def test_removes_simple_script(self):
        html = "<html><script>alert('hi');</script><p>Hello</p></html>"
        result = clean_html(html)
        assert "<script>" not in result
        assert "alert" not in result
        assert "<p>Hello</p>" in result

    def test_removes_multiline_script(self):
        html = "<html><script>\nvar x = 1;\nvar y = 2;\n</script><p>Body</p></html>"
        result = clean_html(html)
        assert "var x" not in result
        assert "<p>Body</p>" in result

    def test_removes_script_with_type_attribute(self):
        html = '<html><script type="text/javascript">console.log(1);</script><p>ok</p></html>'
        result = clean_html(html)
        assert "console.log" not in result

    def test_case_insensitive_script(self):
        html = "<SCRIPT>evil();</SCRIPT><p>safe</p>"
        result = clean_html(html)
        assert "evil" not in result
        assert "<p>safe</p>" in result


# ---------------------------------------------------------------------------
# clean_html — <style> removal
# ---------------------------------------------------------------------------


class TestStyleRemoval:
    def test_removes_style_block(self):
        html = "<html><style>body { color: red; }</style><p>text</p></html>"
        result = clean_html(html)
        assert "<style>" not in result
        assert "color: red" not in result
        assert "<p>text</p>" in result

    def test_removes_multiline_style(self):
        html = "<html><style>\n.cls {\n  font-size: 14px;\n}\n</style><div>ok</div></html>"
        result = clean_html(html)
        assert "font-size" not in result


# ---------------------------------------------------------------------------
# clean_html — <meta> removal
# ---------------------------------------------------------------------------


class TestMetaRemoval:
    def test_removes_meta_charset(self):
        html = '<html><head><meta charset="UTF-8"></head><body>text</body></html>'
        result = clean_html(html)
        assert "<meta" not in result
        assert "charset" not in result

    def test_removes_meta_description(self):
        html = '<html><head><meta name="description" content="A page"></head><body>text</body></html>'
        result = clean_html(html)
        assert "description" not in result


# ---------------------------------------------------------------------------
# clean_html — HTML comment removal
# ---------------------------------------------------------------------------


class TestCommentRemoval:
    def test_removes_single_line_comment(self):
        html = "<html><!-- navigation --><p>content</p></html>"
        result = clean_html(html)
        assert "<!--" not in result
        assert "navigation" not in result
        assert "<p>content</p>" in result

    def test_removes_multiline_comment(self):
        html = "<html><!--\nThis is\na comment\n--><p>body</p></html>"
        result = clean_html(html)
        assert "This is" not in result
        assert "<p>body</p>" in result


# ---------------------------------------------------------------------------
# clean_html — <link> removal
# ---------------------------------------------------------------------------


class TestLinkRemoval:
    def test_removes_link_stylesheet(self):
        html = '<html><head><link rel="stylesheet" href="style.css"></head><body>hi</body></html>'
        result = clean_html(html)
        assert "<link" not in result
        assert "stylesheet" not in result

    def test_removes_link_favicon(self):
        html = '<html><head><link rel="icon" href="favicon.ico"></head><body>hi</body></html>'
        result = clean_html(html)
        assert "favicon" not in result


# ---------------------------------------------------------------------------
# clean_html — Base64 image removal
# ---------------------------------------------------------------------------


class TestBase64ImageRemoval:
    def test_removes_base64_img(self):
        b64 = "iVBORw0KGgoAAAANSUhEUgAAAAUA"  # fake but representative
        html = f'<html><img src="data:image/png;base64,{b64}" alt="icon"><p>text</p></html>'
        result = clean_html(html)
        assert "data:image" not in result
        assert "<p>text</p>" in result

    def test_keeps_normal_img(self):
        html = '<html><img src="https://example.com/photo.jpg" alt="photo"><p>text</p></html>'
        result = clean_html(html)
        assert 'src="https://example.com/photo.jpg"' in result


# ---------------------------------------------------------------------------
# clean_html — SVG placeholder
# ---------------------------------------------------------------------------


class TestSvgPlaceholder:
    def test_replaces_svg_body_with_placeholder(self):
        html = (
            '<html><svg xmlns="http://www.w3.org/2000/svg">'
            '<path d="M 0 0 L 100 100"/>'
            "</svg><p>content</p></html>"
        )
        result = clean_html(html)
        assert "<path" not in result
        assert "this is a placeholder" in result
        assert "<svg" in result
        assert "</svg>" in result

    def test_multiline_svg_replaced(self):
        html = "<html><svg>\n<circle cx='50' cy='50' r='40'/>\n<rect/>\n</svg><p>ok</p></html>"
        result = clean_html(html)
        assert "circle" not in result
        assert "rect" not in result
        assert "this is a placeholder" in result


# ---------------------------------------------------------------------------
# clean_html — combined pipeline
# ---------------------------------------------------------------------------


class TestCombinedCleaning:
    def test_full_noisy_page(self):
        html = """<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <meta name="description" content="Test page">
  <link rel="stylesheet" href="main.css">
  <style>body { margin: 0; }</style>
  <script>var ga = function() {};</script>
</head>
<body>
  <!-- header comment -->
  <img src="data:image/gif;base64,R0lGODlh" alt="pixel">
  <svg><path d="M0 0"/></svg>
  <main>
    <h1>Article Title</h1>
    <p>Main content paragraph.</p>
  </main>
</body>
</html>"""
        result = clean_html(html)
        assert "<meta" not in result
        assert "<style>" not in result
        assert "<script>" not in result
        assert "<!--" not in result
        assert "data:image" not in result
        assert "<path" not in result
        assert "<h1>Article Title</h1>" in result
        assert "<p>Main content paragraph.</p>" in result

    def test_empty_html_unchanged(self):
        assert clean_html("") == ""

    def test_plain_text_unchanged(self):
        text = "No HTML here, just plain text."
        assert clean_html(text) == text


# ---------------------------------------------------------------------------
# estimate_token_count
# ---------------------------------------------------------------------------


class TestEstimateTokenCount:
    def test_empty_string(self):
        assert estimate_token_count("") == 0

    def test_four_chars_is_one_token(self):
        assert estimate_token_count("abcd") == 1

    def test_eight_chars_is_two_tokens(self):
        assert estimate_token_count("abcdefgh") == 2

    def test_three_chars_rounds_down(self):
        assert estimate_token_count("abc") == 0

    @pytest.mark.parametrize("length,expected", [
        (0, 0),
        (4, 1),
        (100, 25),
        (1000, 250),
        (65536, 16384),
    ])
    def test_various_lengths(self, length: int, expected: int):
        assert estimate_token_count("x" * length) == expected

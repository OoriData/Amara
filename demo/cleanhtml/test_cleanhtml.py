'''
py.test demo/cleanhtml/test_cleanhtml.py

Not part of the Amara package's own test suite (see demo/cleanhtml/README.md);
these just exercise the demo CLI's cleaning logic directly.
'''

import io
import os

import pytest
from amara.uxml import html5
from amara.uxml.treeutil import make_pretty

import cleanhtml

RESOURCE_DIR = os.path.dirname(os.path.abspath(__file__))

MHTML_SAMPLE = (
    b'From: <Saved by Blink>\r\n'
    b'Subject: Test page\r\n'
    b'MIME-Version: 1.0\r\n'
    b'Content-Type: multipart/related;\r\n'
    b'\ttype="text/html";\r\n'
    b'\tboundary="----Boundary1234----"\r\n'
    b'\r\n'
    b'------Boundary1234----\r\n'
    b'Content-Type: text/html\r\n'
    b'Content-Transfer-Encoding: quoted-printable\r\n'
    b'Content-Location: https://example.com/test\r\n'
    b'\r\n'
    b'<html><body><div class=3D"wrap"><p>Hi=20there</p></div></body></html>\r\n'
    b'------Boundary1234----\r\n'
    b'Content-Type: image/png\r\n'
    b'Content-Transfer-Encoding: base64\r\n'
    b'Content-Location: https://example.com/x.png\r\n'
    b'\r\n'
    b'aGVsbG8=\r\n'
    b'------Boundary1234------\r\n'
)


def _clean(doc):
    root = html5.parse(io.StringIO(doc))
    return cleanhtml.clean(root)


def test_unwraps_junk_div_and_span_layers():
    doc = '<html><body><div class="a"><div class="b"><span><span>Hi</span></span></div></div></body></html>'
    cleaned = _clean(doc)
    assert cleaned.xml_encode() == '<body>Hi</body>'


def test_preserves_lists_and_tables():
    doc = ('<html><body><div class="wrap"><ul class="fancy"><li><div><span>One</span></div></li>'
           '<li>Two</li></ul><div class="tw"><table class="grid"><tr><td>Cell</td></tr></table></div>'
           '</div></body></html>')
    cleaned = _clean(doc)
    # html5lib inserts an implicit <tbody>, per the HTML5 parsing algorithm
    assert cleaned.xml_encode() == (
        '<body><ul><li>One</li><li>Two</li></ul><table><tbody><tr><td>Cell</td></tr></tbody></table></body>'
    )


def test_drops_script_style_and_comments():
    doc = ('<html><body><script>alert(1)</script><style>p{color:red}</style>'
           '<!-- a comment --><p>Real content</p></body></html>')
    cleaned = _clean(doc)
    assert cleaned.xml_encode() == '<body><p>Real content</p></body>'


def test_preserves_word_boundary_whitespace_across_inline_elements():
    # Regression: the space between "lead" and "paragraph" must survive
    # even when html5lib hands it back as its own whitespace-only text node.
    doc = '<html><body><p>the <strong>lead</strong> paragraph continues</p></body></html>'
    cleaned = _clean(doc)
    assert cleaned.xml_encode() == '<body><p>the <strong>lead</strong> paragraph continues</p></body>'


def test_drops_presentational_attributes_but_keeps_material_ones():
    doc = ('<html><body><a href="https://example.com" class="link" data-tracking="1" '
           'title="Example">text</a></body></html>')
    cleaned = _clean(doc)
    assert cleaned.xml_encode() == '<body><a href="https://example.com" title="Example">text</a></body>'


def test_img_keeps_src_and_alt_but_not_class_or_lazy_attrs():
    doc = '<html><body><img src="x.png" alt="Alt text" class="responsive" data-lazy="true"></body></html>'
    cleaned = _clean(doc)
    assert cleaned.xml_encode() == '<body><img src="x.png" alt="Alt text"></img></body>'


def test_unknown_tag_is_unwrapped_like_a_generic_wrapper():
    doc = '<html><body><some-custom-widget>Text</some-custom-widget></body></html>'
    cleaned = _clean(doc)
    assert cleaned.xml_encode() == '<body>Text</body>'


def test_to_markdown_renders_structure():
    pytest.importorskip('html2text')
    md = cleanhtml.to_markdown('<body><h1>Title</h1><ul><li>One</li><li>Two</li></ul></body>')
    assert '# Title' in md
    assert '* One' in md
    assert '* Two' in md


def test_to_markdown_rejects_unknown_option():
    pytest.importorskip('html2text')
    with pytest.raises(SystemExit):
        cleanhtml.to_markdown('<body><p>Hi</p></body>', this_is_not_a_real_option=True)


def test_to_markdown_applies_options():
    pytest.importorskip('html2text')
    # unicode_snob=False (the default) folds em-dash to "--"; True keeps the real glyph
    md = cleanhtml.to_markdown('<body><p>a—b</p></body>', unicode_snob=True)
    assert '—' in md


def test_preserves_pre_code_whitespace_verbatim():
    # Regression: multi-line code must survive clean() with its newlines and
    # indentation intact, not collapsed into one line by whitespace normalization
    doc = ('<html><body><pre><code class="language-python">def f():\n    return 1\n\n\ng = f()'
           '</code></pre></body></html>')
    cleaned = _clean(doc)
    assert cleaned.xml_encode() == (
        '<body><pre><code class="language-python">def f():\n    return 1\n\n\ng = f()</code></pre></body>'
    )


def test_strip_pre_padding_removes_make_pretty_injected_whitespace():
    # Regression: make_pretty (HTML-unaware) inserts indentation text nodes
    # just inside <pre>, around a wrapping <code> -- that's not part of the
    # original code and must be stripped back out.
    doc = '<html><body><div><pre><code class="language-python">x = 1\ny = 2</code></pre></div></body></html>'
    cleaned = _clean(doc)
    make_pretty(cleaned)
    cleanhtml._strip_pre_padding(cleaned)
    assert cleaned.xml_encode() == '<body>\n  <pre><code class="language-python">x = 1\ny = 2</code></pre>\n</body>'


def test_extract_code_blocks_replaces_pre_with_placeholder_and_returns_language():
    doc = '<html><body><p>Before</p><pre><code class="language-python">a = 1\nb = 2</code></pre></body></html>'
    cleaned = _clean(doc)
    blocks = cleanhtml._extract_code_blocks(cleaned)
    assert len(blocks) == 1
    placeholder, language, code_text = blocks[0]
    assert language == 'python'
    assert code_text == 'a = 1\nb = 2'
    assert placeholder in cleaned.xml_encode()
    assert '<pre>' not in cleaned.xml_encode()


def test_extract_code_blocks_handles_pre_without_code_wrapper():
    doc = '<html><body><pre>raw\ntext</pre></body></html>'
    cleaned = _clean(doc)
    blocks = cleanhtml._extract_code_blocks(cleaned)
    assert len(blocks) == 1
    _, language, code_text = blocks[0]
    assert language == ''
    assert code_text == 'raw\ntext'


def test_run_markdown_renders_fenced_language_tagged_code_block(tmp_path, capsys):
    pytest.importorskip('html2text')
    html = ('<html><body><p>Intro</p><pre><code class="language-python">'
            'def f():\n    return 1</code></pre></body></html>')
    p = tmp_path / 'page.html'
    p.write_text(html, encoding='utf-8')
    cleanhtml.run(str(p), markdown=True)
    out = capsys.readouterr().out
    assert '```python\ndef f():\n    return 1\n```' in out
    assert cleanhtml._CODEBLOCK_PLACEHOLDER not in out


def test_run_markdown_indent_code_blocks_falls_back_to_indentation(tmp_path, capsys):
    pytest.importorskip('html2text')
    html = ('<html><body><p>Intro</p><pre><code class="language-python">'
            'def f():\n    return 1</code></pre></body></html>')
    p = tmp_path / 'page.html'
    p.write_text(html, encoding='utf-8')
    cleanhtml.run(str(p), markdown=True, fence_code_blocks=False,
                  md_options={'backquote_code_style': False})
    out = capsys.readouterr().out
    assert '```' not in out
    assert 'def f():' in out
    assert '    return 1' in out


def test_parse_md_option_coerces_types():
    assert cleanhtml._parse_md_option('backquote_code_style=false') == ('backquote_code_style', False)
    assert cleanhtml._parse_md_option('body_width=40') == ('body_width', 40)
    assert cleanhtml._parse_md_option('open_quote=<<') == ('open_quote', '<<')


def test_read_source_from_file(tmp_path):
    p = tmp_path / 'sample.html'
    p.write_text('<html><body><p>Hi</p></body></html>', encoding='utf-8')
    data = cleanhtml.read_source(str(p))
    assert data == b'<html><body><p>Hi</p></body></html>'


def test_read_source_from_stdin(monkeypatch):
    monkeypatch.setattr('sys.stdin', io.TextIOWrapper(io.BytesIO(b'<p>Hi</p>')))
    data = cleanhtml.read_source('-')
    assert data == b'<p>Hi</p>'


def test_is_mhtml_true_for_mhtml_false_for_plain_html():
    assert cleanhtml.is_mhtml(MHTML_SAMPLE) is True
    assert cleanhtml.is_mhtml(b'<html><body><p>Hi</p></body></html>') is False


def test_extract_html_from_mhtml_decodes_quoted_printable():
    html = cleanhtml.extract_html_from_mhtml(MHTML_SAMPLE)
    assert html == b'<html><body><div class="wrap"><p>Hi there</p></div></body></html>'


def test_extract_html_from_mhtml_raises_without_an_html_part():
    mhtml_no_html = MHTML_SAMPLE.replace(b'Content-Type: text/html', b'Content-Type: text/plain')
    with pytest.raises(ValueError):
        cleanhtml.extract_html_from_mhtml(mhtml_no_html)


def test_read_source_transparently_unwraps_mhtml_file(tmp_path):
    p = tmp_path / 'saved_page.html'  # Chrome's "Single File" save keeps the .html extension
    p.write_bytes(MHTML_SAMPLE)
    data = cleanhtml.read_source(str(p))
    assert data == b'<html><body><div class="wrap"><p>Hi there</p></div></body></html>'


def test_clean_end_to_end_on_saved_mhtml_sample():
    # demo/cleanhtml/sample.mhtml stands in for a real Chrome "Webpage,
    # Single File" save
    data = cleanhtml.read_source(os.path.join(RESOURCE_DIR, 'sample.mhtml'))
    root = html5.parse(data)
    cleaned = cleanhtml.clean(root)
    # Untouched by make_pretty here, so the newlines between the original
    # block elements survive as single-space text nodes (see _normalize_text)
    assert cleaned.xml_encode() == (
        '<body> <h1>Hello, World</h1>'
        ' <p>This is <strong>bold</strong> &amp; a <a href="https://example.com/more">link</a>.</p>'
        ' <ul><li>One</li><li>Two</li></ul>'
        ' <img src="cid:image1@mhtml.blink" alt="A photo"></img> </body>'
    )


if __name__ == '__main__':
    raise SystemExit('Run with py.test')

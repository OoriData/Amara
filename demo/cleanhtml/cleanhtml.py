#!/usr/bin/env python
# SPDX-FileCopyrightText: 2008-present Uche Ogbuji & Oori Data <info@oori.dev>
#
# SPDX-License-Identifier: Apache-2.0
'''
cleanhtml

Demo command line tool, built on Amara's HTML5 parser & MicroXML tree, that
strips the excessive div/span wrapper nesting typical of "view source" on
the modern web. The same material text content survives, restructured onto
a much shallower tree; ignorable whitespace is dropped. Structural markup
that actually carries meaning -- lists, tables, links, headings, emphasis,
etc. -- is preserved.

Run "cleanhtml.py --help" for details of the command line parameters, but
here are some pointers to get you started.

Clean up a local file, writing the simplified HTML to stdout:

$ cleanhtml.py page.html

Clean up a page fetched from the Web:

$ cleanhtml.py https://example.com/some-article

Read from stdin (either omit the source or use "-"):

$ curl -s https://example.com/some-article | cleanhtml.py

Render the cleaned result as Markdown instead of HTML (requires the
"html2text" package: pip install html2text). Code blocks render as
language-tagged fenced ``` blocks by default (from a <pre><code
class="language-python">'s language-xxx hint, if there is one); pass
--indent-code-blocks for classic 4-space indentation instead, or
--md-option KEY=VALUE (repeatable) to reach any other html2text setting:

$ cleanhtml.py page.html --markdown -o page.md
$ cleanhtml.py page.html --markdown --md-option unicode_snob=true

For a page urllib can't fetch itself (behind a login, or only fully
rendered by JavaScript), save it from Chrome first (Save Page As...,
Format: "Webpage, Single File" or "Webpage, Complete") and clean up the
saved file instead. Single File saves are transparently unwrapped from
MHTML; see the "Cleaning up a page Chrome saved" section of README.md.
'''

import re
import sys
import logging
import argparse
import urllib.request
from email import message_from_bytes

from amara.iri.iri import matches_uri_syntax
from amara.uxml import html5
from amara.uxml.tree import element
from amara.uxml.treeutil import make_pretty


# Elements dropped entirely, along with all their content: never material
# to a reader (scripts, styles, and other document/head furniture).
DROP_TAGS = frozenset((
    'script', 'style', 'noscript', 'head', 'title', 'meta', 'link', 'base',
    'button', 'form', 'input', 'select', 'option', 'optgroup', 'textarea',
    'iframe', 'object', 'embed', 'svg', 'canvas', 'template',
))

# Elements kept as structural/semantic markup, with everything else --
# div, span, section, font, and any tag not otherwise listed -- treated as
# a "wrapper": unwrapped in place, splicing its (cleaned) children into its
# parent and discarding the wrapper tag itself. That unwrapping is what
# collapses the "excessive layers of divs and spans".
STRUCTURAL_TAGS = frozenset((
    'body',
    'p', 'br', 'hr',
    'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
    'ul', 'ol', 'li', 'dl', 'dt', 'dd',
    'table', 'caption', 'thead', 'tbody', 'tfoot', 'tr', 'td', 'th',
    'a', 'img',
    'strong', 'b', 'em', 'i', 'u', 's', 'mark', 'small', 'sup', 'sub',
    'blockquote', 'pre', 'code', 'q', 'abbr',
))

# Attributes worth keeping, per tag; everything else (class, id, style, the
# data-*/on* soup, ...) is dropped since none of it is material content.
# `code`'s `class` is the one exception to dropping `class` outright: the
# `language-xxx` convention (highlight.js, Prism, GitHub, ...) is how a
# fenced code block's language survives at all -- see _extract_code_blocks.
KEPT_ATTRS = {
    'a': ('href', 'title'),
    'img': ('src', 'alt', 'title'),
    'td': ('colspan', 'rowspan'),
    'th': ('colspan', 'rowspan'),
    'blockquote': ('cite',),
    'q': ('cite',),
    'code': ('class',),
}

# Elements whose whitespace is significant and must survive verbatim --
# HTML's <pre> (and everything nested inside it, such as a wrapping <code>)
# -- as opposed to everywhere else, where whitespace is only ever a
# formatting artifact and collapsing it changes nothing material.
PRESERVE_WHITESPACE_TAGS = frozenset(('pre',))


def _clean_attrs(elem):
    keep = KEPT_ATTRS.get(elem.xml_name, ())
    return {k: v for k, v in elem.xml_attributes.items() if k in keep}


_WS_RUN = re.compile(r'\s+')


def _normalize_text(children, preserve_whitespace=False):
    '''
    Merge runs of adjacent non-element children (text nodes, plus the
    already-cleaned string fragments spliced in from unwrapped elements)
    into single strings. Unless `preserve_whitespace` is set (inside a
    <pre>), also collapse internal whitespace runs to a single space -- a
    run that's nothing but whitespace collapses to one space rather than
    being dropped outright here, since it may be a meaningful word
    separator (e.g. between an inline element and following text) or it
    may be block-level filler; downstream pretty-printing
    (amara.uxml.treeutil.make_pretty) is what tells the two apart, since
    only it knows what surrounds the run. This also absorbs the
    zero-length text standing in for an HTML comment.
    '''
    out = []
    buffer = []

    def flush():
        if buffer:
            raw = ''.join(buffer)
            collapsed = raw if preserve_whitespace else _WS_RUN.sub(' ', raw)
            if collapsed:
                out.append(collapsed)
            buffer.clear()

    for child in children:
        if isinstance(child, element):
            flush()
            out.append(child)
        else:
            buffer.append(str(child))
    flush()
    return out


def _clean_element(elem, preserve_whitespace=False):
    '''
    Clean a single element, returning a list of zero or more replacement
    nodes to splice into the parent's child list in its place.
    '''
    name = elem.xml_name
    if name in DROP_TAGS:
        return []
    preserve_whitespace = preserve_whitespace or name in PRESERVE_WHITESPACE_TAGS

    children = []
    for child in elem.xml_children:
        if isinstance(child, element):
            children.extend(_clean_element(child, preserve_whitespace))
        else:
            children.append(child)
    children = _normalize_text(children, preserve_whitespace)

    if name in STRUCTURAL_TAGS:
        new_elem = element(name, attrs=_clean_attrs(elem))
        for child in children:
            new_elem.xml_append(child)
        return [new_elem]

    # Wrapper tag: unwrap, keeping its (already cleaned) children
    return children


def clean(root):
    '''
    Return a structurally simplified copy of the HTML tree rooted at `root`
    (as parsed by amara.uxml.html5.parse). Wrapper elements such as div and
    span are flattened away, non-content tags (script, style, head, ...)
    are dropped, and ignorable whitespace is discarded. Lists, tables,
    links, and other meaningful markup survive.
    '''
    replacement = _clean_element(root)
    elements = [node for node in replacement if isinstance(node, element)]
    if len(elements) == 1:
        # The usual case: html > head + body collapses to just the cleaned
        # body (head is dropped, html itself is an unwrapped, unlisted
        # tag) -- any stray boundary whitespace alongside it is discardable
        # at the true document root, where there's no element to attach it to.
        return elements[0]
    # 0 or several top-level element nodes: wrap so we still return one element
    wrapper = element(root.xml_name)
    for node in replacement:
        wrapper.xml_append(node)
    return wrapper


def _strip_pre_padding(elem):
    '''
    amara.uxml.treeutil.make_pretty is a generic XML prettifier: it has no
    notion of <pre>'s whitespace being significant, so a <pre> whose only
    child is a wrapping <code> gets indentation text nodes inserted
    just inside the <pre> tag, before/after <code> -- e.g.
    "<pre>\\n    <code>...</code>\\n  </pre>". That's not part of the
    original code and would show up as stray blank lines if left in,
    so strip any whitespace-only direct child of a <pre> back out, post hoc.
    '''
    if elem.xml_name == 'pre':
        for child in list(elem.xml_children):
            if not isinstance(child, element) and not str(child).strip():
                elem.xml_remove(child)
    for child in elem.xml_children:
        if isinstance(child, element):
            _strip_pre_padding(child)
    return elem


_CODEBLOCK_PLACEHOLDER = 'CLEANHTMLCODEBLOCKPLACEHOLDER'


def _extract_code_blocks(root):
    '''
    Pull every <pre> out of the tree in place, replacing each with a
    placeholder paragraph, and return the extracted (placeholder,
    language, code_text) triples.

    This exists because html2text's own <pre> handling (its fenced-code
    mode included) has no way to carry a code block's language -- from
    the `class="language-python"` convention on a wrapping <code> -- into
    the Markdown it emits; there's just nowhere in its API to plug that
    in. So cleanhtml renders code blocks itself: swap each one for a
    unique, plain-alphanumeric placeholder (safe from any Markdown
    escaping or line-wrapping html2text might apply) before conversion,
    then substitute in the real fenced block, language tag and all,
    afterward. It also sidesteps _strip_pre_padding entirely, since no
    <pre> survives into the tree that make_pretty (called after this) sees.
    '''
    blocks = []

    def walk(elem):
        for child in list(elem.xml_children):
            if not isinstance(child, element):
                continue
            if child.xml_name != 'pre':
                walk(child)
                continue
            code_elem = next(
                (c for c in child.xml_children if isinstance(c, element) and c.xml_name == 'code'), None)
            language = ''
            if code_elem is not None:
                for cls in code_elem.xml_attributes.get('class', '').split():
                    if cls.startswith('language-'):
                        language = cls[len('language-'):]
                        break
            code_text = (code_elem or child).xml_value
            placeholder = f'{_CODEBLOCK_PLACEHOLDER}{len(blocks)}'
            blocks.append((placeholder, language, code_text))
            index = elem.xml_children.index(child)
            elem.xml_remove(child)
            placeholder_elem = element('p')
            placeholder_elem.xml_append(placeholder)
            elem.xml_insert(placeholder_elem, index)

    walk(root)
    return blocks


def to_markdown(html_text, **options):
    '''
    Render an HTML string as Markdown, via the (optional) html2text package.

    options - html2text.HTML2Text attribute overrides, e.g. body_width=0,
        backquote_code_style=False, unicode_snob=True -- see
        https://github.com/Alir3z4/html2text/blob/master/docs/usage.md
        (or just `python -c "import html2text; print([a for a in
        dir(html2text.HTML2Text()) if not a.startswith('_')])"`) for the
        full list. Unknown option names raise SystemExit rather than
        silently doing nothing.
    '''
    try:
        import html2text
    except ImportError as e:
        raise SystemExit(
            "cleanhtml --markdown requires the 'html2text' package: pip install html2text"
        ) from e
    converter = html2text.HTML2Text()
    converter.body_width = 0  # Don't hard-wrap output lines
    converter.backquote_code_style = True  # Fenced ``` code blocks, not 4-space indentation
    for name, value in options.items():
        if not hasattr(converter, name):
            raise SystemExit(f'Unknown html2text option: {name!r}')
        setattr(converter, name, value)
    return converter.handle(html_text)


def is_mhtml(data):
    '''
    Sniff whether `data` is MHTML (RFC 2557) rather than plain HTML.

    This is the format behind Chrome's "Webpage, Single File" save option
    -- despite the .html extension it's saved with, the file is really a
    MIME multipart/related message: one part holding the page HTML, and a
    sibling part per embedded resource (image, CSS, ...). So the on-disk
    extension can't tell it apart from a plain HTML save; the content has
    to be sniffed instead.
    '''
    head = data[:4096].lower()
    return b'mime-version:' in head and b'multipart/related' in head


def extract_html_from_mhtml(data):
    '''
    Pull the primary text/html part out of an MHTML (RFC 2557) document
    and return its decoded HTML bytes (the standard library's `email`
    module already understands MHTML, since it's just MIME).

    Resources such as images or stylesheets sit in sibling MIME parts,
    referenced from the HTML via "cid:" URLs; those are left unresolved,
    same as external resource URLs -- cleanhtml only ever cares about the
    material content of a page, and it never fetches resources.
    '''
    message = message_from_bytes(data)
    for part in message.walk():
        if part.get_content_type() == 'text/html':
            payload = part.get_payload(decode=True)
            if payload:
                return payload
    raise ValueError('No text/html part found in MHTML input')


def read_source(source):
    '''
    Read raw bytes from a filename, URL, or "-"/None for stdin, transparently
    unwrapping MHTML input (e.g. Chrome's "Webpage, Single File" save) into
    its underlying HTML.
    '''
    if source in (None, '-'):
        data = sys.stdin.buffer.read()
    elif matches_uri_syntax(source):
        with urllib.request.urlopen(source) as resp:  # noqa: S310 (demo tool: user-supplied source is the point)
            data = resp.read()
    else:
        with open(source, 'rb') as fp:
            data = fp.read()
    return extract_html_from_mhtml(data) if is_mhtml(data) else data


def run(source, out=None, markdown=False, pretty=True, verbose=False, md_options=None,
        fence_code_blocks=True):
    '''
    See the command line help

    fence_code_blocks - in --markdown mode, render code blocks as our own
        language-tagged fenced ``` blocks (see _extract_code_blocks) rather
        than leaving <pre> for html2text's own (language-blind) handling.
        Markdown's classic 4-space-indented code block style has no fence
        line at all, so it has nowhere to carry a language tag either way
        -- pass False (and md_options={'backquote_code_style': False}) for
        that style.
    '''
    if verbose:
        logging.basicConfig(level=logging.DEBUG)
    out = out or sys.stdout

    data = read_source(source)
    root = html5.parse(data)
    cleaned = clean(root)

    # Pull code blocks out before pretty-printing, so make_pretty never
    # sees a <pre> at all (see _extract_code_blocks)
    code_blocks = _extract_code_blocks(cleaned) if (markdown and fence_code_blocks) else []

    if pretty:
        make_pretty(cleaned)
    _strip_pre_padding(cleaned)  # safety net for any <pre> that did survive (HTML mode)
    html_text = cleaned.xml_encode()

    if markdown:
        output = to_markdown(html_text, **(md_options or {}))
        for placeholder, language, code_text in code_blocks:
            fence = f'```{language}\n{code_text.rstrip()}\n```'
            output = output.replace(placeholder, fence)
    else:
        output = html_text

    print(output, file=out)
    return


def _parse_md_option(raw):
    '''
    Parse one --md-option KEY=VALUE into (key, value), coercing VALUE to
    bool/int where that's unambiguous, else leaving it as a string.
    '''
    key, sep, value = raw.partition('=')
    if not sep:
        raise argparse.ArgumentTypeError(f'expected KEY=VALUE, got {raw!r}')
    if value.lower() in ('true', 'false'):
        value = value.lower() == 'true'
    elif value.lstrip('-').isdigit():
        value = int(value)
    return key, value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source', metavar='FILE_OR_URL', nargs='?',
        help='HTML file or URL to be cleaned up (default: read from stdin)')
    parser.add_argument('-o', '--out', type=argparse.FileType('w'), default=sys.stdout,
        help='file where output should be written (default: write to stdout)')
    parser.add_argument('-m', '--markdown', action='store_true',
        help='render the cleaned result as Markdown instead of HTML (requires html2text)')
    parser.add_argument('--no-pretty', action='store_true',
        help='skip indenting the cleaned HTML (ignored in --markdown mode)')
    parser.add_argument('--indent-code-blocks', action='store_true',
        help='render Markdown code blocks the old html2text way, 4-space indented, '
             'instead of the default fenced ``` blocks (--markdown mode only)')
    parser.add_argument('--md-option', metavar='KEY=VALUE', action='append', type=_parse_md_option,
        default=[], dest='md_options',
        help='set an html2text.HTML2Text attribute directly (--markdown mode only), e.g. '
             '--md-option unicode_snob=true; repeatable. See html2text\'s docs, or '
             '`python -c "import html2text; print([a for a in dir(html2text.HTML2Text()) '
             'if not a.startswith(chr(95))])"` for the full list of settable names')
    parser.add_argument('-v', '--verbose', action='store_true',
        help='show verbose error messages')
    args = parser.parse_args()

    md_options = dict(args.md_options)
    if args.indent_code_blocks:
        md_options.setdefault('backquote_code_style', False)

    run(args.source, out=args.out, markdown=args.markdown, pretty=not args.no_pretty,
        verbose=args.verbose, md_options=md_options, fence_code_blocks=not args.indent_code_blocks)
    args.out.close()


if __name__ == '__main__':
    main()

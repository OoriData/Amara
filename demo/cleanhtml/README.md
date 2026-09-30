# cleanhtml

A small demo CLI, built on Amara's HTML5 parser and MicroXML tree, that
strips the excessive `div`/`span` wrapper nesting typical of "view source"
on the modern web. It's not part of the Amara package -- nothing here is
installed, versioned, or covered by the main test suite -- it's just an
example of what you can build on top of `amara.uxml`, in the same spirit as
`microx` (see `pylib/uxml/cli/microx.py`).

## What it does

Given HTML, `cleanhtml.py`:

- Drops elements that are never material to a reader: `script`, `style`,
  `head`, comments, and the like.
- Unwraps generic/presentational containers (`div`, `span`, `section`,
  `font`, or any tag it doesn't otherwise recognize), splicing their
  children in place and discarding the wrapper tag itself. This is what
  collapses the "excessive layers".
- Keeps structural/semantic markup that actually carries meaning:
  headings, paragraphs, lists, tables, links, images, emphasis, etc.
- Drops presentational attributes (`class`, `id`, `style`, `data-*`, ...),
  keeping only the ones that carry information (`href`, `src`, `alt`,
  `colspan`, ...).
- Collapses ignorable whitespace -- except inside `<pre>`, where whitespace
  is significant and preserved exactly as written (indentation, blank
  lines, and all -- this matters most for code blocks).

The result is the same material text content, restructured onto a much
shallower tree.

See `cleanhtml.clean()` for the actual algorithm, and
`cleanhtml.STRUCTURAL_TAGS` / `DROP_TAGS` / `KEPT_ATTRS` for the rules it
follows -- edit those to taste.

## Usage

```
$ cleanhtml.py page.html
$ cleanhtml.py https://example.com/some-article
$ curl -s https://example.com/some-article | cleanhtml.py
$ cleanhtml.py page.html --markdown -o page.md
```

Run `cleanhtml.py --help` for the full option list.

### Markdown mode

`--markdown` runs the cleaned HTML through [html2text](https://github.com/Alir3z4/html2text/)
instead of printing HTML. It's an optional dependency -- install it with
`pip install html2text` if you want that mode; the rest of the tool works
without it.

Code blocks (`<pre><code class="language-python">...`) render as
language-tagged fenced blocks by default:

    ```python
    def f():
        return 1
    ```

`cleanhtml.py` renders these itself rather than leaving them to html2text:
html2text's own `<pre>` handling (fenced or not) has no way to carry a
code block's language into its output, since there's nowhere in its API
to plug that in. `--indent-code-blocks` falls back to the classic
4-space-indented style (and, since that style has no fence line at all,
no language tag either -- that's inherent to the format, not something
this tool is holding back).

For anything else html2text exposes -- line-wrap width, Unicode
handling, link style, and so on -- pass `--md-option KEY=VALUE`
(repeatable):

```
$ cleanhtml.py page.html --markdown --md-option body_width=100 --md-option unicode_snob=true
```

See [html2text's own docs](https://github.com/Alir3z4/html2text/blob/master/docs/usage.md),
or list every settable name yourself:

```
$ python -c "import html2text; print([a for a in dir(html2text.HTML2Text()) if not a.startswith('_')])"
```

An unrecognized `--md-option` name is a hard error (`SystemExit`), not a
silent no-op.

## Cleaning up a page Chrome saved

For a page `urllib` can't fetch itself -- behind a login wall, or one that's
only fully rendered by JavaScript -- save it from Chrome first (**File >
Save Page As...**, or Cmd/Ctrl-S) and clean up the saved file instead of
the live URL. Chrome offers three formats in that dialog's "Format"
dropdown; all three work with `cleanhtml.py`:

- **Webpage, HTML Only** -- a plain `.html` file. Works as-is; this is the
  same shape as any other HTML file.
- **Webpage, Complete** -- an `.html` file plus a companion `<name>_files/`
  folder holding images, CSS, etc., with links in the HTML pointing into
  that folder. Also works as-is: point `cleanhtml.py` at the `.html` file
  and ignore the folder -- the tool never fetches resources, so the
  missing folder doesn't matter for extracting text content.
- **Webpage, Single File** -- despite the `.html` extension, this is
  actually saved as **MHTML** (RFC 2557): one MIME multipart file with the
  page HTML as one part and each embedded resource as a sibling part.
  `cleanhtml.py` sniffs for this (`is_mhtml()`) and transparently unwraps
  it (`extract_html_from_mhtml()`) before parsing, using nothing but the
  standard library's `email` module -- MHTML is just MIME. Resources
  referenced via `cid:` URLs are left unresolved, same as any other
  resource URL the tool doesn't fetch.

```
$ cleanhtml.py "~/Downloads/Some Article.html" --markdown
```

works the same whether that file is plain HTML, a Complete save, or a
Single File (MHTML) save -- no extra flags needed.

## Try it

`sample.html` is some deliberately over-nested "view source" style markup
to try the tool on, including a code block to see the fenced Markdown
rendering. `sample.mhtml` is the same idea saved as MHTML, standing in for
a Chrome "Webpage, Single File" download:

```
$ python cleanhtml.py sample.html
$ python cleanhtml.py sample.html --markdown
$ python cleanhtml.py sample.mhtml
```

## Tests

`test_cleanhtml.py` exercises the cleaning logic directly (not through the
CLI). It's not wired into the main package's `pytest` run (see
`testpaths` in `pyproject.toml`) -- run it explicitly:

```
$ pytest demo/cleanhtml/test_cleanhtml.py
```

## Known limitation

Because generic containers like `<div class="byline">` are unwrapped just
like any other wrapper, their content lands as bare text alongside
sibling block elements (headings, paragraphs, ...) with no line break of
its own in HTML output mode (Markdown mode handles it fine). If you want
a particular container's grouping preserved, either wrap its content in a
`<p>` yourself before running it through the tool, or add its tag name to
`STRUCTURAL_TAGS`.

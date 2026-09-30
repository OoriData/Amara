# demo

Small standalone CLI tools showing what you can build on top of Amara's
`amara.uxml`/`amara.uxpath`, in the same spirit as `microx`
(`pylib/uxml/cli/microx.py`). Nothing under `demo/` is part of the Amara
package -- not installed, not versioned, not covered by the main test
suite. Each subdirectory is self-contained with its own README.

- [`cleanhtml/`](cleanhtml/README.md) -- strips excessive div/span wrapper
  nesting out of "view source" HTML, with an optional Markdown output mode.

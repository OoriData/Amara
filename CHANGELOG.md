# Changelog

Notable changes to  Format based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/). Project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

<!--
-->
## [Unreleased]

### Added

- Files: LICENSE & CONTRIBUTING.md
- `amara.uxml.isxml`: pure-Python XML byte-string detection heuristic (XML 1.0 Appendix F encoding autodetection), reviving the long-dead `cxmlstring` symbol. `from amara.uxml import isxml` now resolves; the compiled C accelerator remains an optional shadow when built

### Fixed

- `iriref.__new__` now raises `ValueError` (not `NameError`) on invalid IRIs; gettext `_` alias wired up properly in `iri` and `irihelper`
- `iri.iri_to_uri`: non-ASCII percent-encoding no longer raises `TypeError` (`ord()` on an already-int byte)
- `iri.os_path_to_uri` / `uri_to_os_path`: import `pathname2url`/`url2pathname` from `urllib.request` (Py3) instead of the removed `urllib` location
- `inputsource`: `urlopen` now receives the IRI string (was passing the `iri` module); byte inputs wrap in `BytesIO` instead of failing in `StringIO`
- `iridict.has_key`: no longer calls the removed `dict.has_key`
- `asynctools.progress_indicator`: use `asyncio.all_tasks` (was the removed `Task.all_tasks`)
- `uxml.treeiter`: per-pattern event stacks are now independent lists (was aliasing one shared list)
- `uxml.xml.ns_expat_callbacks`: fixed `TypeError` from passing an unknown `asyncio_based_handler` kwarg to the parent
- `uxpath`: fixed `ancestor-or-self` infinite loop, `=` node-comparison operand bug, and `string-length()` (`ctx.node` → `ctx.item`)

### Changed

- Packaging: added `[tool.pytest.ini_options]` (scopes the default run to `test/`, registers the `integration` marker); aligned Python target versions to 3.12; corrected the mypy path

## [4.0.2] - 20251113

### Added

- IRI Part Attributes: Direct attribute access to IRI components (scheme, authority, path, query, fragment, userinfo, host, port), with caching

### Fixed

- Fixed regression cases
- Improved error handling

### Changed

- API cleanup and simplification
- Enhanced README documentation
- Build system and linting improvements
- Removed deprecated utility modules

## [4.0.1] - 20251111

- Initial working release of Amara 4 project lineage

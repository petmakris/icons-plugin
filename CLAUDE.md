# icons

A Claude Code plugin (`icons`, marketplace `icons`, source `./`): the `icons` program, its `/icons` skill and the
picker page. Split out of claude-annotate (now glasshouse) on 9 December 2026 with `skills/icons/` and `bin/icons` unchanged in layout,
because the code imports `skills.icons...`.

- **Public repo.** No machine, host, company or account names in code, tests, docs or pictures. The page and its tests
  use `studio` for a home machine's name. `test_licences.py` guards pictures, catalogs and names under `skills/icons/`.
- **The pictures are not here.** The library is a separate private git repository, found through
  `~/.config/icons/config.json` (`ICONS_CONFIG`): `library`, `home`, `remote_library`, `remote_cli`. Nothing here
  assumes which machine is home; `forward.py` and `library.py` read it.
- **One daemon client:** `from webcompanion import api as wc`, run under `uv` (`bin/icons` and the PEP 723 header of
  `skills/icons/icons.py` both say `webcompanion>=1.1`). Raise the floor in the header and `requirements-test.txt` together.
- **Stdlib plus the daemon client, Python 3.9+.** Image verbs re-run themselves under
  `uv run --python 3.12 --with pillow==11.3.0 --with numpy==2.0.2`.
- Three ties keep copies together: `contract/golden-search.json` (the scorer, also run by the page), `contract/samples/`
  (every verb's `--json` answer; after changing one run
  `uv run --with pytest --with pillow==11.3.0 --with numpy==2.0.2 python -m skills.icons.contract.make_samples`)
  and the fixture library. `skills/icons/static/` and `tests/icons_page.test.mjs` change together.
- `version` lives only in `.claude-plugin/plugin.json`; the marketplace entry has none.
- `icons install` links `~/.local/bin/icons` to this checkout's `bin/icons` (a plugin update moves the cache folder:
  run it again).

Tests: `uv run -q --python 3.12 --with-requirements requirements-test.txt python -m pytest -q` (4 workers; `-n 0` for
serial). The pre-push hook runs the suite with an empty HOME (`git config core.hooksPath .githooks` once per checkout).
Commits are one line. Work on `main`.

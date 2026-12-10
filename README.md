<div align="center">

# icons

### The right picture for a mock-up, in one command.

Find an icon in any of five languages, offline. Embed it into a page as a data URI. Hand it to an app with its licence.<br>
Let a person choose between candidates on a page, or draw a missing one.

[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-d97757?style=flat-square)](https://docs.claude.com/en/docs/claude-code/plugins)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab?style=flat-square)](#install)
[![MIT](https://img.shields.io/badge/licence-MIT-1f2a3a?style=flat-square)](LICENSE)

<img src="docs/img/find.webp" alt="The picker page: a search for camera, eight matching pictures in five families, one selected with its previews on light and dark" width="100%">

</div>

---

## Install

```text
/plugin marketplace add petmakris/icons-plugin
/plugin install icons@icons
! icons install
```

The last line puts `icons` on a plain terminal's PATH (`~/.local/bin/icons`); inside a Claude session the plugin already provides it. You need [uv](https://docs.astral.sh/uv/) and Python 3.9+. Then `icons doctor` checks the machine.

This plugin is the program. The pictures live in a separate git repository of your own, a clone of an icon library. The plugin assumes no folder for it: set it with `icons install --library <folder>` (writes `library` in `~/.config/icons/config.json`) or `ICON_LIBRARY`; until then every verb that needs it says so. The plugin never ships pictures.

## What it does

```text
icons find camera wallet "pocket watch"     # two hits and a miss with its near matches, no network
icons embed mock.html                       # icon:<ref> placeholders become data URIs, licences included
icons export bank wallet --to ./app/icons   # copy pictures into an app with icons.lock.json and LICENCES.txt
icons pick "bank, wallet, tooth"            # a link: a person chooses on the page, the terminal prints the answer
```

Claude uses it through `/icons`: ask for "an icon for a wallet" and it finds one, names the reference it used, and writes `icon:<ref>` placeholders that `icons embed` turns into one self-contained file.

<table>
<tr>
<td width="50%" valign="top">
<img src="docs/img/pick.webp" alt="A request for three pictures, two picked, the third open with a shortlist and previews on light and dark">
<h3>Let a person choose</h3>
<code>icons pick</code> files a request; the picker page shows a shortlist per slot, with each picture on light, on dark and at small sizes.
</td>
<td width="50%" valign="top">
<img src="docs/img/draw.webp" alt="Four drawn candidates for a pocket watch, with the estimate and name fields">
<h3>Draw what is missing</h3>
<code>icons draw</code> asks Gemini for candidates; a person approves the spend, keeps one, and it joins the library.
</td>
</tr>
</table>

## The verbs

| Verb | What it does |
|---|---|
| `find`, `get`, `show`, `catalog` | search the library in en, el, es, fr or it; one picture as a file, data URI, SVG symbol or PNG; one record; a compact listing |
| `embed` | replace `icon:<ref>` placeholders in a file with data URIs, and fail if one is left |
| `export`, `uses`, `check` | copy pictures into an app with a lock and licences; which apps hold a picture; check a folder against the lock |
| `pick`, `latest`, `status` | ask a person to choose on the page; read the answer or a request's state |
| `draw`, `approve`, `keep`, `add` | draw candidates, approve the spend, keep one, cut out a picture drawn elsewhere |
| `retire`, `restore` | hide a picture, reversibly, while no app uses it |
| `budget`, `spend` | the draw budget: caps, the pause switch, the spending log |
| `up`, `open`, `doctor`, `sync`, `gallery`, `install` | start the picker page, print its link, check this machine, pull or push the library, one read-only HTML page, link `icons` onto your PATH |

`icons --help` lists the rest. Exit codes are in `skills/icons/SKILL.md`.

## Where things run

Reading is local and offline on every machine. One machine is the library's home: it draws, keeps new pictures and serves the picker page through the [webcompanion](https://pypi.org/project/webcompanion/) daemon. The other machines forward those verbs to home over `ssh` (`home` in `~/.config/icons/config.json`). With no config a machine is its own home. Until a Gemini key is set, drawing runs on a free `fake` backend that stamps TEST on the nearest picture, so nothing is spent and nothing real is kept by accident.

## Develop

```text
git clone https://github.com/petmakris/icons-plugin && cd icons-plugin
git config core.hooksPath .githooks        # the pre-push hook runs the suite
uv run -q --python 3.12 --with-requirements requirements-test.txt python -m pytest -q
```

The suite runs against a 20-picture fixture library of plain shapes (`skills/icons/contract/library`). The picker page's pictures above come from it: `uv run --with playwright python skills/icons/static/tests/shots.py --out .scratch/shots`.

MIT licensed.

## Config keys and published answers

`~/.config/icons/config.json` (`ICONS_CONFIG` moves it). No key has a path default in code.

| key | meaning |
|---|---|
| `library` | the library folder (also `ICON_LIBRARY`); unset is an error that names this key |
| `home` | `local`, or the ssh name of the machine that draws |
| `remote_cli`, `remote_library` | the program and the library on home (`remote_library` falls back to `library`) |
| `lomem_repo`, `lomem_ref` | the repository `import-lomem` and `check --against` read, a subject folder with no default; the ref defaults to `main` |
| `key_command`, `daily_cap`, `confirm_from`, `auto_approve_from`, `notify`, `link`, ... | see `skills/icons/SKILL.md` |

The tray-page link is found with `@devdomains` by name on `PATH` when it is there (optional), else loopback.

Other programs read the library only through these verbs, never by its path:

- `icons root [--json]` prints the library folder (`{"library", "exists"}`).
- `icons catalog --json [--style S] [--set S] [--group G] [--with-retired]` answers one object: `library` (absolute root),
  `schema`, `version`, `commit` (short HEAD or null), `families` (in order), `sets`, `licences` (each key's `library.json` fields
  plus `texts`, the licence files' contents) and `entries` (every record of the catalog, each with `path`, the absolute 128 px file).

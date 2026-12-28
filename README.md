# JAV Title Categorizer

Flet desktop utilities for JAV media classification, SQLite catalog, filename fixing, actor-based grouping, and ZIP image-archive concatenation.

See [CHANGELOG.md](CHANGELOG.md) for release notes.

## Setup

```sh
pip install -e ".[dev]"
# or: uv sync --extra dev
```

Desktop UI needs the `flet[desktop]` extra (included in project dependencies). If you installed plain `flet` only, run `pip install 'flet[desktop]==0.27.6'` or re-sync with uv.

## Run

```sh
python JavTools.py
```

## Tests

```sh
pytest -q
ruff check .
```

## Project layout

- [`core/`](core/) — business logic (no UI framework)
- [`workers/`](workers/) — background threading wrappers around core
- [`flet_ui/`](flet_ui/) — Flet tabs and shared widgets
- `JavTools.py` — entry point
- `create_javlist.sql` — SQLite schema reference

## Notes

- Database: `javlist.db` at project root (auto-created).
- **Theme:** use the brightness icon in the page header: Light, Dark, or System (follows OS). Stored as `ui_theme` in `~/.jav_tools/settings.json`.
- **JavLib pause:** use **JavLib pause (s)** on the Classifier or Actor Searcher tab (0 = off, default `1.5`). Saved as `javlib_search_pause_seconds` in `~/.jav_tools/settings.json`. Applies before each JavLibrary **web** request (not DB cache hits).
- **JavLibrary rate limits / resume:** web hits are saved to `javlist.db` and per-file `classification_progress` (`resolved`). Actor Searcher **Scan** skips those files (`From database:` in the log) and only opens the browser for the rest. After a rate limit, scan again to continue from the first pending file.
- **Manga Joiner:** add ZIP archives of images, reorder them top-to-bottom, set an output `.zip`, then **Concat**. Images keep original order inside each archive and are renamed continuously (`001.jpg`, `002.jpg`, …). Last input folder and output path are stored as `concat_input_dir` and `concat_output_path` in `~/.jav_tools/settings.json`.

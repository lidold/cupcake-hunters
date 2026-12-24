# Cupcake Hunters

Gamified public dashboard of cupcake rewards per university class. Lecturer edits one Excel file; everything else is automatic.

## Architecture
- `inputs/*cupcake(s) log.xlsx` (private, read-only) -> `sync/engine.py` (parse, validate, aggregate) -> `sync/publish.py` (build static site, force-push one commit to `gh-pages`) -> GitHub Pages.
- launchd agent `com.heylido.cupcake-sync` runs `publish.py sync` on file change and every 10 minutes. It exits when the input hash is unchanged.
- `web/` is a dependency-free frontend. `index.html` is a template (`{{base}}`, `{{class}}`, `{{version}}`) copied once per class. `app.js` renders `data/index.json` and `data/<class>.json`, fetched uncached.
- `config.json` holds badges, titles, theme, milestones, trimester rules and the publish target. `state/` holds build output, history and status.

## Rules
- Never publish student IDs, notes, emails, hidden sheets or the workbook. `.gitignore` protects them; tests assert it. Full names on the public site were approved by the lecturer on 24 Dec 2026.
- Never write to the workbook. Never drop a reward row silently: count it or report it.
- Ranking is 1, 1, 3. Keep wording positive; no negative labels.
- Tests use invented names only. The repository is public.
- Escape all data with `esc()`; the page CSP blocks inline styles and scripts.

## Commands
- Test: `python3 -m unittest discover tests`
- Build preview without publishing: `python3 sync/publish.py check`, then serve `state/preview`
- Publish after editing `web/` or `sync/`: `python3 sync/publish.py sync --force`

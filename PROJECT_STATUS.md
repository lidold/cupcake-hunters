# Project status

Updated 24 Dec 2026. Live at https://lidold.github.io/cupcake-hunters/

## Done
- Phases 1 to 5: data engine, dashboard, GitHub Pages hosting, Mac auto-sync, tests, guides.
- Verified with the real workbook: 1,119 rows, 1,267 cupcakes, 106 students (IBA1 424, IBA2 443, IBA3 400).
- Verified: file save to live site in about 40 seconds; damaged file, two logs, new class, restore and hold after restore (in a separate copy).

## Decisions (lecturer, 24 Dec 2026)
- Auto-sync from the Mac to GitHub Pages, with a public repository.
- Full student names are public.
- Visible sheets only. The hidden `cupcakesbrm` sheet stays private.

## Technical choices
- The site branch is one replaced commit, so old student data does not build up in its history.
- No Trimester column exists, so breaks of more than 28 days split trimesters, labelled by month.
- Averages appear only when a `Roster` sheet exists.

## Known limits
- Updates need this Mac to be on, online and signed in to GitHub (`gh`).
- Links are lowercase; other spellings are redirected by the 404 page.
- "Cupcake Champion" is both the second-place title and the 10 to 19 badge, as in the brief. Change either in `config.json`.

## Pending
- None.

# Lido's Cupcake Hunters 🧁

Dashboard: https://lidold.github.io/cupcake-hunters/

Each class has its own link: add the class name in lowercase, for example `/iba1/`.

## Each week

1. Open the cupcake log in the `inputs` folder.
2. Add the new cupcakes and save.
3. Wait for the "Cupcake dashboard" notification. Students see the update when they refresh, usually within a minute or two.

The Mac must be on and online. If it is asleep or offline, the update goes out when it reconnects (it checks every 10 minutes).

## Things you can do in Excel

- **New student or class:** just add rows. New class pages appear automatically.
- **New trimester:** keep adding to the same sheet. A break of more than 28 days starts a new trimester, and students can switch between them. To decide this yourself, add a `Trimester` column.
- **Keep a sheet private:** hide it. Hidden sheets are never published. Unhiding a sheet publishes it.
- **Show students with no cupcakes yet, and class averages:** add a visible sheet named `Roster` with the columns Class, Student ID, Student Name.
- **Use an alias:** create `inputs/aliases.csv` with the columns `Student ID,Display name`, one student per line.

Keep one cupcake log in `inputs`. Its name can be `Cupcake Log.xlsx` or `cupcakes log.xlsx`.

## Tools (double-click, in `lecturer tools`)

| Tool | What it does |
|---|---|
| Check Excel without publishing | Lists any data problems. Students see no change. |
| Publish now | Publishes immediately. |
| Restore previous version | Puts the last version back. Auto-sync then waits until you next save the Excel file. |
| Turn auto-sync on / off | Starts or stops the background helper. |

`Latest check report.txt` shows the result of the latest check or publish, including rows to fix.

## Change badges, colours or wording

Edit `config.json`: badge names and thresholds, podium titles, class milestones, colours, title and footer. To name a trimester, use its start month: `"trimesterNames": { "2026-08": "Trimester 3, 2026" }`. Saving the file publishes the change.

## Privacy

Anyone with the link can view, screenshot and share the names, totals and badges. Student IDs, emails, notes and the Excel file are not published. Search engines are asked not to list the site, but this is a request, not a lock. If a student objects, use an alias. Fonts load from Google Fonts.

## Troubleshooting

| Problem | Try this |
|---|---|
| Dashboard has not changed | Refresh after two minutes, then read `Latest check report.txt`. |
| "Not published" notification | Fix what the message names and save again. Students still see the last good version. |
| "Several cupcake logs" | Leave one log in `inputs` and move the others elsewhere. |
| Could not reach GitHub | Check the internet. If it continues, run `gh auth login` in Terminal. |
| No updates or notifications at all | Double-click "Turn auto-sync on". Do this too if you move or rename the project folder. |
| "Python with openpyxl was not found" | Run `python3 -m pip install openpyxl` in Terminal, then "Turn auto-sync on". |
| A tool will not open | Right-click it and choose Open. |
| Wrong data was published | Double-click "Restore previous version", correct the Excel file, then save. |

"""Turns the cupcake log workbook into public, class-by-class dashboard data.

Pure functions only: no network, and the workbook is read from memory so it is never modified.
"""
import csv
import io
import re
import unicodedata
import zipfile
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

import openpyxl

HEADERS = {
    "date": {"session week", "session date", "date", "week", "session"},
    "class": {"class", "class name", "group"},
    "id": {"student id", "id", "student number"},
    "name": {"student name", "name", "full name"},
    "cupcakes": {"cupcakes", "cupcake", "cupcake earned", "cupcakes earned"},
    "term": {"trimester", "term", "semester"},
    "notes": {"notes", "note", "reason"},
}
RESERVED_SLUGS = {"data", "assets"}


class WorkbookError(Exception):
    """The workbook cannot be published at all. The message is shown to the lecturer."""


def clean(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return " ".join(unicodedata.normalize("NFC", str(value)).split())


def fold(text):
    return clean(text).casefold()


def ascii_key(text):
    text = clean(text).replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def class_key(text):
    """'IBA1', 'iba 1' and 'IBA-1' are the same class."""
    return ascii_key(text) or fold(text)


def parse_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool) and 30000 < value < 80000:
        return date(1899, 12, 30) + timedelta(days=int(value))
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(clean(value), fmt).date()
        except ValueError:
            pass
    return None


def parse_number(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(clean(value))
    except ValueError:
        return None
    if number != number or abs(number) == float("inf"):
        return None
    return int(number) if number.is_integer() else round(number, 2)


def find_header(sheet):
    for row_no, row in enumerate(sheet.iter_rows(min_row=1, max_row=10, values_only=True), 1):
        columns = {}
        for index, cell in enumerate(row):
            for field, names in HEADERS.items():
                if fold(cell) in names:
                    columns.setdefault(field, index)
        if "class" in columns and "name" in columns:
            return row_no, columns
    return None, {}


def read_workbook(content):
    """Returns (records, roster, issues). Hidden sheets are private and are not read."""
    try:
        book = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
    except (zipfile.BadZipFile, KeyError, ValueError, OSError) as error:
        raise WorkbookError("The Excel file could not be opened. It may be damaged or still saving.") from error
    records, roster, issues = [], [], []
    for sheet in book.worksheets:
        if sheet.sheet_state != "visible":
            issues.append(("info", f"Sheet '{sheet.title}' is hidden, so it was not published."))
            continue
        header_row, columns = find_header(sheet)
        is_roster = "roster" in fold(sheet.title)
        if not columns or ("cupcakes" not in columns and not is_roster):
            issues.append(("warning", f"Sheet '{sheet.title}' was skipped: it needs Class, Student Name and Cupcakes columns."))
            continue
        for row_no, row in enumerate(sheet.iter_rows(min_row=header_row + 1, values_only=True), header_row + 1):
            get = lambda field: row[columns[field]] if field in columns else None
            if all(clean(get(field)) == "" for field in columns):
                continue
            entry = {
                "where": f"{sheet.title}, row {row_no}",
                "class": clean(get("class")),
                "id": clean(get("id")),
                "name": clean(get("name")),
            }
            if is_roster:
                roster.append(entry)
                continue
            entry.update(raw_date=get("date"), raw_cupcakes=get("cupcakes"),
                         term=clean(get("term")), notes=clean(get("notes")))
            records.append(entry)
    return records, roster, issues


def validate(records, roster, issues, today):
    """Repairs only what other rows prove, and reports everything else. Never drops a row silently."""
    names_by_id, classes_by_id, ids_by_name = defaultdict(Counter), defaultdict(Counter), defaultdict(set)
    for r in records + roster:
        if r["id"] and r["name"]:
            names_by_id[r["id"]][r["name"]] += 1
        if r["id"] and r["class"]:
            classes_by_id[r["id"]][class_key(r["class"])] += 1
        if r["id"] and r["name"] and r["class"]:
            ids_by_name[class_key(r["class"]), fold(r["name"])].add(r["id"])
    labels = defaultdict(Counter)
    for r in records + roster:
        if r["class"]:
            labels[class_key(r["class"])][r["class"]] += 1

    def identify(r):
        where = r["where"]
        if not r["class"]:
            options = classes_by_id.get(r["id"], {}) if r["id"] else {}
            if len(options) != 1:
                issues.append(("error", f"{where}: Class is missing, so this row was not counted."))
                return False
            r["class_key"] = next(iter(options))
            issues.append(("warning", f"{where}: Class is missing; filled from this student's other rows."))
        else:
            r["class_key"] = class_key(r["class"])
        if not r["name"]:
            if not names_by_id.get(r["id"]):
                issues.append(("error", f"{where}: Student Name is missing, so this row was not counted."))
                return False
            issues.append(("warning", f"{where}: Student Name is missing; filled using the Student ID."))
            r["name"] = names_by_id[r["id"]].most_common(1)[0][0]
        if r["id"]:
            r["key"] = "id:" + r["id"]
        else:
            matches = ids_by_name.get((r["class_key"], fold(r["name"])), set())
            r["key"] = "id:" + next(iter(matches)) if len(matches) == 1 else "name:" + fold(r["name"])
            issues.append(("warning", f"{where}: Student ID is missing; matched by name instead."))
        return True

    valid, seen = [], {}
    for r in records:
        if not identify(r):
            continue
        r["cupcakes"] = parse_number(r["raw_cupcakes"])
        if r["cupcakes"] is None:
            issues.append(("error", f"{r['where']}: Cupcakes is missing or not a number, so this row was not counted."))
            continue
        if r["cupcakes"] <= 0:
            issues.append(("warning", f"{r['where']}: Cupcakes is {r['cupcakes']}. It was counted as written."))
        r["date"] = parse_date(r["raw_date"])
        if r["date"] is None:
            issues.append(("warning", f"{r['where']}: Date is missing or unreadable. Cupcakes were counted, but not in weekly charts."))
        elif r["date"] > today + timedelta(days=7):
            issues.append(("warning", f"{r['where']}: Date {r['date']} is in the future."))
        signature = (r["class_key"], r["key"], r["date"], r["cupcakes"], fold(r["notes"]))
        if signature in seen:
            issues.append(("warning", f"{r['where']}: Looks identical to {seen[signature]}. Both were counted."))
        else:
            seen[signature] = r["where"]
        valid.append(r)
    for student, names in names_by_id.items():
        if len({fold(n) for n in names}) > 1:
            issues.append(("warning", f"Student ID {student} has several names: {', '.join(names)}. The most frequent is shown."))
    for student, classes in classes_by_id.items():
        if len(classes) > 1:
            shown = ", ".join(labels[c].most_common(1)[0][0] for c in classes)
            issues.append(("warning", f"Student ID {student} appears in several classes: {shown}. Each class is counted separately."))
    for (cls, _), ids in ids_by_name.items():
        if len(ids) > 1:
            name = names_by_id[next(iter(ids))].most_common(1)[0][0]
            issues.append(("warning", f"{len(ids)} students named {name} are in {labels[cls].most_common(1)[0][0]}. They are kept separate; consider aliases."))
    roster = [r for r in roster if identify(r)]
    return valid, roster, {k: c.most_common(1)[0][0] for k, c in labels.items()}, names_by_id


def assign_terms(records, config):
    """Uses the Trimester column when filled; otherwise splits dates at long breaks."""
    names, terms = config.get("trimesterNames", {}), {}
    gap = timedelta(days=config.get("trimesterGapDays", 28))
    dated = sorted((r for r in records if not r["term"] and r["date"]), key=lambda r: r["date"])
    groups = []
    for r in dated:
        if not groups or r["date"] - groups[-1][-1]["date"] > gap:
            groups.append([])
        groups[-1].append(r)
    for group in groups:
        first, last = group[0]["date"], group[-1]["date"]
        key = first.strftime("%Y-%m")
        if key in terms:
            key = first.isoformat()
        start = first.strftime("%b") if first.year == last.year else first.strftime("%b %Y")
        same = (first.year, first.month) == (last.year, last.month)
        label = last.strftime("%b %Y") if same else f"{start} – {last.strftime('%b %Y')}"
        terms[key] = {"key": key, "label": names.get(key, label), "start": first}
        for r in group:
            r["term_key"] = key
    for r in records:
        if r["term"]:
            key = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", r["term"]).encode("ascii", "ignore").decode().lower()).strip("-") or "term"
            entry = terms.setdefault(key, {"key": key, "label": names.get(key, r["term"]), "start": r["date"] or date.max})
            if r["date"]:
                entry["start"] = min(entry["start"], r["date"])
            r["term_key"] = key
    for r in records:
        if "term_key" not in r:
            r["term_key"] = next(iter(terms)) if len(terms) == 1 else None
    return sorted(terms.values(), key=lambda t: t["start"])


def badge_index(total, badges):
    return max((i for i, b in enumerate(badges) if total >= b["min"]), default=0)


def build_view(records, roster_keys, display, badges):
    """Everything one page needs for one class and one period."""
    totals = {key: 0 for key in roster_keys}
    by_day, weeks = defaultdict(lambda: defaultdict(int)), defaultdict(int)
    for r in records:
        totals[r["key"]] = totals.get(r["key"], 0) + r["cupcakes"]
        if r["date"]:
            by_day[r["date"]][r["key"]] += r["cupcakes"]
            weeks[r["date"] - timedelta(days=r["date"].weekday())] += r["cupcakes"]
    ordered = sorted(totals, key=lambda k: (-totals[k], ascii_key(display[k]), display[k]))
    students, previous, rank = [], None, 0
    for position, key in enumerate(ordered, 1):
        if totals[key] != previous:  # equal totals share a rank: 1, 1, 3
            rank, previous = position, totals[key]
        students.append({"name": display[key], "total": totals[key], "rank": rank,
                         "badge": badge_index(totals[key], badges)})
    running, unlocked = defaultdict(int), []
    for day in sorted(by_day):
        for key, amount in by_day[day].items():
            before = badge_index(running[key], badges)
            running[key] += amount
            after = badge_index(running[key], badges)
            if after > before:
                unlocked.append({"date": day.isoformat(), "name": display[key], "badge": after})
    unlocked.sort(key=lambda u: (u["date"], u["badge"]), reverse=True)
    timeline = []
    if weeks:
        week = min(weeks)
        while week <= max(weeks):
            timeline.append({"week": week.isoformat(), "total": weeks.get(week, 0)})
            week += timedelta(days=7)
    total = sum(totals.values())
    return {
        "students": students,
        "stats": {
            "total": total,
            "hunters": sum(1 for t in totals.values() if t > 0),
            "highest": max(totals.values(), default=0),
            "average": round(total / len(totals), 1) if roster_keys and totals else None,
        },
        "weeks": timeline,
        "recent": unlocked[:8],
        "lastSession": max(by_day).isoformat() if by_day else None,
    }


def read_aliases(text):
    """CSV with two columns: Student ID, Display name."""
    aliases = {}
    for row in csv.reader(io.StringIO(text.lstrip("\ufeff"))):
        if len(row) >= 2 and clean(row[0]) and clean(row[1]) and fold(row[0]) not in HEADERS["id"]:
            aliases["id:" + clean(row[0])] = clean(row[1])
    return aliases


def build(content, config, aliases=None, today=None, published_at=None):
    """Returns (files, issues, summary). `files` maps a public path to JSON-ready data."""
    today, aliases = today or date.today(), aliases or {}
    records, roster, issues = read_workbook(content)
    records, roster, labels, names_by_id = validate(records, roster, issues, today)
    if not records:
        raise WorkbookError("No usable cupcake records were found in the visible sheets.")
    terms = assign_terms(records, config)
    badges = sorted(config["badges"], key=lambda b: b["min"])
    published_at = published_at or datetime.now().astimezone().isoformat(timespec="seconds")

    files, classes, slugs = {}, [], set(RESERVED_SLUGS)
    for cls in sorted({r["class_key"] for r in records + roster}, key=lambda c: fold(labels[c])):
        slug = base = ascii_key(labels[cls]) or "class"
        number = 2
        while slug in slugs:
            slug, number = f"{base}-{number}", number + 1
        slugs.add(slug)
        mine = [r for r in records if r["class_key"] == cls]
        members = [r for r in roster if r["class_key"] == cls]
        display = {}
        for r in mine + members:
            known = names_by_id.get(r["id"]) if r["id"] else None
            display.setdefault(r["key"], aliases.get(r["key"]) or (known.most_common(1)[0][0] if known else r["name"]))
        repeated = Counter(fold(n) for n in display.values())
        counter = Counter()
        for key in sorted(display):
            folded = fold(display[key])
            if repeated[folded] > 1:
                counter[folded] += 1
                display[key] += f" ({counter[folded]})"
        roster_keys = list(dict.fromkeys(r["key"] for r in members))
        outside = {r["key"] for r in mine} - set(roster_keys)
        if roster_keys and outside:
            issues.append(("warning", f"{labels[cls]}: {len(outside)} student(s) in the log are not on the Roster sheet. They are still shown."))
        views = []
        for term in terms:
            chosen = [r for r in mine if r["term_key"] == term["key"]]
            if chosen:
                views.append({"key": term["key"], "label": term["label"], **build_view(chosen, roster_keys, display, badges)})
        if len(views) != 1 or len(mine) != sum(r["term_key"] == views[0]["key"] for r in mine):
            views.append({"key": "all", "label": "All time", **build_view(mine, roster_keys, display, badges)})
        default = views[-2] if len(views) > 1 else views[0]
        files[f"data/{slug}.json"] = {"name": labels[cls], "slug": slug, "hasRoster": bool(roster_keys),
                                      "defaultTerm": default["key"], "terms": views, "publishedAt": published_at}
        classes.append({"name": labels[cls], "slug": slug, "term": default["label"],
                        "total": default["stats"]["total"], "hunters": default["stats"]["hunters"]})
    files["data/index.json"] = {
        "site": config["site"], "theme": config["theme"], "badges": badges,
        "podiumTitles": config["podiumTitles"], "classMilestones": sorted(config["classMilestones"]),
        "classes": classes, "publishedAt": published_at,
    }
    summary = {"rows": len(records), "cupcakes": sum(r["cupcakes"] for r in records), "classes": classes}
    return files, issues, summary

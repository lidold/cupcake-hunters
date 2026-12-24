"""Run with: python3 -m unittest discover tests   (all names here are invented)"""
import io
import json
import sys
import unittest
from datetime import date, datetime
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "sync"))
from engine import WorkbookError, build, read_aliases  # noqa: E402

CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
HEAD = ["Session week", "Class", "Student ID", "Student Name", "cupcakes", "Notes"]
D1, D2 = datetime(2026, 9, 7), datetime(2026, 9, 14)


def book(rows, head=HEAD, extra=None):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "log"
    for row in [head] + rows:
        ws.append(row)
    for title, content, state in extra or []:
        sheet = wb.create_sheet(title)
        sheet.sheet_state = state
        for row in content:
            sheet.append(row)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def run(rows, **kw):
    aliases = kw.pop("aliases", None)
    return build(book(rows, **kw), CONFIG, aliases, today=date(2026, 12, 1))


def students(files, slug="a1", term=0):
    return [(s["name"], s["total"], s["rank"]) for s in files[f"data/{slug}.json"]["terms"][term]["students"]]


class EngineTests(unittest.TestCase):
    def test_totals_and_ties_share_rank(self):
        files, issues, _ = run([[D1, "A1", 1, "Ann", 2, ""], [D2, "A1", 1, "Ann", 3, ""], [D1, "A1", 2, "Bob", 5, ""], [D1, "A1", 3, "Cy", 1, ""]])
        self.assertEqual(students(files), [("Ann", 5, 1), ("Bob", 5, 1), ("Cy", 1, 3)])
        self.assertEqual(issues, [])

    def test_same_name_different_ids_stay_separate(self):
        files, issues, _ = run([[D1, "A1", 1, "Ann", 2, ""], [D1, "A1", 2, "Ann", 1, ""]])
        self.assertEqual(students(files), [("Ann (1)", 2, 1), ("Ann (2)", 1, 2)])
        self.assertTrue(any("2 students named Ann" in m for _, m in issues))

    def test_classes_are_separate_and_spelling_is_normalised(self):
        files, _, _ = run([[D1, "A1", 1, "Ann", 2, ""], [D1, "a 1", 1, "Ann", 1, ""], [D1, "New Class", 9, "Zed", 4, ""]])
        self.assertEqual(students(files), [("Ann", 3, 1)])
        self.assertEqual(students(files, "newclass"), [("Zed", 4, 1)])

    def test_missing_values_are_reported(self):
        files, issues, summary = run([
            [D1, "A1", 1, "Ann", 2, ""], [D1, "A1", None, "Ann", 1, ""], [D2, "A1", 1, None, 1, ""],
            [D1, "A1", 1, "Ann", None, "x"], [D1, "A1", 1, "Ann", "lots", ""], [None, "A1", 1, "Ann", 1, "undated"],
            [D1, None, 1, "Ann", 1, "no class"], [D1, None, 7, "Ghost", 1, ""]])
        self.assertEqual(students(files), [("Ann", 6, 1)])
        self.assertEqual(sum(level == "error" for level, _ in issues), 3)
        self.assertEqual(summary["rows"], 5)

    def test_duplicates_are_counted_and_flagged(self):
        files, issues, _ = run([[D1, "A1", 1, "Ann", 1, "quiz"]] * 2)
        self.assertEqual(students(files), [("Ann", 2, 1)])
        self.assertIn("Both were counted", issues[0][1])

    def test_trimesters_split_on_long_breaks(self):
        files, _, _ = run([[datetime(2026, 1, 12), "A1", 1, "Ann", 9, ""], [D1, "A1", 1, "Ann", 1, ""], [None, "A1", 1, "Ann", 5, ""]])
        data = files["data/a1.json"]
        self.assertEqual([t["key"] for t in data["terms"]], ["2026-01", "2026-09", "all"])
        self.assertEqual(data["defaultTerm"], "2026-09")
        self.assertEqual([t["stats"]["total"] for t in data["terms"]], [9, 1, 15])

    def test_trimester_column_wins(self):
        head = HEAD + ["Trimester"]
        files, _, _ = run([[D1, "A1", 1, "Ann", 1, "", "T1 2026"], [D2, "A1", 1, "Ann", 2, "", "T2 2026"]], head=head)
        self.assertEqual([t["label"] for t in files["data/a1.json"]["terms"]], ["T1 2026", "T2 2026", "All time"])

    def test_hidden_sheet_is_private(self):
        files, _, _ = run([[D1, "A1", 1, "Ann", 1, ""]], extra=[("old", [HEAD, [D1, "Z9", 5, "Secret", 1, ""]], "hidden")])
        self.assertNotIn("Secret", json.dumps(files))
        self.assertNotIn("data/z9.json", files)

    def test_roster_adds_zero_students_and_average(self):
        roster = [["Class", "Student ID", "Student Name"], ["A1", 1, "Ann"], ["A1", 2, "Bob"]]
        files, _, _ = run([[D1, "A1", 1, "Ann", 3, ""]], extra=[("Roster", roster, "visible")])
        view = files["data/a1.json"]["terms"][0]
        self.assertEqual(students(files), [("Ann", 3, 1), ("Bob", 0, 2)])
        self.assertEqual((view["stats"]["average"], view["stats"]["hunters"]), (1.5, 1))

    def test_private_fields_never_published(self):
        files, _, _ = run([[D1, "A1", 22299999, "Ann", 1, "private remark"]], aliases=read_aliases("Student ID,Display name\n22299999,Sunny"))
        text = json.dumps(files)
        for secret in ("22299999", "private remark", "Ann"):
            self.assertNotIn(secret, text)
        self.assertIn("Sunny", text)

    def test_unusable_files_are_refused(self):
        for content in (b"not excel", book([])):
            with self.assertRaises(WorkbookError):
                build(content, CONFIG)

    def test_repeat_builds_are_identical(self):
        content = book([[D1, "A1", 1, "Ann", 2, ""]])
        self.assertEqual(build(content, CONFIG, published_at="x"), build(content, CONFIG, published_at="x"))

    def test_badge_thresholds_and_weeks(self):
        files, _, _ = run([[D1, "A1", i, f"S{i}", n, ""] for i, n in enumerate([1, 4, 5, 19, 20])] + [[datetime(2026, 9, 24), "A1", 0, "S0", 1, ""]])
        view = files["data/a1.json"]["terms"][0]
        self.assertEqual({s["total"]: s["badge"] for s in view["students"]}, {20: 5, 19: 4, 5: 3, 4: 2, 2: 2})
        self.assertEqual([w["total"] for w in view["weeks"]], [49, 0, 1])


if __name__ == "__main__":
    unittest.main()

import json
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from deadline_planner.input import Day, Task, Workload, load_workload
from deadline_planner.planner import make_plan
from deadline_planner.report import render_report, write_plan


class PlannerTests(unittest.TestCase):
    def test_splits_task_across_days_and_counts_deadline_day(self):
        workload = Workload(
            date(2026, 12, 7),
            [Day(date(2026, 12, 8), 45), Day(date(2026, 12, 7), 45)],
            [Task("lab", "Лабораторная", date(2026, 12, 8), 70)],
        )
        result = make_plan(workload)
        self.assertEqual(
            [day["allocations"] for day in result["calendar"]],
            [[{"task_id": "lab", "minutes": 45}], [{"task_id": "lab", "minutes": 25}]],
        )
        self.assertEqual(result["tasks"][0]["status"], "planned")
        self.assertEqual(result["totals"]["free_minutes"], 20)

    def test_prioritizes_earliest_deadline_and_breaks_ties_by_id(self):
        first = date(2026, 12, 7)
        later = date(2026, 12, 9)
        workload = Workload(
            first,
            [Day(first, 60), Day(later, 45)],
            [Task("x", "Позже", later, 30), Task("b", "Вторая", first, 40),
             Task("a", "Первая", first, 40)],
        )
        result = make_plan(workload)
        self.assertEqual(result["calendar"][0]["allocations"], [
            {"task_id": "a", "minutes": 40}, {"task_id": "b", "minutes": 20}
        ])
        self.assertEqual(result["calendar"][1]["allocations"], [{"task_id": "x", "minutes": 30}])
        self.assertEqual(result["tasks"][1]["missing_minutes"], 20)

    def test_reports_overdue_task_without_consuming_capacity(self):
        today = date(2026, 12, 7)
        workload = Workload(today, [Day(today, 30)], [
            Task("old", "Просрочено", date(2026, 12, 6), 30),
            Task("new", "Сегодня", today, 30),
        ])
        result = make_plan(workload)
        self.assertEqual(result["tasks"][0]["status"], "already_overdue")
        self.assertEqual(result["tasks"][0]["planned_minutes"], 0)
        self.assertEqual(result["calendar"][0]["allocations"], [{"task_id": "new", "minutes": 30}])

    def test_reports_empty_calendar_and_empty_tasks(self):
        start = date(2026, 12, 7)
        result = make_plan(Workload(start, [], [Task("lab", "Лабораторная", start, 30)]))
        self.assertEqual(result["tasks"][0]["status"], "shortage")
        self.assertEqual(result["totals"]["missing_minutes"], 30)
        self.assertIn("Нет доступных дней", render_report(result))
        self.assertIn("Нет задач", render_report(make_plan(Workload(start, [], []))))

    def test_escapes_titles_in_report_tables(self):
        start = date(2026, 12, 7)
        result = make_plan(Workload(start, [Day(start, 5)], [
            Task("example", "<b>A | B</b>", start, 5),
        ]))
        self.assertEqual(render_report(result).count("&#60;b&#62;A &#124; B&#60;/b&#62;"), 2)

    def test_existing_output_directory_is_preserved(self):
        result = make_plan(Workload(date(2026, 12, 7), [], []))
        with TemporaryDirectory() as temp:
            output = Path(temp) / "result"
            write_plan(result, output)
            before = {path.name: path.read_bytes() for path in output.iterdir()}
            with self.assertRaises(FileExistsError):
                write_plan(result, output)
            after = {path.name: path.read_bytes() for path in output.iterdir()}
        self.assertEqual(before, after)
        self.assertEqual(set(after), {"plan.json", "report.md"})


class InputTests(unittest.TestCase):
    def test_rejects_bad_dates_invalid_minutes_and_duplicates(self):
        day = {"date": "2026-12-07", "minutes": 45}
        task = {"id": "p1", "title": "Задача", "deadline": "2026-12-07", "minutes": 30}
        base = {"start_date": "2026-12-07", "availability": [day], "tasks": [task]}
        cases = [
            ({"start_date": "2026-12-32"}, r"start_date"),
            ({"availability": [{**day, "date": "2026-12-06"}]}, r"availability\[0\]\.date"),
            ({"availability": [{**day, "minutes": 1441}]}, r"availability\[0\]\.minutes"),
            ({"availability": [day, day]}, r"availability\[1\]\.date"),
            ({"tasks": [{**task, "minutes": True}]}, r"tasks\[0\]\.minutes"),
            ({"tasks": [{**task, "title": "   "}]}, r"tasks\[0\]\.title"),
            ({"tasks": [task, task]}, r"tasks\[1\]\.id"),
            ({"typo": 0}, r"неизвестное поле"),
        ]
        with TemporaryDirectory() as temp:
            source = Path(temp) / "input.json"
            for change, diagnostic in cases:
                with self.subTest(change=change):
                    source.write_text(json.dumps({**base, **change}), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, diagnostic):
                        load_workload(source)

    def test_accepts_utf8_with_bom(self):
        with TemporaryDirectory() as temp:
            source = Path(temp) / "input.json"
            source.write_text(
                '{"start_date":"2026-12-07","availability":[],"tasks":[]}',
                encoding="utf-8-sig",
            )
            self.assertEqual(load_workload(source), Workload(date(2026, 12, 7), [], []))

    def test_rejects_duplicate_json_key(self):
        with TemporaryDirectory() as temp:
            source = Path(temp) / "input.json"
            source.write_text('{"tasks":[],"tasks":[]}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "повторяющийся ключ JSON 'tasks'"):
                load_workload(source)


if __name__ == "__main__":
    unittest.main()

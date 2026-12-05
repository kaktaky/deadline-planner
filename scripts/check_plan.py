"""Сверить JSON, созданный CLI, с исходными задачами и дневными лимитами."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path


def verify(source, plan):
    tasks = {task["id"]: task for task in source["tasks"]}
    limits = {day["date"]: day["minutes"] for day in source["availability"]}
    if plan["start_date"] != source["start_date"]:
        raise ValueError("изменена дата начала планирования")
    if [day["date"] for day in plan["calendar"]] != sorted(limits):
        raise ValueError("список дат в плане отличается от входных данных")
    expected_order = sorted(tasks, key=lambda task_id: (tasks[task_id]["deadline"], task_id))
    if [row["id"] for row in plan["tasks"]] != expected_order:
        raise ValueError("в плане изменён состав или порядок задач")

    by_task = Counter()
    free = 0
    for day in plan["calendar"]:
        day_date = day["date"]
        limit = limits[day_date]
        booked = 0
        for block in day["allocations"]:
            task_id, minutes = block["task_id"], block["minutes"]
            if task_id not in tasks:
                raise ValueError(f"{day_date}: неизвестная задача {task_id!r}")
            if not source["start_date"] <= day_date <= tasks[task_id]["deadline"]:
                raise ValueError(f"{day_date}: блок {task_id!r} выходит за допустимые даты")
            if type(minutes) is not int or minutes <= 0:
                raise ValueError(f"{day_date}: недопустимое время блока {task_id!r}")
            booked += minutes
            by_task[task_id] += minutes
        if day["available_minutes"] != limit or booked > limit:
            raise ValueError(f"{day_date}: лимит {limit} мин., распределено {booked} мин.")
        if day["free_minutes"] != limit - booked:
            raise ValueError(f"{day_date}: неверное количество свободных минут")
        free += limit - booked

    for row in plan["tasks"]:
        task_id = row["id"]
        task = tasks[task_id]
        booked = by_task[task_id]
        missing = task["minutes"] - booked
        if not missing:
            status = "planned"
        elif task["deadline"] < source["start_date"]:
            status = "already_overdue"
        else:
            status = "shortage"
        expected = {
            "title": task["title"].strip(),
            "deadline": task["deadline"],
            "required_minutes": task["minutes"],
            "planned_minutes": booked,
            "missing_minutes": missing,
            "status": status,
        }
        if missing < 0:
            raise ValueError(f"{task_id}: выделено {booked} мин. при потребности {task['minutes']}")
        for field, value in expected.items():
            if row[field] != value:
                raise ValueError(f"{task_id}.{field}: получено {row[field]!r}, ожидается {value!r}")

    required = sum(task["minutes"] for task in tasks.values())
    planned = by_task.total()
    expected_totals = {
        "required_minutes": required,
        "planned_minutes": planned,
        "missing_minutes": required - planned,
        "available_minutes": sum(limits.values()),
        "free_minutes": free,
    }
    if plan["totals"] != expected_totals:
        raise ValueError(f"не сходятся итоги: {plan['totals']!r}, ожидается {expected_totals!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    try:
        source = json.loads(args.input.read_text(encoding="utf-8-sig"))
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        verify(source, plan)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Проверка плана не пройдена: {error}", file=sys.stderr)
        return 1
    print(f"План сверён с входом: задач — {len(plan['tasks'])}, дней — {len(plan['calendar'])}.")
    print("Сроки, дневные лимиты, остатки и общие итоги сошлись.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

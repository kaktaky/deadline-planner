import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    deadline: date
    minutes: int


@dataclass(frozen=True)
class Day:
    date: date
    minutes: int


@dataclass(frozen=True)
class Workload:
    start_date: date
    days: list[Day]
    tasks: list[Task]


def _object(value, path, *fields):
    if not isinstance(value, dict):
        raise ValueError(f"{path}: ожидается объект")
    missing = sorted(set(fields) - value.keys())
    extra = sorted(value.keys() - set(fields))
    if missing:
        raise ValueError(f"{path}: отсутствует поле {missing[0]!r}")
    if extra:
        raise ValueError(f"{path}: неизвестное поле {extra[0]!r}")
    return value


def _list(value, path):
    if not isinstance(value, list):
        raise ValueError(f"{path}: ожидается массив")
    return value


def _date(value, path):
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise ValueError(f"{path}: нужна действительная дата в формате ГГГГ-ММ-ДД")


def _minutes(value, path, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{path}: нужно целое число от {minimum} до {maximum}")
    return value


def _unique_json_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"повторяющийся ключ JSON {key!r}")
        result[key] = value
    return result


def load_workload(source: Path) -> Workload:
    raw = json.loads(source.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_json_keys)
    root = _object(raw, "вход", "start_date", "availability", "tasks")
    start = _date(root["start_date"], "start_date")
    days = []
    seen_dates = set()
    for i, value in enumerate(_list(root["availability"], "availability")):
        path = f"availability[{i}]"
        row = _object(value, path, "date", "minutes")
        day = _date(row["date"], f"{path}.date")
        if day < start:
            raise ValueError(f"{path}.date: день раньше начала планирования ({start})")
        if day in seen_dates:
            raise ValueError(f"{path}.date: дата {day} уже указана")
        seen_dates.add(day)
        minutes = _minutes(row["minutes"], f"{path}.minutes", 0, 1440)
        days.append(Day(day, minutes))

    tasks = []
    seen_ids = set()
    for i, value in enumerate(_list(root["tasks"], "tasks")):
        path = f"tasks[{i}]"
        row = _object(value, path, "id", "title", "deadline", "minutes")
        task_id = row["id"]
        if not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", task_id):
            raise ValueError(f"{path}.id: допустимы только A–Z, a–z, цифры, _ и -")
        if task_id in seen_ids:
            raise ValueError(f"{path}.id: идентификатор {task_id!r} уже указан")
        seen_ids.add(task_id)
        title = row["title"]
        if not isinstance(title, str) or not title.strip() or not title.isprintable():
            raise ValueError(f"{path}.title: нужна непустая строка без управляющих символов")
        deadline = _date(row["deadline"], f"{path}.deadline")
        minutes = _minutes(row["minutes"], f"{path}.minutes", 1, 1_000_000)
        tasks.append(Task(task_id, title.strip(), deadline, minutes))

    return Workload(start, days, tasks)

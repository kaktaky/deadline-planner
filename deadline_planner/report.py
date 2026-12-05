import json
from pathlib import Path
from tempfile import TemporaryDirectory

STATUS = {
    "planned": "Хватает времени",
    "shortage": "Не хватает времени до срока",
    "already_overdue": "Срок уже прошёл",
}

# Экранируем текст из входных данных внутри ячеек Markdown.
MARKDOWN_ESCAPE = str.maketrans({char: f"&#{ord(char)};" for char in "&<>|\\`*_~[]!"})


def render_report(plan: dict) -> str:
    total = plan["totals"]
    lines = [
        "# План учебной нагрузки",
        "",
        f"Начало планирования: **{plan['start_date']}**.",
        "",
        f"**Запланировано {total['planned_minutes']} из {total['required_minutes']} мин.** "
        f"Не распределено **{total['missing_minutes']} мин.** "
        f"Свободно **{total['free_minutes']} из {total['available_minutes']} мин.**",
        "",
        "## Задачи",
        "",
        "| Задача | Срок | Нужно, мин | В плане, мин | Не хватает, мин | Статус |",
        "|---|---|---:|---:|---:|---|",
    ]
    titles = {task["id"]: task["title"].translate(MARKDOWN_ESCAPE) for task in plan["tasks"]}
    for task in plan["tasks"]:
        lines.append(
            f"| {titles[task['id']]} | {task['deadline']} | {task['required_minutes']} | "
            f"{task['planned_minutes']} | {task['missing_minutes']} | {STATUS[task['status']]} |"
        )
    if not plan["tasks"]:
        lines.append("| Нет задач | — | — | — | — | — |")

    lines.extend([
        "",
        "## План по дням",
        "",
        "| День | Учебные блоки | Доступно, мин | Свободно, мин |",
        "|---|---|---:|---:|",
    ])
    for day in plan["calendar"]:
        blocks = "; ".join(
            f"{titles[block['task_id']]} — {block['minutes']} мин"
            for block in day["allocations"]
        ) or "—"
        lines.append(
            f"| {day['date']} | {blocks} | {day['available_minutes']} | {day['free_minutes']} |"
        )
    if not plan["calendar"]:
        lines.append("| Нет доступных дней | — | — | — |")
    return "\n".join(lines) + "\n"


def write_plan(plan: dict, output: Path) -> None:
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"выходной путь уже существует: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".planner-", dir=output.parent) as temp:
        staging = Path(temp) / "plan"
        staging.mkdir()
        (staging / "plan.json").write_text(
            json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (staging / "report.md").write_text(render_report(plan), encoding="utf-8")
        staging.rename(output)

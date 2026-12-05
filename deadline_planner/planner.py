from .input import Workload


def make_plan(workload: Workload) -> dict:
    tasks = sorted(workload.tasks, key=lambda task: (task.deadline, task.id))
    remaining = {task.id: task.minutes for task in tasks}
    calendar = []
    next_task = 0

    for day in sorted(workload.days, key=lambda item: item.date):
        free = day.minutes
        allocations = []
        while free and next_task < len(tasks):
            task = tasks[next_task]
            if task.deadline < day.date:
                next_task += 1
                continue
            minutes = min(free, remaining[task.id])
            allocations.append({"task_id": task.id, "minutes": minutes})
            remaining[task.id] -= minutes
            free -= minutes
            if remaining[task.id] == 0:
                next_task += 1
        calendar.append({
            "date": day.date.isoformat(),
            "available_minutes": day.minutes,
            "free_minutes": free,
            "allocations": allocations,
        })

    results = []
    for task in tasks:
        missing = remaining[task.id]
        if not missing:
            status = "planned"
        elif task.deadline < workload.start_date:
            status = "already_overdue"
        else:
            status = "shortage"
        results.append({
            "id": task.id,
            "title": task.title,
            "deadline": task.deadline.isoformat(),
            "required_minutes": task.minutes,
            "planned_minutes": task.minutes - missing,
            "missing_minutes": missing,
            "status": status,
        })

    return {
        "start_date": workload.start_date.isoformat(),
        "totals": {
            "required_minutes": sum(task.minutes for task in tasks),
            "planned_minutes": sum(row["planned_minutes"] for row in results),
            "missing_minutes": sum(remaining.values()),
            "available_minutes": sum(day.minutes for day in workload.days),
            "free_minutes": sum(day["free_minutes"] for day in calendar),
        },
        "calendar": calendar,
        "tasks": results,
    }

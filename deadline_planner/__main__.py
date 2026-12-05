import argparse
import sys
from pathlib import Path

from .input import load_workload
from .planner import make_plan
from .report import write_plan


def main() -> int:
    parser = argparse.ArgumentParser(description="Составить учебный план до дедлайнов")
    parser.add_argument("--input", type=Path, required=True, help="входной JSON с задачами и временем")
    parser.add_argument("--output", type=Path, required=True, help="новый каталог для отчёта и JSON")
    args = parser.parse_args()

    try:
        plan = make_plan(load_workload(args.input))
        write_plan(plan, args.output)
    except (OSError, ValueError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 2

    total = plan["totals"]
    print(f"Запланировано {total['planned_minutes']} из {total['required_minutes']} мин.")
    print(f"Дефицит: {total['missing_minutes']} мин. Свободно: {total['free_minutes']} мин.")
    print(f"Результаты: {args.output / 'report.md'}, {args.output / 'plan.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

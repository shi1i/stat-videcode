"""Тонкий неинтерактивный CLI для отладки ядра (argparse, без фреймворков)."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Sequence

from core.domain.config import Config
from core.enums import ReportFormat, StageId, StageStatus
from core.errors import CoreError
from core.io.loaders import load_csv, load_any
from core.io.serialization import read_session, save_session
from core.pipeline.session import Session

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """Собирает парсер командной строки с четырьмя подкомандами.

    Returns:
        argparse.ArgumentParser: парсер с подкомандами ``run``/``rerun``/``report``/``state``.
    """
    parser = argparse.ArgumentParser(
        prog="core.cli",
        description=
        "Headless-ядро статистического анализа: неинтерактивный запуск стадий.",
    )
    parser.add_argument(
        "--log-level",
        default="WARNING",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="уровень логирования (пишется в stderr)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="прогнать стадии до указанной")
    run_parser.add_argument("--config",
                            required=True,
                            help="путь к JSON-конфигурации")
    run_parser.add_argument("--data",
                            required=True,
                            help="путь к CSV/JSON или JSON-массив")
    run_parser.add_argument("--column", default=None, help="имя колонки CSV")
    run_parser.add_argument("--until",
                            default=StageId.S11.value,
                            help="целевая стадия, напр. S4")
    run_parser.add_argument("--auto",
                            action="store_true",
                            help="включить auto-режим (без CP)")
    run_parser.add_argument("--session",
                            default=None,
                            help="куда сохранить сессию")
    run_parser.set_defaults(func=cmd_run)

    rerun_parser = sub.add_parser("rerun", help="переиграть стадию")
    rerun_parser.add_argument("--session",
                              required=True,
                              help="путь к сохранённой сессии")
    rerun_parser.add_argument("--stage",
                              required=True,
                              help="переигрываемая стадия, напр. S9")
    rerun_parser.add_argument("--params",
                              default=None,
                              help="JSON-объект параметров стадии")
    rerun_parser.add_argument(
        "--keep-downstream",
        action="store_true",
        help="переиспользовать downstream при совпадении input_hash",
    )
    rerun_parser.add_argument(
        "--out",
        default=None,
        help="куда сохранить сессию (по умолчанию — на месте)")
    rerun_parser.set_defaults(func=cmd_rerun)

    report_parser = sub.add_parser("report", help="экспортировать отчёт")
    report_parser.add_argument("--session",
                               required=True,
                               help="путь к сохранённой сессии")
    report_parser.add_argument("--out",
                               required=True,
                               help="путь файла отчёта")
    report_parser.add_argument("--fmt",
                               default="json",
                               choices=[fmt.value for fmt in ReportFormat],
                               help="формат отчёта")
    report_parser.set_defaults(func=cmd_report)

    state_parser = sub.add_parser("state", help="напечатать состояние сессии")
    state_parser.add_argument("--session",
                              required=True,
                              help="путь к сохранённой сессии")
    state_parser.set_defaults(func=cmd_state)

    return parser


def _parse_stage(raw: str) -> StageId:
    """Приводит строку к ``StageId``.

    Args:
        raw: строковый идентификатор стадии (``"S4"``).

    Returns:
        StageId: идентификатор стадии.

    Raises:
        ValueError: если стадия неизвестна.
    """
    try:
        return StageId(raw.strip().upper())
    except ValueError as exc:
        raise ValueError(
            f"неизвестная стадия {raw!r}; доступны: {[item.value for item in StageId]}"
        ) from exc


def _resolve_status_code(results: Sequence[Any]) -> int:
    """Определяет код возврата по результатам прогона.

    Args:
        results: результаты стадий.

    Returns:
        int: 0 — всё выполнено, 2 — есть ``AWAITING_INPUT``/``FAILED``.
    """
    for result in results:
        if result.status in (StageStatus.AWAITING_INPUT, StageStatus.FAILED):
            return 2
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    """Выполняет подкоманду ``run``.

    Args:
        args: разобранные аргументы.

    Returns:
        int: код возврата процесса.
    """
    config_path = Path(args.config)
    config = Config.from_json(config_path.read_text(encoding="utf-8"))
    if args.auto:
        config = config.model_copy(update={
            "automation":
            config.automation.model_copy(update={"enabled": True})
        })

    dataset = (load_csv(args.data, column=args.column, config=config)
               if args.column else load_any(args.data, config=config))

    session = Session(config)
    session.submit(StageId.S0, config.model_dump(mode="json"))
    session.submit(
        StageId.S1,
        {
            "data": list(dataset.values),
            "context": {
                "variable_type": "continuous"
            }
        },
    )

    target = _parse_stage(args.until)
    results = session.run_until(target)

    if args.session:
        save_session(session.get_state(), args.session)

    summary = {
        "until":
        target.value,
        "results": [{
            "stage": result.stage_id.value,
            "status": result.status.value,
            "errors": [error.code for error in result.errors]
        } for result in results],
        "selected":
        session.state.selected.value if session.state.selected else None,
        "session":
        str(args.session) if args.session else None,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return _resolve_status_code(results)


def cmd_rerun(args: argparse.Namespace) -> int:
    """Выполняет подкоманду ``rerun``.

    Args:
        args: разобранные аргументы.

    Returns:
        int: код возврата процесса.
    """
    state = read_session(args.session)
    session = Session(config=state.config, state=state)
    stage_id = _parse_stage(args.stage)

    params: dict[str, Any] | None = None
    if args.params:
        params = json.loads(args.params)
        if not isinstance(params, dict):
            raise ValueError("--params должен быть JSON-объектом")

    result = session.rerun(stage_id,
                           params,
                           keep_downstream_if_compatible=args.keep_downstream)
    save_session(session.get_state(), args.out or args.session)

    print(
        json.dumps(
            {
                "stage":
                result.stage_id.value,
                "status":
                result.status.value,
                "errors":
                [error.model_dump(mode="json") for error in result.errors],
                "session":
                str(args.out or args.session),
            },
            ensure_ascii=False,
            indent=2,
        ))
    return 0 if result.status is StageStatus.DONE else 2


def cmd_report(args: argparse.Namespace) -> int:
    """Выполняет подкоманду ``report``.

    Args:
        args: разобранные аргументы.

    Returns:
        int: код возврата процесса.
    """
    state = read_session(args.session)
    session = Session(config=state.config, state=state)
    target = session.export_report(args.out, args.fmt)
    print(str(target))
    return 0


def cmd_state(args: argparse.Namespace) -> int:
    """Выполняет подкоманду ``state``.

    Args:
        args: разобранные аргументы.

    Returns:
        int: код возврата процесса.
    """
    state = read_session(args.session)
    print(state.model_dump_json(indent=2))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Точка входа CLI.

    Args:
        argv: аргументы командной строки (``None`` — ``sys.argv[1:]``).

    Returns:
        int: код возврата процесса.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        stream=sys.stderr,
        format="%(levelname)s %(name)s: %(message)s",
    )
    try:
        return int(args.func(args))
    except CoreError as exc:
        logger.error("%s", exc.message)
        return 1
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        logger.error("%s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

import argparse
from typing import Sequence
"""
Команды: 
        run --config C --data D --until S4 [--auto] [--session S], 
        rerun --session S --stage S9 --params '{"alpha":0.01}' [--keep-downstream], 
        report --session S --out report.md [--fmt md], 
        state --session S.
"""


def build_parser() -> argparse.ArgumentParser:
    ...


def cmd_run(args: argparse.Namespace) -> int:
    ...


def cmd_rerun(args: argparse.Namespace) -> int:
    ...


def cmd_report(args: argparse.Namespace) -> int:
    ...


def cmd_state(args: argparse.Namespace) -> int:
    ...


def main(argv: Sequence[str] | None = None) -> int:
    """Точка входа; коды возврата вместо sys.exit в ядре, sys.exit только в __main__."""

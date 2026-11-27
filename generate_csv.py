"""Генерация CSV-файлов со случайными данными разных распределений."""

from __future__ import annotations

import argparse
import csv
import math
from collections.abc import Callable
from pathlib import Path

import numpy as np
from scipy import stats

DistributionGenerator = Callable[[int, np.random.Generator], np.ndarray]
DISTRIBUTIONS = (
    "poisson",
    "exponential",
    "binomial",
    "maxwell",
    "fisher",
    "chi_square",
    "gamma",
)


def positive_int(value: str) -> int:
    """Проверяет положительное целое значение."""
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("значение должно быть больше нуля")
    return number


def positive_float(value: str) -> float:
    """Проверяет положительное вещественное значение."""
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError(
            "значение должно быть конечным и больше нуля")
    return number


def nonnegative_int(value: str) -> int:
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError(
            "значение должно быть неотрицательным")
    return number


def probability(value: str) -> float:
    """Проверяет вероятность в диапазоне от 0 до 1."""
    number = float(value)
    if not 0 <= number <= 1:
        raise argparse.ArgumentTypeError(
            "вероятность должна быть в диапазоне [0, 1]")
    return number


def generate_poisson(size: int, rng: np.random.Generator,
                     mean: float) -> np.ndarray:
    return rng.poisson(lam=mean, size=size)


def generate_exponential(size: int, rng: np.random.Generator,
                         scale: float) -> np.ndarray:
    return rng.exponential(scale=scale, size=size)


def generate_binomial(
    size: int,
    rng: np.random.Generator,
    trials: int,
    probability_value: float,
) -> np.ndarray:
    return rng.binomial(n=trials, p=probability_value, size=size)


def generate_maxwell(size: int, rng: np.random.Generator,
                     scale: float) -> np.ndarray:
    return stats.maxwell.rvs(scale=scale, size=size, random_state=rng)


def generate_fisher(
    size: int,
    rng: np.random.Generator,
    numerator_df: int,
    denominator_df: int,
) -> np.ndarray:
    return rng.f(numerator_df, denominator_df, size=size)


def generate_chi_square(size: int, rng: np.random.Generator,
                        degrees_of_freedom: int) -> np.ndarray:
    return rng.chisquare(df=degrees_of_freedom, size=size)


def generate_gamma(
    size: int,
    rng: np.random.Generator,
    shape: float,
    scale: float,
) -> np.ndarray:
    return rng.gamma(shape=shape, scale=scale, size=size)


def build_generators(
        args: argparse.Namespace) -> dict[str, DistributionGenerator]:
    return {
        "poisson":
        lambda size, rng: generate_poisson(size, rng, args.poisson_mean),
        "exponential":
        lambda size, rng: generate_exponential(size, rng, args.
                                               exponential_scale),
        "binomial":
        lambda size, rng: generate_binomial(size, rng, args.binomial_trials,
                                            args.binomial_probability),
        "maxwell":
        lambda size, rng: generate_maxwell(size, rng, args.maxwell_scale),
        "fisher":
        lambda size, rng: generate_fisher(size, rng, args.fisher_numerator_df,
                                          args.fisher_denominator_df),
        "chi_square":
        lambda size, rng: generate_chi_square(size, rng, args.chi_square_df),
        "gamma":
        lambda size, rng: generate_gamma(size, rng, args.gamma_shape, args.
                                         gamma_scale),
    }


def write_csv(path: Path, values: np.ndarray) -> None:
    """Записывает значения в CSV с одной колонкой value."""
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("value", ))
        writer.writerows((value.item(), ) for value in values)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Генерирует CSV-файлы со случайными числовыми данными.")
    parser.add_argument(
        "--distribution",
        choices=("all", *DISTRIBUTIONS),
        default="all",
        help="Распределение для генерации или all (по умолчанию).",
    )
    parser.add_argument("--count",
                        type=positive_int,
                        default=1000,
                        help="Размер выборки.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("generated_data"),
        help="Каталог для CSV-файлов.",
    )
    parser.add_argument("--seed",
                        type=nonnegative_int,
                        default=None,
                        help="Seed генератора.")

    parser.add_argument("--poisson-mean", type=positive_float, default=4.0)
    parser.add_argument("--exponential-scale",
                        type=positive_float,
                        default=2.0)
    parser.add_argument("--binomial-trials", type=positive_int, default=20)
    parser.add_argument("--binomial-probability",
                        type=probability,
                        default=0.5)
    parser.add_argument("--maxwell-scale", type=positive_float, default=1.0)
    parser.add_argument("--fisher-numerator-df", type=positive_int, default=5)
    parser.add_argument("--fisher-denominator-df",
                        type=positive_int,
                        default=10)
    parser.add_argument("--chi-square-df", type=positive_int, default=5)
    parser.add_argument("--gamma-shape", type=positive_float, default=2.0)
    parser.add_argument("--gamma-scale", type=positive_float, default=2.0)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    selected = DISTRIBUTIONS if args.distribution == "all" else (
        args.distribution, )
    generators = build_generators(args)
    rng = np.random.default_rng(args.seed)

    for distribution in selected:
        values = generators[distribution](args.count, rng)
        path = args.output_dir / f"{distribution}.csv"
        write_csv(path, values)
        print(f"Создан файл: {path} ({args.count} значений)")


if __name__ == "__main__":
    """
    python generate_csv.py --help                                                           # СПРАВКА
    python generate_csv.py --output-dir generated                                           # СОЗДАТЬ ВСЕ РАСПРЕДЕЛЕНИЯ ПО 1,000 ЗНАЧЕНИЙ В ПАПКУ generated
    python generate_csv.py --distribution poisson --count 500 --poisson-mean 3 --seed 42    # Выбранное распределение (Пуассона)
    """
    main()

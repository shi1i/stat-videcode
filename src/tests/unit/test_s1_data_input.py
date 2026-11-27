"""S1: загрузчики данных и валидаторы."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from core.domain.config import Config
from core.domain.dataset import DataContext, Dataset
from core.enums import VariableType
from core.io.loaders import load_any, load_csv, load_json, load_list, load_ndarray, parse_values
from core.io.validators import validate_context, validate_dataset


def test_load_list_counts_missing_values() -> None:
    """Пропуски отбрасываются, их число сохраняется в Dataset."""
    dataset = load_list([1.0, float("nan"), 2.0, None, 3.0])

    assert dataset.values == [1.0, 2.0, 3.0]
    assert dataset.missing_count == 2


def test_parse_values_drops_nan_and_keeps_strings() -> None:
    """parse_values понимает строки и отбрасывает пропуски."""
    assert parse_values(["1", "2.5", "nan", None, ""]) == [1.0, 2.5]


def test_load_ndarray_flattens_and_filters() -> None:
    """ndarray приводится к одномерному и очищается от NaN."""
    dataset = load_ndarray(np.array([[1.0, 2.0], [np.nan, 4.0]]))

    assert dataset.values == [1.0, 2.0, 4.0]
    assert dataset.missing_count == 1


def test_load_csv_by_name_and_index(tmp_path: Path) -> None:
    """Колонка CSV выбирается и по имени, и по индексу."""
    path = tmp_path / "data.csv"
    path.write_text("value,other\n1,10\n2,20\n3,\n", encoding="utf-8")

    by_name = load_csv(path, column="value")
    by_index = load_csv(path, column=0)

    assert by_name.values == [1.0, 2.0, 3.0]
    assert by_index.values == [1.0, 2.0, 3.0]
    assert by_name.source.value == "csv"


def test_load_csv_missing_column_raises(tmp_path: Path) -> None:
    """Отсутствующая колонка — понятная ошибка."""
    path = tmp_path / "data.csv"
    path.write_text("value\n1\n2\n", encoding="utf-8")

    with pytest.raises(ValueError):
        load_csv(path, column="absent")


def test_load_json_with_key_and_auto_key(tmp_path: Path) -> None:
    """JSON читается по явному ключу и по автоопределению."""
    path = tmp_path / "data.json"
    path.write_text('{"values": [1, 2, 3], "meta": {"a": 1}}',
                    encoding="utf-8")

    assert load_json(path, key="values").values == [1.0, 2.0, 3.0]
    assert load_json(path).values == [1.0, 2.0, 3.0]


def test_load_any_dispatches_by_source_type(tmp_path: Path) -> None:
    """load_any различает список, ndarray и путь."""
    csv_path = tmp_path / "d.csv"
    csv_path.write_text("x\n5\n6\n", encoding="utf-8")

    assert load_any([1, 2, 3]).values == [1.0, 2.0, 3.0]
    assert load_any(np.array([4.0, 5.0])).values == [4.0, 5.0]
    assert load_any(csv_path).values == [5.0, 6.0]


def test_validate_dataset_reports_small_sample() -> None:
    """Малое n даёт ошибку sample_too_small."""
    dataset = Dataset.from_values([1.0, 2.0, 3.0])

    errors = validate_dataset(dataset, None, Config())

    assert any(error.code == "sample_too_small" for error in errors)


def test_validate_dataset_reports_missing_and_outliers() -> None:
    """Пропуски и выбросы попадают в структурированные ошибки."""
    values = [float(item) for item in range(1, 40)] + [500.0]
    dataset = Dataset.from_values(values, missing_count=2)
    config = Config.model_validate({
        "computation": {
            "outlier_z": 2.0
        },
        "yastremsky_theta": 0.5
    })

    errors = validate_dataset(dataset, None, config)
    codes = {error.code for error in errors}

    assert "missing_values" in codes
    assert "outliers_detected" in codes


def test_validate_dataset_rejects_fractional_discrete_values() -> None:
    """Для дискретной величины дробные значения — ошибка."""
    dataset = Dataset.from_values([1.0, 2.5, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0])
    context = DataContext(variable_type=VariableType.DISCRETE,
                          integer_only=True)

    errors = validate_dataset(dataset, context, Config())

    assert any(error.code == "discrete_violation" for error in errors)


def test_data_context_rejects_inverted_bounds_in_constructor() -> None:
    """DataContext сам ловит lower >= upper на этапе pydantic."""
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        DataContext(lower_bound=5.0, upper_bound=1.0)


def test_validate_context_rejects_semantic_violations() -> None:
    """validate_context ловит то, что pydantic пропускает: отрицательная нижняя граница."""
    context = DataContext(
        variable_type=VariableType.DISCRETE,
        lower_bound=-1.0,
        upper_bound=10.0,
    )

    errors = validate_context(context)

    assert errors, "ожидалась ошибка про отрицательную границу"
    assert any(error.field == "lower_bound" for error in errors)


def test_validate_context_accepts_valid() -> None:
    """Корректный непрерывный контекст проходит без ошибок."""
    context = DataContext(
        lower_bound=0.0,
        upper_bound=10.0,
        variable_type=VariableType.CONTINUOUS,
    )

    assert validate_context(context) == []

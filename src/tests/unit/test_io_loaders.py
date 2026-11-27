"""Загрузчики ввода-вывода: CSV, JSON, диспетчеризация, parse_values."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from core.io.loaders import load_any, load_csv, load_json, load_list, load_ndarray, parse_values


def test_load_csv_by_index(tmp_path: Path) -> None:
    """Колонка выбирается по индексу."""
    path = tmp_path / "data.csv"
    path.write_text("a,b\n1,9\n2,8\n3,7\n", encoding="utf-8")

    dataset = load_csv(path, column=1)

    assert dataset.values == [9.0, 8.0, 7.0]


def test_load_csv_auto_numeric_column(tmp_path: Path) -> None:
    """Без указания колонки берётся первая числовая."""
    path = tmp_path / "data.csv"
    path.write_text("name,value\nx,1\ny,2\nz,3\n", encoding="utf-8")

    dataset = load_csv(path)

    assert dataset.values == [1.0, 2.0, 3.0]


def test_load_csv_missing_file_raises(tmp_path: Path) -> None:
    """Отсутствующий файл — FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        load_csv(tmp_path / "absent.csv")


def test_load_json_without_key_detects_values(tmp_path: Path) -> None:
    """Без ключа список берётся из ``values``."""
    path = tmp_path / "data.json"
    path.write_text(json.dumps({
        "values": [3, 4, 5],
        "meta": {
            "x": 1
        }
    }),
                    encoding="utf-8")

    assert load_json(path).values == [3.0, 4.0, 5.0]


def test_load_json_with_key(tmp_path: Path) -> None:
    """Явный ключ имеет приоритет."""
    path = tmp_path / "data.json"
    path.write_text(json.dumps({"a": [1, 2], "b": [7, 8]}), encoding="utf-8")

    assert load_json(path, key="b").values == [7.0, 8.0]


def test_load_json_unknown_key_raises(tmp_path: Path) -> None:
    """Неизвестный ключ — ValueError."""
    path = tmp_path / "data.json"
    path.write_text(json.dumps({"a": [1, 2]}), encoding="utf-8")

    with pytest.raises(ValueError):
        load_json(path, key="absent")


def test_load_any_dispatch_list_and_ndarray() -> None:
    """load_any различает список и ndarray."""
    assert load_any([1, 2, 3]).values == [1.0, 2.0, 3.0]
    assert load_any(np.array([1.5, 2.5])).values == [1.5, 2.5]


def test_load_any_dispatch_json_path(tmp_path: Path) -> None:
    """load_any читает JSON по расширению."""
    path = tmp_path / "data.json"
    path.write_text(json.dumps([5, 6, 7]), encoding="utf-8")

    assert load_any(path).values == [5.0, 6.0, 7.0]


def test_load_any_unsupported_type_raises() -> None:
    """Неподдерживаемый тип источника — ValueError."""
    with pytest.raises(ValueError):
        load_any({"values": [1, 2]})


def test_parse_values_handles_strings_and_commas() -> None:
    """Запятая как десятичный разделитель поддерживается."""
    assert parse_values(["1,5", "2", None]) == [1.5, 2.0]


def test_load_list_and_ndarray_agree() -> None:
    """Список и массив дают одинаковые значения."""
    values = [1.0, 2.0, 3.0]

    assert load_list(values).values == load_ndarray(np.array(values)).values

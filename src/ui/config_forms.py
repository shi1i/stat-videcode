"""Декларации начальных слайдов-форм пользовательского конфига.

Только данные: какие контролы показать, какие ключи ``Config`` они
заполняют и какие ограничения проверять до отправки в ``Config``.
Виджеты строит ``ui.widgets.ConfigFormView``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from core.enums import BinningRule

ControlKind = Literal[
    "text",
    "int",
    "float",
    "bool",
    "choice",
    "floats",
    "optional_int",
    "optional_float",
]

BINNING_OPTIONS: tuple[str, ...] = tuple(rule.value for rule in BinningRule)
LOG_LEVELS: tuple[str, ...] = ("DEBUG", "INFO", "WARNING", "ERROR")


@dataclass(frozen=True)
class FormControl:
    """Один контрол формы, привязанный к ключу ``Config``."""

    key: str
    label: str
    kind: ControlKind
    options: tuple[str, ...] = ()
    minimum: float | None = None
    maximum: float | None = None
    min_exclusive: bool = False
    max_exclusive: bool = False
    max_length: int | None = None
    hint: str = ""
    show_if: tuple[str, tuple[str, ...]] | None = None

    def __post_init__(self) -> None:
        if not self.key:
            raise ValueError("FormControl.key не может быть пустым")
        if self.kind == "choice" and not self.options:
            raise ValueError(f"{self.key}: для choice нужны options")
        if self.kind == "floats" and self.options:
            raise ValueError(f"{self.key}: floats не использует options")


@dataclass(frozen=True)
class ConfigFormSpec:
    """Слайд-форма: заголовок, подсказка и набор контролов."""

    slide_id: str
    title: str
    hint: str
    controls: tuple[FormControl, ...]
    show_preview: bool = False

    def __post_init__(self) -> None:
        if not self.slide_id:
            raise ValueError("ConfigFormSpec.slide_id не может быть пустым")
        keys = [control.key for control in self.controls]
        if len(set(keys)) != len(keys):
            raise ValueError(f"{self.slide_id}: повторяющиеся ключи {keys}")


CONFIG_FORMS: tuple[ConfigFormSpec, ...] = (
    ConfigFormSpec(
        slide_id="config_1",
        title="Настройка сессии",
        hint="Шаг 1 из 3. Общие параметры исследования.",
        controls=(
            FormControl(
                key="title",
                label="Название исследования",
                kind="text",
                max_length=200,
            ),
            FormControl(
                key="seed",
                label="Seed (воспроизводимость)",
                kind="int",
                minimum=0,
                maximum=2**32 - 1,
            ),
            FormControl(
                key="strict_input",
                label="Запрещать неизвестные поля во входе CP",
                kind="bool",
            ),
            FormControl(
                key="yastremsky_theta",
                label="θ Ястремского по умолчанию",
                kind="float",
                minimum=0,
                min_exclusive=True,
            ),
        ),
    ),
    ConfigFormSpec(
        slide_id="config_2",
        title="Настройка расчётов",
        hint="Шаг 2 из 3. Биннинг, пороги и критерии по умолчанию.",
        controls=(
            FormControl(
                key="computation.binning_rule",
                label="Правило разбиения",
                kind="choice",
                options=BINNING_OPTIONS,
            ),
            FormControl(
                key="computation.manual_bin_edges",
                label="Границы интервалов",
                kind="floats",
                hint="Через запятую, минимум 2 значения, строго возрастают.",
                show_if=("computation.binning_rule", ("manual", )),
            ),
            FormControl(
                key="computation.max_bins",
                label="Максимум интервалов",
                kind="int",
                minimum=2,
                maximum=200,
            ),
            FormControl(
                key="computation.min_expected",
                label="Порог редких интервалов (n·p)",
                kind="float",
                minimum=0,
                min_exclusive=True,
            ),
            FormControl(
                key="computation.alpha",
                label="Уровень значимости α",
                kind="float",
                minimum=0,
                maximum=1,
                min_exclusive=True,
                max_exclusive=True,
            ),
            FormControl(
                key="computation.ks_lilliefors",
                label="Поправка Лиллиефорса для KS",
                kind="bool",
            ),
            FormControl(
                key="computation.ks_min_n",
                label="Минимальный объём выборки для KS",
                kind="int",
                minimum=5,
            ),
            FormControl(
                key="computation.min_bins_for_chi2",
                label="Минимум интервалов для χ²",
                kind="int",
                minimum=2,
            ),
            FormControl(
                key="computation.min_sample_size",
                label="Минимум наблюдений для анализа",
                kind="int",
                minimum=2,
            ),
            FormControl(
                key="computation.outlier_z",
                label="Порог |z| для выбросов",
                kind="optional_float",
                minimum=0,
                min_exclusive=True,
            ),
            FormControl(
                key="computation.binomial_n",
                label="Фиксированное n биномиального закона",
                kind="optional_int",
                minimum=1,
            ),
        ),
    ),
    ConfigFormSpec(
        slide_id="config_3",
        title="Автоматизация и вывод",
        hint="Шаг 3 из 3. Проверьте JSON и инициализируйте сессию.",
        show_preview=True,
        controls=(
            FormControl(
                key="automation.enabled",
                label="Автоматический проход стадий",
                kind="bool",
            ),
            FormControl(
                key="automation.stop_on_error",
                label="Останавливать прогон при FAILED",
                kind="bool",
            ),
            FormControl(
                key="automation.max_stage_retries",
                label="Повторов упавшей стадии",
                kind="int",
                minimum=0,
                maximum=5,
            ),
            FormControl(
                key="control_points.required",
                label="Контрольные точки обязательны",
                kind="bool",
            ),
            FormControl(
                key="control_points.allow_skip",
                label="Разрешать пропуск CP",
                kind="bool",
            ),
            FormControl(
                key="control_points.preview_artifacts",
                label="Показывать preview_artifacts",
                kind="bool",
            ),
            FormControl(
                key="visualization.enabled",
                label="Визуализация в UI",
                kind="bool",
            ),
            FormControl(
                key="visualization.show_residuals",
                label="Показывать остатки",
                kind="bool",
            ),
            FormControl(
                key="visualization.figure_dpi",
                label="DPI рисунков",
                kind="int",
                minimum=50,
                maximum=600,
            ),
            FormControl(
                key="visualization.max_plot_points",
                label="Лимит точек на график",
                kind="int",
                minimum=50,
                maximum=100_000,
            ),
            FormControl(
                key="logging.level",
                label="Уровень логирования",
                kind="choice",
                options=LOG_LEVELS,
            ),
            FormControl(
                key="logging.propagate",
                label="Пробрасывать записи в root-логгер",
                kind="bool",
            ),
        ),
    ),
)

CONFIG_FORMS_BY_ID: dict[str, ConfigFormSpec] = {
    form.slide_id: form
    for form in CONFIG_FORMS
}


__all__ = [
    "BINNING_OPTIONS",
    "CONFIG_FORMS",
    "CONFIG_FORMS_BY_ID",
    "ConfigFormSpec",
    "ControlKind",
    "FormControl",
    "LOG_LEVELS",
]

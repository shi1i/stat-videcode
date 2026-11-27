"""Перечисления ядра: стадии, критерии, законы распределения, статусы, режимы.

Все перечисления наследуют ``StrEnum`` (подкласс ``str``), поэтому
``model_dump_json`` даёт читаемые строки (``"S0"``, ``"pearson"``), а не числа.
Модуль не зависит ни от одного другого модуля ядра.
"""

from __future__ import annotations

from enum import StrEnum

_STAGE_SLUGS: dict[str, str] = {
    "S0": "config", "S1": "data_input", "S2": "variation_series",
    "S3": "edf_histogram", "S4": "hypothesis", "S5": "parameter_estimation",
    "S6": "theoretical_cdf", "S7": "theoretical_probs", "S8": "theoretical_freqs",
    "S9": "goodness_of_fit", "S10": "comparison", "S11": "report",
}
_STAGE_TITLES: dict[str, str] = {
    "S0": "Конфигурация", "S1": "Ввод данных и контекст", "S2": "Вариационный ряд",
    "S3": "ЭФР и гистограмма", "S4": "Гипотеза о законе",
    "S5": "Оценка параметров", "S6": "Теоретическая CDF",
    "S7": "Теоретические вероятности", "S8": "Теоретические частоты",
    "S9": "Критерии согласия", "S10": "Сравнение законов", "S11": "Отчёт",
}
_STAGE_CP: dict[str, str | None] = {
    "S0": "CP1", "S1": "CP2", "S2": None, "S3": "CP3", "S4": "CP4",
    "S5": "CP5", "S6": None, "S7": None, "S8": None, "S9": "CP5",
    "S10": "CP6", "S11": "CP6",
}


class StageId(StrEnum):
    """Идентификаторы стадий конвейера (значения ``"S0"``…``"S11"``)."""

    S0 = "S0"
    S1 = "S1"
    S2 = "S2"
    S3 = "S3"
    S4 = "S4"
    S5 = "S5"
    S6 = "S6"
    S7 = "S7"
    S8 = "S8"
    S9 = "S9"
    S10 = "S10"
    S11 = "S11"

    @property
    def order(self) -> int:
        """Порядковый номер стадии.

        Returns:
            int: номер стадии, 0…11.
        """
        return int(self.value[1:])

    @property
    def slug(self) -> str:
        """Машиночитаемое имя стадии.

        Returns:
            str: ``"config"``, ``"data_input"``, …
        """
        return _STAGE_SLUGS[self.value]

    @property
    def title(self) -> str:
        """Человекочитаемое название стадии.

        Returns:
            str: название для отчёта и UI.
        """
        return _STAGE_TITLES[self.value]

    @property
    def control_point(self) -> str | None:
        """Идентификатор контрольной точки стадии.

        Returns:
            str | None: ``"CP1"``…``"CP6"`` либо ``None``, если CP у стадии нет.
        """
        return _STAGE_CP[self.value]


class CriterionId(StrEnum):
    """Критерии согласия (фиксированный перечень из четырёх)."""

    PEARSON = "pearson"
    KOLMOGOROV = "kolmogorov"
    ROMANOVSKY = "romanovsky"
    YASTREMSKY = "yastremsky"

    @property
    def title(self) -> str:
        """Название критерия для отчёта.

        Returns:
            str: ``"Пирсона"``, ``"Колмогорова"``, …
        """
        return {
            "pearson": "Пирсона",
            "kolmogorov": "Колмогорова",
            "romanovsky": "Романовского",
            "yastremsky": "Ястремского",
        }[self.value]

    @property
    def uses_chi2(self) -> bool:
        """Признак того, что критерий строится на χ²-статистике.

        Returns:
            bool: ``True`` для ``pearson``/``romanovsky``/``yastremsky``, ``False`` для KS.
        """
        return self is not CriterionId.KOLMOGOROV


class DistributionId(StrEnum):
    """Фиксированный перечень восьми законов распределения."""

    POISSON = "poisson"
    BINOMIAL = "binomial"
    NORMAL = "normal"
    EXPONENTIAL = "exponential"
    MAXWELL = "maxwell"
    FISHER = "fisher"
    CHI2 = "chi2"
    GAMMA = "gamma"


class DistributionKind(StrEnum):
    """Тип закона распределения."""

    CONTINUOUS = "continuous"
    DISCRETE = "discrete"


class StageStatus(StrEnum):
    """Статус стадии в сессии."""

    PENDING = "pending"
    READY = "ready"
    AWAITING_INPUT = "awaiting_input"
    DONE = "done"
    FAILED = "failed"
    STALE = "stale"


class Decision(StrEnum):
    """Решение по критерию согласия."""

    ACCEPT = "accept"
    REJECT = "reject"
    NOT_APPLICABLE = "not_applicable"


class BinningRule(StrEnum):
    """Правило разбиения на интервалы."""

    STURGES = "sturges"
    SCOTT = "scott"
    FD = "fd"
    MANUAL = "manual"
    UNIQUE = "unique"


class TailMerging(StrEnum):
    """Правило объединения редких интервалов."""

    TO_NEIGHBOUR = "to_neighbour"
    BOTH_TAILS = "both_tails"
    NONE = "none"


class SelectionRule(StrEnum):
    """Правило выбора лучшего закона в S10 (расширение контракта §3)."""

    MAX_PVALUE = "max_pvalue"
    MIN_STATISTIC = "min_statistic"
    MANUAL = "manual"

    @property
    def title(self) -> str:
        """Название правила выбора.

        Returns:
            str: текст для отчёта и UI.
        """
        return {
            "max_pvalue": "максимум p-value",
            "min_statistic": "минимум статистики",
            "manual": "ручной выбор",
        }[self.value]


class VariableType(StrEnum):
    """Тип исследуемой величины."""

    CONTINUOUS = "continuous"
    DISCRETE = "discrete"


class DatasetSource(StrEnum):
    """Источник данных."""

    CSV = "csv"
    JSON = "json"
    LIST = "list"
    NDARRAY = "ndarray"
    MANUAL = "manual"


class FieldType(StrEnum):
    """Тип поля контрольной точки для генерации формы и JSON Schema."""

    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    ENUM = "enum"
    MULTI_ENUM = "multi_enum"
    ARRAY = "array"
    OBJECT = "object"
    JSON = "json"


class ArtifactKind(StrEnum):
    """Вид артефакта для UI."""

    TABLE = "table"
    PLOT = "plot"
    JSON = "json"
    TEXT = "text"
    FILE = "file"


class ReportFormat(StrEnum):
    """Формат экспорта отчёта."""

    JSON = "json"
    MD = "md"


__all__ = [
    "ArtifactKind",
    "BinningRule",
    "CriterionId",
    "DatasetSource",
    "Decision",
    "DistributionId",
    "DistributionKind",
    "FieldType",
    "ReportFormat",
    "SelectionRule",
    "StageId",
    "StageStatus",
    "TailMerging",
    "VariableType",
]
"""Критерии согласия: настройки, результат по одному закону, таблица сравнения."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.enums import CriterionId, Decision, DistributionId, SelectionRule, TailMerging


class CriteriaSettings(BaseModel):
    """Настройки критериев (CP5): перечень, α, пороги объединения, θ."""

    model_config = ConfigDict(extra="forbid")

    criteria: list[CriterionId] = Field(
        default_factory=lambda: [CriterionId.PEARSON, CriterionId.KOLMOGOROV],
        description="Запрошенные критерии согласия.",
    )
    alpha: float = Field(default=0.05,
                         gt=0,
                         lt=1,
                         description="Уровень значимости α.")
    min_expected: int = Field(
        default=5,
        ge=1,
        description=
        "Порог объединения редких интервалов (n·p >= min_expected).",
    )
    yastremsky_theta: float = Field(default=0.5,
                                    gt=0,
                                    description="θ критерия Ястремского.")
    max_bins: int = Field(default=30,
                          ge=2,
                          le=200,
                          description="Верхняя граница числа интервалов.")
    merge_rule: TailMerging = Field(
        default=TailMerging.TO_NEIGHBOUR,
        description="Правило объединения редких интервалов.",
    )

    @field_validator("criteria")
    @classmethod
    def _check_criteria(cls, value: list[CriterionId]) -> list[CriterionId]:
        """Проверяет, что перечень критериев непуст и без дубликатов.

        Args:
            value: список критериев.

        Returns:
            list[CriterionId]: исходный список.

        Raises:
            ValueError: при пустом списке или дубликатах.
        """
        if not value:
            raise ValueError("criteria не может быть пустым")
        if len(set(value)) != len(value):
            raise ValueError("criteria содержит дубликаты")
        return value

    @property
    def chi2_criteria(self) -> tuple[CriterionId, ...]:
        """Критерии, использующие χ²-статистику.

        Returns:
            tuple[CriterionId, ...]: подмножество ``criteria`` без KS.
        """
        return tuple(c for c in self.criteria if c.uses_chi2)


class CriteriaResult(BaseModel):
    """Результат одного критерия для одного закона распределения."""

    model_config = ConfigDict(extra="forbid")

    criterion: CriterionId = Field(description="Применённый критерий.")
    distribution: DistributionId | None = Field(
        default=None,
        description="Проверяемый закон распределения.",
    )
    statistic: float | None = Field(default=None,
                                    ge=0,
                                    description="Статистика критерия.")
    p_value: float | None = Field(
        default=None,
        ge=0,
        le=1,
        description="Достигнутый уровень значимости.")
    dof: int | None = Field(default=None,
                            ge=0,
                            description="Число степеней свободы.")
    decision: Decision = Field(default=Decision.ACCEPT,
                               description="Решение по критерию.")
    applicable: bool = Field(default=True,
                             description="Применим ли критерий к этим данным.")
    alpha: float | None = Field(
        default=None,
        gt=0,
        lt=1,
        description="α, при котором принималось решение.")
    reason: str | None = Field(
        default=None,
        description="Причина неприменимости (для applicable=False).",
    )
    warnings: list[str] = Field(default_factory=list,
                                description="Предупреждения критерия.")


class ComparisonRow(BaseModel):
    """Строка таблицы сравнения: агрегированные результаты по одному закону."""

    model_config = ConfigDict(extra="forbid")

    distribution: DistributionId = Field(description="Закон распределения.")
    results: list[CriteriaResult] = Field(
        default_factory=list,
        description="Результаты всех применённых критериев.",
    )
    applicable: bool = Field(
        default=True,
        description="Применим ли закон к данным хотя бы одним критерием.")
    best_p_value: float | None = Field(
        default=None,
        ge=0,
        le=1,
        description="Максимум p-value среди применимых критериев.",
    )
    min_statistic: float | None = Field(
        default=None,
        ge=0,
        description="Минимум статистики среди применимых критериев.",
    )
    decision: Decision = Field(default=Decision.ACCEPT,
                               description="Итоговое решение по строке.")
    rank: int | None = Field(default=None,
                             ge=1,
                             description="Место в ранжировании (1 — лучший).")
    warnings: list[str] = Field(default_factory=list,
                                description="Предупреждения строки.")


class ComparisonTable(BaseModel):
    """Таблица сравнения законов, правило выбора и победитель (CP6)."""

    model_config = ConfigDict(extra="forbid")

    rows: list[ComparisonRow] = Field(
        default_factory=list, description="Строки сравнения по законам.")
    rule: SelectionRule = Field(
        default=SelectionRule.MAX_PVALUE,
        description="Правило выбора лучшего закона.",
    )
    best: DistributionId | None = Field(default=None,
                                        description="Выбранный лучший закон.")
    alpha: float = Field(default=0.05,
                         gt=0,
                         lt=1,
                         description="α, при котором строилась таблица.")
    rationale: str = Field(
        default="", description="Обоснование выбора (текст для отчёта).")
    warnings: list[str] = Field(default_factory=list,
                                description="Предупреждения таблицы.")

    @property
    def applicable_rows(self) -> list[ComparisonRow]:
        """Строки, применимые хотя бы к одному критерию.

        Returns:
            list[ComparisonRow]: подмножество ``rows`` с ``applicable=True``.
        """
        return [row for row in self.rows if row.applicable]

    @property
    def distributions(self) -> list[DistributionId]:
        """Законы, представленные в таблице.

        Returns:
            list[DistributionId]: идентификаторы законов в порядке строк.
        """
        return [row.distribution for row in self.rows]


__all__ = [
    "ComparisonRow",
    "ComparisonTable",
    "CriteriaResult",
    "CriteriaSettings",
    "SelectionRule",
]

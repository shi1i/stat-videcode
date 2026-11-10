"""Гипотеза о законе распределения (S4, CP4): кандидаты и результат отбора."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from core.enums import DistributionId, DistributionKind


class HypothesisCandidate(BaseModel):
    """Кандидат-закон с оценкой эвристик и причинами включения/исключения."""

    model_config = ConfigDict(extra="forbid")

    distribution: DistributionId = Field(description="Идентификатор закона.")
    name: str = Field(default="", description="Человекочитаемое имя закона.")
    kind: DistributionKind = Field(
        default=DistributionKind.CONTINUOUS,
        description="Тип закона (дискретный/непрерывный).",
    )
    included: bool = Field(
        default=True, description="Включён ли кандидат в дальнейший анализ.")
    score: float = Field(default=0.0,
                         description="Балл эвристики (больше — лучше).")
    reasons: list[str] = Field(
        default_factory=list,
        description="Почему кандидат включён или исключён.")
    warnings: list[str] = Field(
        default_factory=list,
        description="Статические предупреждения по закону.")


class HypothesisSelection(BaseModel):
    """Итог S4: все кандидаты, отобранные законы, способ отбора."""

    model_config = ConfigDict(extra="forbid")

    candidates: list[HypothesisCandidate] = Field(
        default_factory=list,
        description="Все рассмотренные кандидаты.",
    )
    selected: list[DistributionId] = Field(
        default_factory=list,
        description="Законы, отобранные для оценки параметров.",
    )
    mode: Literal["auto", "manual", "hybrid"] = Field(
        default="auto",
        description="Способ отбора: авто, вручную или смешанный.",
    )
    notes: str = Field(default="",
                       description="Комментарий к отбору для отчёта.")

    @field_validator("selected")
    @classmethod
    def _check_unique(cls,
                      value: list[DistributionId]) -> list[DistributionId]:
        """Проверяет отсутствие дубликатов в отобранных законах.

        Args:
            value: список законов.

        Returns:
            list[DistributionId]: исходный список.

        Raises:
            ValueError: при дубликатах.
        """
        if len(set(value)) != len(value):
            raise ValueError("selected содержит дубликаты")
        return value

    @model_validator(mode="after")
    def _check_subset(self) -> "HypothesisSelection":
        """Проверяет, что отобранные законы присутствуют среди кандидатов.

        Returns:
            HypothesisSelection: та же модель, если инварианты выполнены.

        Raises:
            ValueError: если отобран закон, отсутствующий в ``candidates``.
        """
        known = {candidate.distribution for candidate in self.candidates}
        unknown = set(self.selected) - known
        if self.candidates and unknown:
            raise ValueError(
                f"selected содержит законы вне candidates: {sorted(unknown)}")
        return self

    @property
    def selected_candidates(self) -> list[HypothesisCandidate]:
        """Кандидаты, отобранные для дальнейшего анализа.

        Returns:
            list[HypothesisCandidate]: кандидаты, чей закон входит в ``selected``.
        """
        return [
            candidate for candidate in self.candidates
            if candidate.distribution in set(self.selected)
        ]


__all__ = ["HypothesisCandidate", "HypothesisSelection"]

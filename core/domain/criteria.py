from pydantic import BaseModel


class CriteriaSettings(BaseModel):
    """Критерии, α, min_expected, θ, max_bins, правило объединения."""


class CriteriaResult(BaseModel):
    """statistic, p_value, dof, decision, applicable, warnings — один критерий для одного закона."""


class ComparisonRow(BaseModel):
    """Строка таблицы сравнения по одному закону."""


class ComparisonTable(BaseModel):
    """Таблица сравнения + правило выбора + победитель."""

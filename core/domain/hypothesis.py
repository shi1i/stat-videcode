from pydantic import BaseModel


class HypothesisCandidate(BaseModel):
    """Кандидат-закон с оценкой эвристик и причинами включения/исключения."""


class HypothesisSelection(BaseModel):
    """Итог S4: все кандидаты, отобранные, способ отбора (auto/manual/hybrid)."""

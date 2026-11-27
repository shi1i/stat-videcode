"""Черновик пользовательского конфига: плоские ключи формы -> JSON Config.

Модуль не знает про Tk: только pydantic-модель ``Config`` и вложенный dict.
Значения по умолчанию берутся из самой модели, поэтому форма не дублирует
дефолты и ограничения ``core/domain/config.py``.
"""

from __future__ import annotations

import copy
from typing import Any

from pydantic import ValidationError

from core.domain.config import Config


def _defaults() -> dict[str, Any]:
    """JSON-совместимый снимок дефолтного Config.

    ``computation.yastremsky_theta`` сбрасывается в ``None``: по контракту
    модели он наследуется от верхнеуровневого ``yastremsky_theta``. Если
    оставить там значение из ``Config()``, изменение верхнего поля в форме
    не будет иметь эффекта.
    """
    data = Config().model_dump(mode="json")
    computation = data.get("computation")
    if isinstance(computation, dict):
        computation["yastremsky_theta"] = None
    return data


class ConfigDraft:
    """Вложенный черновик конфига с доступом по точечным ключам.

    Пример:
        draft = ConfigDraft()
        draft.set("computation.alpha", 0.01)
        raw_json = draft.to_json()
    """

    def __init__(self) -> None:
        self._data: dict[str, Any] = _defaults()

    def reset(self) -> None:
        """Возвращает все значения к дефолтам ``Config()``."""
        self._data = _defaults()

    def as_dict(self) -> dict[str, Any]:
        """Копия черновика (без внешних ссылок на внутренний dict)."""
        return copy.deepcopy(self._data)

    def get(self, path: str) -> Any:
        """Читает значение по ключу ``"section.field"``."""
        node: Any = self._data
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                return None
            node = node[part]
        return node

    def set(self, path: str, value: Any) -> None:
        """Записывает значение по ключу ``"section.field"``."""
        parts = path.split(".")
        node = self._data
        for part in parts[:-1]:
            child = node.get(part)
            if not isinstance(child, dict):
                child = {}
                node[part] = child
            node = child
        node[parts[-1]] = value

    def to_config(self) -> Config:
        """Собирает и валидирует итоговую модель.

        Raises:
            ValidationError: если черновик нарушает инварианты ``Config``.
        """
        return Config.model_validate(self._data)

    def to_json(self) -> str:
        """Сериализует валидный конфиг ровно так, как его ждёт worker.

        Raises:
            ValidationError: если черновик невалиден.
        """
        return self.to_config().to_json()

    def errors_by_key(self) -> dict[str, str]:
        """Ошибки pydantic в виде ``{"computation.alpha": "..."}``.

        Ошибки ``model_validator`` с локацией секции привязываются к
        конкретному полю, чтобы UI мог подсветить нужный контрол.
        """
        try:
            self.to_config()
        except ValidationError as exc:
            errors: dict[str, str] = {}
            for error in exc.errors():
                location = tuple(error.get("loc", ()))
                key = ".".join(str(part) for part in location) or "__root__"
                message = str(error.get("msg", "некорректное значение"))
                if key == "computation":
                    lowered = message.lower()
                    if "manual_bin_edges" in lowered:
                        key = "computation.manual_bin_edges"
                    elif "max_bins" in lowered:
                        key = "computation.max_bins"
                errors[key] = message
            return errors
        return {}


__all__ = ["ConfigDraft"]

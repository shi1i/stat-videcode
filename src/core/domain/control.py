"""Контрольные точки CP1–CP6: декларативные поля, дефолты, валидаторы, превью."""

from __future__ import annotations

from typing import Any, Mapping

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.enums import FieldType, StageId


class FieldSpec(BaseModel):
    """Описание одного поля CP; сериализуется в JSON Schema для генерации формы в UI."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1,
                      max_length=64,
                      description="Имя поля (ключ в user_input).")
    type: FieldType = Field(description="Тип поля.")
    required: bool = Field(default=True, description="Обязательно ли поле.")
    default: Any = Field(default=None, description="Значение по умолчанию.")
    choices: list[Any] | None = Field(
        default=None,
        description="Допустимые значения (обязательно для enum / multi_enum).",
    )
    range: tuple[float, float] | None = Field(
        default=None,
        description="Допустимый диапазон [min, max] для integer/float.",
    )
    description: str = Field(default="", description="Подсказка для UI.")
    title: str | None = Field(default=None,
                              description="Заголовок поля для UI.")
    multiple: bool = Field(default=False,
                           description="Множественный выбор (multi_enum).")
    items: "FieldSpec | None" = Field(default=None,
                                      description="Схема элемента для array.")
    example: Any = Field(default=None, description="Пример значения для UI.")

    @model_validator(mode="after")
    def _check_spec(self) -> "FieldSpec":
        """Проверяет согласованность типа, choices, range, default.

        Returns:
            FieldSpec: та же модель, если инварианты выполнены.

        Raises:
            ValueError: при несогласованных ``choices``/``range``/``items``/``default``.
        """
        if self.type in (FieldType.ENUM,
                         FieldType.MULTI_ENUM) and not self.choices:
            raise ValueError(
                f"поле {self.name!r}: choices обязательны для типа {self.type.value}"
            )
        if self.range is not None:
            if self.type not in (FieldType.INTEGER, FieldType.FLOAT):
                raise ValueError(
                    f"поле {self.name!r}: range допустим только для числовых типов"
                )
            low, high = self.range
            if low >= high:
                raise ValueError(
                    f"поле {self.name!r}: range должен быть [min, max] с min < max"
                )
        if self.type is FieldType.ARRAY and self.items is None:
            raise ValueError(f"поле {self.name!r}: для array требуется items")
        if self.default is not None and self.choices is not None:
            if self.multiple:
                if not isinstance(self.default, list) or any(
                        item not in self.choices for item in self.default):
                    raise ValueError(
                        f"поле {self.name!r}: default должен быть подмножеством choices"
                    )
            elif self.default not in self.choices:
                raise ValueError(
                    f"поле {self.name!r}: default должен входить в choices")
        if self.default is None and self.required:
            # допустимо: required-поле без дефолта — UI обязан его заполнить
            pass
        return self

    def to_json_schema(self) -> dict[str, Any]:
        """Строит JSON Schema одного поля для UI-формы.

        Returns:
            dict[str, Any]: словарь JSON Schema с заголовком, ограничениями и default.
        """
        schema: dict[str, Any] = {
            "title": self.title or self.name,
            "description": self.description,
        }
        mapping: dict[FieldType, dict[str, Any]] = {
            FieldType.STRING: {
                "type": "string"
            },
            FieldType.INTEGER: {
                "type": "integer"
            },
            FieldType.FLOAT: {
                "type": "number"
            },
            FieldType.BOOLEAN: {
                "type": "boolean"
            },
            FieldType.ENUM: {
                "type": "string",
                "enum": self.choices
            },
            FieldType.MULTI_ENUM: {
                "type": "array",
                "items": {
                    "enum": self.choices
                }
            },
            FieldType.ARRAY: {
                "type": "array",
                "items": self.items.to_json_schema() if self.items else {},
            },
            FieldType.OBJECT: {
                "type": "object"
            },
            FieldType.JSON: {},
        }
        schema.update(mapping[self.type])
        if self.range is not None:
            schema["minimum"] = self.range[0]
            schema["maximum"] = self.range[1]
        if self.default is not None:
            schema["default"] = self.default
        if self.example is not None:
            schema["examples"] = [self.example]
        return schema


class ControlPoint(BaseModel):
    """Декларативное описание контрольной точки: поля, дефолты, валидаторы, превью."""

    model_config = ConfigDict(extra="forbid")

    stage_id: StageId = Field(description="Стадия, к которой привязана CP.")
    title: str = Field(min_length=1,
                       description='Идентификатор/заголовок, например "CP5".')
    description: str = Field(default="",
                             description="Что пользователь решает на этой CP.")
    fields: list[FieldSpec] = Field(default_factory=list,
                                    description="Состав полей ввода.")
    defaults: dict[str, Any] = Field(
        default_factory=dict,
        description=
        "Значения по умолчанию для всей формы (обычно выводятся из состояния).",
    )
    validators: list[str] = Field(
        default_factory=list,
        description=
        "Декларативные правила: 'alpha in (0,1)', 'families non_empty', …",
    )
    preview_artifacts: list[str] = Field(
        default_factory=list,
        description="Ключи артефактов, которые UI показывает перед вводом.",
    )
    required: bool = Field(default=True,
                           description="Блокирует ли CP выполнение стадии.")
    submit_label: str = Field(default="Применить",
                              description="Подпись кнопки подтверждения.")
    allow_skip: bool = Field(
        default=True, description="Можно ли принять defaults без ввода.")

    @model_validator(mode="after")
    def _check_fields(self) -> "ControlPoint":
        """Проверяет уникальность имён полей и соответствие ``defaults`` составу полей.

        Returns:
            ControlPoint: та же модель, если инварианты выполнены.

        Raises:
            ValueError: при дубликатах имён полей или неизвестных ключах в ``defaults``.
        """
        names = [spec.name for spec in self.fields]
        if len(names) != len(set(names)):
            raise ValueError("имена полей CP должны быть уникальны")
        unknown = set(self.defaults) - set(names)
        if unknown:
            raise ValueError(
                f"defaults содержат неизвестные поля: {sorted(unknown)}")
        return self

    def field_names(self) -> list[str]:
        """Возвращает имена полей в порядке объявления.

        Returns:
            list[str]: имена полей CP.
        """
        return [spec.name for spec in self.fields]

    def merge_defaults(self, user_input: Mapping[str, Any]) -> dict[str, Any]:
        """Дополняет пользовательский ввод значениями по умолчанию.

        Args:
            user_input: ввод пользователя/UI (может быть частичным).

        Returns:
            dict[str, Any]: ввод, дополненный ``defaults`` и ``FieldSpec.default``.
        """
        merged: dict[str, Any] = {}
        for spec in self.fields:
            if spec.name in user_input:
                merged[spec.name] = user_input[spec.name]
            elif spec.name in self.defaults:
                merged[spec.name] = self.defaults[spec.name]
            elif not spec.required and spec.default is not None:
                merged[spec.name] = spec.default
        return merged

    def form_schema(self) -> dict[str, Any]:
        """Строит JSON Schema всей CP для рендеринга формы.

        Returns:
            dict[str, Any]: объектная схема с ``properties``, ``required`` и ``default``.
        """
        return {
            "type": "object",
            "title": self.title,
            "description": self.description,
            "properties": {
                spec.name: spec.to_json_schema()
                for spec in self.fields
            },
            "required": [spec.name for spec in self.fields if spec.required],
            "default": dict(self.defaults),
        }


__all__ = ["ControlPoint", "FieldSpec"]

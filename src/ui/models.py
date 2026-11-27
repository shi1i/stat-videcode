from dataclasses import dataclass
from typing import Any, Literal

from ui.config_forms import CONFIG_FORMS

Field = Literal["title", "text", "body", "progress", "image", "form"]
ALL_FIELDS: tuple[Field, ...] = (
    "title",
    "text",
    "body",
    "progress",
    "image",
    "form",
)

MessageKind = Literal[
    "data",
    "error",
    "done",
    "session_ready",
    "session_error",
    "config_applied",
]
# (kind, slide_id, payload)
Message = tuple[MessageKind, str, Any]


@dataclass(frozen=True)
class SlideSpec:
    """Декларация слайда: какие поля показывать и в каком порядке."""

    slide_id: str
    title: str
    hint: str
    fields: tuple[Field, ...]
    kind: Literal["data", "form"] = "data"

    def __post_init__(self) -> None:
        if not self.slide_id:
            raise ValueError("slide_id не может быть пустым")
        unknown = [field for field in self.fields if field not in ALL_FIELDS]
        if unknown:
            raise ValueError(f"{self.slide_id}: неизвестные поля {unknown}")
        if len(set(self.fields)) != len(self.fields):
            raise ValueError(
                f"{self.slide_id}: повторяющиеся поля {self.fields}")
        if self.kind == "form" and self.fields != ("form", ):
            raise ValueError(
                f"{self.slide_id}: у слайда-формы должно быть только поле form"
            )
        if self.kind == "data" and "form" in self.fields:
            raise ValueError(
                f"{self.slide_id}: поле form допустимо только при kind='form'")


CONFIG_SLIDES: tuple[SlideSpec, ...] = tuple(
    SlideSpec(
        form.slide_id,
        form.title,
        form.hint,
        ("form", ),
        kind="form",
    ) for form in CONFIG_FORMS
)

SLIDES: tuple[SlideSpec, ...] = CONFIG_SLIDES + (
    SlideSpec("slide_1", "Знакомство", "Профиль пользователя",
              ("title", "text")),
    SlideSpec("slide_2", "Документы", "Список документов и скан первого",
              ("body", "image")),
    SlideSpec("slide_3", "Проверка", "Прогресс обработки заявки",
              ("title", "text", "progress")),
    SlideSpec(
        "slide_4",
        "Сводка",
        "Текст, документы и прогресс на одном слайде",
        ("title", "text", "body", "progress"),
    ),
    SlideSpec("slide_5", "Подтверждение", "Финальный экран со штампом",
              ("title", "text", "image")),
)

__all__ = [
    "ALL_FIELDS", "CONFIG_SLIDES", "Field", "Message", "MessageKind", "SLIDES",
    "SlideSpec"
]

from dataclasses import dataclass
from typing import Any, Literal

Field = Literal["title", "text", "body", "progress", "image"]
ALL_FIELDS: tuple[Field, ...] = ("title", "text", "body", "progress", "image")

MessageKind = Literal["data", "error", "done"]
# (kind, slide_id, payload)
Message = tuple[MessageKind, str, Any]


@dataclass(frozen=True)
class SlideSpec:
    """Декларация слайда: какие поля показывать и в каком порядке."""

    slide_id: str
    title: str
    hint: str
    fields: tuple[Field, ...]

    def __post_init__(self) -> None:
        if not self.slide_id:
            raise ValueError("slide_id не может быть пустым")
        unknown = [field for field in self.fields if field not in ALL_FIELDS]
        if unknown:
            raise ValueError(f"{self.slide_id}: неизвестные поля {unknown}")
        if len(set(self.fields)) != len(self.fields):
            raise ValueError(
                f"{self.slide_id}: повторяющиеся поля {self.fields}")


SLIDES: tuple[SlideSpec, ...] = (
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

__all__ = ["SLIDES", "SlideSpec", "Message", "ALL_FIELDS", "Field", "MessageKind"]

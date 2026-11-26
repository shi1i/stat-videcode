import random
import time
from typing import Any, Protocol

from core.domain.config import Config
from ui.utils import make_stub_image

MOCK_DATA: dict[str, dict[str, Any]] = {
    "slide_1": {
        "title":
        "Анна Петрова · 29 лет · Москва",
        "text":
        ("Мок-профиль из fetch_data(). Позже сюда придут реальные поля: "
         "контакты, тариф, дата регистрации."),
        "progress":
        1.0,
    },
    "slide_2": {
        "body":
        ("Документ № 1: паспорт — проверен\n"
         "Документ № 2: ИНН — проверен\n"
         "Документ № 3: договор — ожидает подписи\n\n"
         "Текст сгенерирован заглушкой fetch_data() и подставлен в CTkTextbox "
         "уже после старта приложения."),
    },
    "slide_3": {
        "title": "Проверка документов",
        "text": "Проверено 5 из 7 пунктов, сервис продолжает обработку.",
        "progress": 0.72,
    },
    "slide_4": {
        "title":
        "Сводка по заявке № 0001234",
        "text":
        "Смешанный слайд: label + textbox + progressbar.",
        "body": ("Итого:\n"
                 "  • профиль — ок\n"
                 "  • документы — 3 из 3 загружены\n"
                 "  • проверка — 72%"),
        "progress":
        0.72,
    },
    "slide_5": {
        "title": "Заявка № 0001234 готова к подтверждению",
        "text":
        "Последний этап. Данные пришли, пока пользователь листал слайды.",
        "progress": 1.0,
    },
}

MOCK_IMAGES: dict[str, str] = {
    "slide_2": "Скан документа № 1",
    "slide_5": "Заявка подтверждена",
}


class DataProvider(Protocol):
    """Контракт источника. Вызывается ТОЛЬКО из worker-потока."""

    def fetch_data(self, slide_id: str) -> dict[str, Any]:
        ...


class MockDataProvider:
    """Заглушка: time.sleep + мок-данные, без сети и БД.

    Для слайдов из images добавляет payload['image'] = PNG-байты, как будто
    картинка пришла из настоящего API. Декодирование — забота LoadWorker.
    """

    def __init__(
        self,
        latency: tuple[float, float] = (0.5, 2.5),
        fail_slides: frozenset[str] = frozenset(),
        data: dict[str, dict[str, Any]] | None = None,
        images: dict[str, str] | None = None,
    ) -> None:
        self._latency = latency
        self._fail_slides = fail_slides
        self._data = MOCK_DATA if data is None else data
        self._images = MOCK_IMAGES if images is None else images

    def fetch_data(self, slide_id: str) -> dict[str, Any]:
        time.sleep(random.uniform(*self._latency))
        if slide_id in self._fail_slides:
            raise RuntimeError("мок-ошибка сети")
        if slide_id not in self._data:
            raise KeyError(f"нет мок-данных для слайда {slide_id!r}")
        payload = dict(self._data[slide_id])
        caption = self._images.get(slide_id)
        if caption is not None:
            payload["image"] = make_stub_image(caption)
        payload["received_at"] = time.strftime("%H:%M:%S")
        return payload


class MockSessionFactory:
    """Заглушка инициализации сессии по JSON пользовательского конфига.

    Валидирует строку тем же ``Config.from_json``, что и реальный worker,
    и возвращает описание «созданной» сессии. Позволяет запускать UI без ядра.
    """

    def __init__(self, latency: float = 0.2) -> None:
        self._latency = latency

    def __call__(self, raw_json: str) -> dict[str, Any]:
        config = Config.from_json(raw_json)
        time.sleep(self._latency)
        return {
            "title": config.title,
            "config": config.model_dump(mode="json"),
        }


__all__ = [
    "DataProvider",
    "MOCK_DATA",
    "MOCK_IMAGES",
    "MockDataProvider",
    "MockSessionFactory",
]

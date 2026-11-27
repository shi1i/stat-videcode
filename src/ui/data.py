import random
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

from core.domain.config import Config
from core.enums import StageId, StageStatus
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


@dataclass
class MockStageResult:
    """Минимальный результат стадии для прогона без ядра."""

    stage_id: StageId
    status: StageStatus = StageStatus.PENDING
    revision: int = 0
    errors: list[str] = field(default_factory=list)


class MockState:
    """Срез ``SessionState``, который нужен патчу конфига."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.results: dict[StageId, MockStageResult] = {
            stage_id: MockStageResult(stage_id)
            for stage_id in StageId
        }
        self.stage_params: dict[StageId, dict[str, Any]] = {}
        self.current_stage: StageId | None = None


class MockSession:
    """Имитация ``core.pipeline.Session`` для UI без ядра.

    Поддерживает ровно тот контракт, который использует
    ``ui.session_patch``: ``config``, ``state``, ``rerun``, ``run_until``.
    Рерун S0 обновляет конфиг и помечает потомков (кроме S1) как ``STALE``,
    как это сделала бы настоящая инвалидация при изменившемся входе.
    """

    def __init__(self, config: Config) -> None:
        self._state = MockState(config)

    @property
    def config(self) -> Config:
        return self._state.config

    @property
    def state(self) -> MockState:
        return self._state

    def rerun(
        self,
        stage_id: StageId,
        new_params: dict[str, Any] | None = None,
        keep_downstream_if_compatible: bool = False,
    ) -> MockStageResult:
        """Переигрывает стадию и (для S0) инвалидирует потомков."""
        params = dict(new_params or {})
        self._state.stage_params[stage_id] = params
        if stage_id is StageId.S0:
            new_config = Config.model_validate(params)
            changed = (new_config.model_dump(mode="json") !=
                       self._state.config.model_dump(mode="json"))
            self._state.config = new_config
            if changed:
                self._invalidate_after(stage_id)
        elif not keep_downstream_if_compatible:
            self._invalidate_after(stage_id)
        return self._execute(stage_id)

    def _invalidate_after(self, stage_id: StageId) -> None:
        """Помечает выполненные потомки как ``STALE`` (S1 не трогаем)."""
        order = tuple(StageId)
        for other in order[order.index(stage_id) + 1:]:
            if other is StageId.S1:
                continue
            result = self._state.results[other]
            if result.status is StageStatus.DONE:
                result.status = StageStatus.STALE

    def run_until(self, stage_id: StageId) -> list[MockStageResult]:
        """«Выполняет» стадии до ``stage_id`` включительно, пропуская DONE."""
        produced: list[MockStageResult] = []
        for current in tuple(StageId):
            if self._state.results[current].status is not StageStatus.DONE:
                produced.append(self._execute(current))
            if current is stage_id:
                break
        return produced

    def _execute(self, stage_id: StageId) -> MockStageResult:
        result = self._state.results[stage_id]
        result.status = StageStatus.DONE
        result.revision += 1
        return result


class MockSessionFactory:
    """Заглушка инициализации сессии по JSON пользовательского конфига.

    Валидирует строку тем же ``Config.from_json``, что и реальный worker,
    и возвращает mock-сессию: UI может не только создать её, но и применять
    патчи конфига через S0.
    """

    def __init__(self, latency: float = 0.2) -> None:
        self._latency = latency

    def __call__(self, raw_json: str) -> MockSession:
        config = Config.from_json(raw_json)
        time.sleep(self._latency)
        return MockSession(config)


__all__ = [
    "DataProvider",
    "MOCK_DATA",
    "MOCK_IMAGES",
    "MockDataProvider",
    "MockSession",
    "MockSessionFactory",
    "MockStageResult",
    "MockState",
]

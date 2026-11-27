from __future__ import annotations

import queue
import threading
from typing import Any, Callable

from ui.data import DataProvider
from ui.models import Message
from ui.session_patch import apply_config_patch, supports_patch
from ui.utils import decode_images


class LoadWorker:
    """Фоновые загрузки. Знает только про DataProvider и queue.Queue."""

    def __init__(
        self,
        provider: DataProvider,
        out_queue: queue.Queue[Message],
        init_session: Callable[[str], Any] | None = None,
    ) -> None:
        self._provider = provider
        self._queue = out_queue
        self._init_session = init_session
        self._lock = threading.Lock()
        self._in_flight: set[str] = set()
        self._session_in_flight = False
        self._session: Any | None = None

    def is_pending(self, slide_id: str) -> bool:
        with self._lock:
            return slide_id in self._in_flight

    def start(self, slide_id: str) -> bool:
        """Запускает загрузку; False — если по этому слайду работа уже идёт."""
        with self._lock:
            if slide_id in self._in_flight:
                return False
            self._in_flight.add(slide_id)

        threading.Thread(
            target=self._run,
            args=(slide_id, ),
            name=f"fetch-{slide_id}",
            daemon=True,
        ).start()
        return True

    def start_session(self, raw_json: str) -> bool:
        """Инициализирует сессию по JSON конфига в фоновом потоке.

        Returns:
            bool: False — инициализация уже идёт или фабрика не задана.
        """
        with self._lock:
            if self._session_in_flight or self._init_session is None:
                return False
            self._session_in_flight = True

        threading.Thread(
            target=self._run_session,
            args=(raw_json, ),
            name="init-session",
            daemon=True,
        ).start()
        return True

    def _run_session(self, raw_json: str) -> None:
        """Тело потока: создание сессии и публикация результата в очередь."""
        try:
            assert self._init_session is not None
            result = self._init_session(raw_json)
        except Exception as exc:
            self._queue.put(
                ("session_error", "", f"{type(exc).__name__}: {exc}"))
        else:
            with self._lock:
                self._session = result
            self._queue.put(("session_ready", "", result))
        finally:
            with self._lock:
                self._session_in_flight = False

    def can_patch(self) -> bool:
        """True — активная сессия поддерживает патч конфига через S0."""
        with self._lock:
            return supports_patch(self._session)

    def apply_config(self, raw_json: str) -> bool:
        """Применяет новый конфиг к активной сессии в фоновом потоке.

        Патч идёт через ``rerun(StageId.S0, ...)`` с сохранением совместимых
        потомков, поэтому S1 (загрузка данных) не перезагружается, а стадии,
        чей вход изменился, переигрываются повторно.

        Returns:
            bool: False — сессия не создана, не умеет патч или уже занята.
        """
        with self._lock:
            if self._session_in_flight or not supports_patch(self._session):
                return False
            self._session_in_flight = True

        threading.Thread(
            target=self._run_apply,
            args=(raw_json, ),
            name="apply-config",
            daemon=True,
        ).start()
        return True

    def _run_apply(self, raw_json: str) -> None:
        """Тело потока: патч конфига и публикация отчёта в очередь."""
        try:
            session = self._session
            if session is None:
                raise RuntimeError("сессия ещё не инициализирована")
            report = apply_config_patch(session, raw_json)
        except Exception as exc:
            self._queue.put(
                ("session_error", "", f"{type(exc).__name__}: {exc}"))
        else:
            self._queue.put(("config_applied", "", report))
        finally:
            with self._lock:
                self._session_in_flight = False

    def _run(self, slide_id: str) -> None:
        """Тело потока: fetch_data() + декодирование изображений + queue.put().

        Никаких виджетов и CTkImage: только данные, готовые к отрисовке.
        """
        try:
            payload = decode_images(self._provider.fetch_data(slide_id))
        except Exception as exc:
            self._queue.put(
                ("error", slide_id, f"{type(exc).__name__}: {exc}"))
        else:
            self._queue.put(("data", slide_id, payload))
        finally:
            # Снимаем «в полёте» до отправки done: к моменту обработки done
            # признак уже снят, и fallback может отличить «результата нет»
            # от «уже стартовала новая попытка» (см. SliderApp._on_done).
            with self._lock:
                self._in_flight.discard(slide_id)
            self._queue.put(("done", slide_id, None))


__all__ = ["LoadWorker"]

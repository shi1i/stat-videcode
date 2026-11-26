from __future__ import annotations

import queue
import threading

from ui.data import DataProvider
from ui.models import Message
from ui.utils import decode_images


class LoadWorker:
    """Фоновые загрузки. Знает только про DataProvider и queue.Queue."""

    def __init__(self, provider: DataProvider,
                 out_queue: queue.Queue[Message]) -> None:
        self._provider = provider
        self._queue = out_queue
        self._lock = threading.Lock()
        self._in_flight: set[str] = set()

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

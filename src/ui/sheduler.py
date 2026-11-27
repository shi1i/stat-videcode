import queue
from typing import Any, Callable

from ui.models import Message, MessageKind

POLL_INTERVAL_MS = 100  # обычный период опроса очереди
POLL_FAST_MS = 10  # доопрос, если за один тик выбран лимит сообщений
MAX_MESSAGES_PER_POLL = 50  # защита от «голодания» UI при большом потоке сообщений


class QueuePump:
    """Опрос очереди в главном потоке: after() + лимит сообщений за тик.

    Не знает ни про виджеты, ни про слайды: очередь, колбэк и функции after.
    """

    def __init__(
        self,
        msg_queue: queue.Queue[Message],
        after: Callable[[int, Callable[[], None]], Any],
        after_cancel: Callable[[Any], None],
        on_message: Callable[[MessageKind, str, Any], None],
        *,
        interval_ms: int = POLL_INTERVAL_MS,
        fast_ms: int = POLL_FAST_MS,
        max_batch: int = MAX_MESSAGES_PER_POLL,
    ) -> None:
        self._queue = msg_queue
        self._after = after
        self._after_cancel = after_cancel
        self._on_message = on_message
        self._interval_ms = interval_ms
        self._fast_ms = fast_ms
        self._max_batch = max(1, max_batch)
        self._after_id: Any = None
        self._stopped = False

    @property
    def running(self) -> bool:
        return self._after_id is not None

    def start(self) -> None:
        if self._stopped or self._after_id is not None:
            return
        self._after_id = self._after(self._interval_ms, self._tick)

    def stop(self) -> None:
        """Останавливает опрос окончательно: перезапуск не предусмотрен."""
        self._stopped = True
        if self._after_id is not None:
            try:
                self._after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _tick(self) -> None:
        self._after_id = None

        processed = 0
        while processed < self._max_batch and not self._stopped:
            try:
                message = self._queue.get_nowait()
            except queue.Empty:
                break
            processed += 1
            self._dispatch(message)

        if self._stopped:
            return
        # Лимит выбран, а очередь не пуста — дочитываем почти сразу.
        delay = self._fast_ms if not self._queue.empty() else self._interval_ms
        self._after_id = self._after(delay, self._tick)

    def _dispatch(self, message: Any) -> None:
        try:
            kind, slide_id, payload = message
        except (TypeError, ValueError):
            print(f"[pump] некорректное сообщение: {message!r}")
            return

        try:
            self._on_message(kind, slide_id, payload)
        except Exception as exc:
            # Исключение обработчика не должно останавливать опрос.
            print(
                f"[pump] ошибка обработчика {kind}/{slide_id}: {type(exc).__name__}: {exc}"
            )

__all__ = ["QueuePump"]
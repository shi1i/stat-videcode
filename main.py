"""Слайдер этапов: GUI-скелет на CustomTkinter (Python 3.12).

Слои и ответственность:
  DataProvider — источник данных, единственная точка интеграции (fetch_data);
  LoadWorker   — daemon-потоки загрузки, декодирование изображений в PIL.Image,
                 результат кладётся в queue.Queue;
  QueuePump    — планировщик опроса очереди через after(), лимит сообщений за тик;
  SlideView    — отрисовка одного слайда по спецификации spec.fields
                 (текст, body, прогресс и изображение);
  SlideDeck    — все слайды в одной ячейке grid, переключение только через tkraise();
  SliderApp    — композиция окна, ленивая загрузка по «Далее» и проводка
                 worker -> pump -> deck.

Загрузка ленивая: первый слайд и PRELOAD_AHEAD следующих запрашиваются сразу,
остальные — при переходе на слайд. Главный поток — только Tk/CTk, фоновый поток
не касается виджетов: PIL-декодирование живёт в воркере, а CTkImage создаётся
только в главном потоке.
"""

from __future__ import annotations

import queue
from typing import Any

import customtkinter as ctk

from ui.data import DataProvider, MockDataProvider
from ui.models import SLIDES, Message, MessageKind, SlideSpec
from ui.sheduler import QueuePump
from ui.utils import validate_payload
from ui.widgets import STATE_DATA, STATE_ERROR, STATE_IDLE, STATE_LOADING, WRAP_DEBOUNCE_MS, WRAP_RESERVED_PX, SlideDeck
from ui.worker import LoadWorker

# --- ленивая загрузка
PRELOAD_AHEAD = 1  # сколько следующих слайдов грузить заранее


class SliderApp(ctk.CTk):
    """Композиция: окно и проводка LoadWorker -> QueuePump -> SlideDeck."""

    def __init__(
        self,
        provider: DataProvider | None = None,
        specs: tuple[SlideSpec, ...] = SLIDES,
    ) -> None:
        super().__init__()
        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self.title("Слайдер этапов — CustomTkinter")
        self.geometry("900x600")
        self.minsize(780, 520)

        self._queue: queue.Queue[Message] = queue.Queue()
        self._provider: DataProvider = MockDataProvider(
        ) if provider is None else provider
        self._worker = LoadWorker(self._provider, self._queue)
        self._pump = QueuePump(self._queue, self.after, self.after_cancel,
                               self._on_message)
        self._wrap_job: Any = None

        self._build_layout(specs)
        self._sync_navigation()
        self._refresh_status()

        # Ленивая загрузка: первый слайд и один следующий — сразу, остальные
        # запрашиваются при переходе (кнопки «Далее»/«Назад»).
        self._ensure_visible()

        self._pump.start()
        # Один дебаунснутый обработчик на окно: ширина текста подстраивается
        # под реальный размер, а не под хардкод.
        self.bind("<Configure>", self._on_window_configure)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- UI ----------

    def _build_layout(self, specs: tuple[SlideSpec, ...]) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(self, corner_radius=0)
        top.grid(row=0, column=0, sticky="ew")
        top.grid_columnconfigure(0, weight=1)

        self.stage_title = ctk.CTkLabel(
            top,
            text="",
            anchor="w",
            font=ctk.CTkFont(size=22, weight="bold"),
        )
        self.stage_title.grid(row=0, column=0, sticky="ew", padx=20, pady=14)

        self.counter_label = ctk.CTkLabel(
            top,
            text="",
            anchor="e",
            text_color=("gray30", "gray70"),
        )
        self.counter_label.grid(row=0, column=1, sticky="e", padx=20)

        self.deck = SlideDeck(self, specs)
        self.deck.grid(row=1, column=0, sticky="nsew", padx=16, pady=16)

        bottom = ctk.CTkFrame(self, corner_radius=0)
        bottom.grid(row=2, column=0, sticky="ew")
        bottom.grid_columnconfigure(2, weight=1)

        self.back_btn = ctk.CTkButton(bottom,
                                      text="← Назад",
                                      width=110,
                                      command=self._go_prev)
        self.back_btn.grid(row=0, column=0, padx=(20, 8), pady=12)

        self.next_btn = ctk.CTkButton(bottom,
                                      text="Далее →",
                                      width=110,
                                      command=self._go_next)
        self.next_btn.grid(row=0, column=1, padx=(0, 8), pady=12)

        self.status_label = ctk.CTkLabel(
            bottom,
            text="",
            anchor="w",
            text_color=("gray30", "gray70"),
        )
        self.status_label.grid(row=0, column=2, sticky="ew", padx=12)

        self.reload_btn = ctk.CTkButton(
            bottom,
            text="Обновить данные",
            width=150,
            fg_color=("gray70", "gray30"),
            hover_color=("gray60", "gray40"),
            command=self._reload_current,
        )
        self.reload_btn.grid(row=0, column=3, padx=(0, 20), pady=12)

    def _sync_navigation(self) -> None:
        view = self.deck.current_view
        self.stage_title.configure(
            text=f"Этап {self.deck.index + 1}. {view.spec.title}")
        self.counter_label.configure(
            text=f"Слайд {self.deck.index + 1} из {self.deck.count}")
        self.back_btn.configure(
            state="normal" if self.deck.can_go_prev() else "disabled")
        self.next_btn.configure(
            state="normal" if self.deck.can_go_next() else "disabled")

    def _refresh_status(self) -> None:
        stats = self.deck.count_by_state()
        parts = [f"Загружено {stats[STATE_DATA]} из {self.deck.count}"]
        if stats[STATE_LOADING]:
            parts.append(f"в процессе {stats[STATE_LOADING]}")
        if stats[STATE_ERROR]:
            parts.append(f"ошибок {stats[STATE_ERROR]}")
        if stats[STATE_IDLE]:
            parts.append(f"не запрошено {stats[STATE_IDLE]}")
        self.status_label.configure(text="   ·   ".join(parts))

        pending = self._worker.is_pending(self.deck.current_id)
        self.reload_btn.configure(state="disabled" if pending else "normal")

    # ---------- навигация (работает независимо от загрузки) ----------

    def _go_prev(self) -> None:
        if self.deck.go_prev():
            self._sync_navigation()
            self._ensure_visible()
            self._refresh_status()

    def _go_next(self) -> None:
        if self.deck.go_next():
            self._sync_navigation()
            # Слайд уже показан (tkraise внутри go_next); здесь же уходит
            # запрос в воркер по текущему слайду и предзагрузка следующего.
            self._ensure_visible()
            self._refresh_status()

    def _ensure_visible(self) -> None:
        """Текущий слайд запрашиваем сразу, следующие PRELOAD_AHEAD — заранее."""
        self.ensure_loaded(self.deck.current_id)
        for offset in range(1, PRELOAD_AHEAD + 1):
            index = self.deck.index + offset
            if index < self.deck.count:
                self.ensure_loaded(self.deck.order[index])

    def _reload_current(self) -> None:
        self.start_loading(self.deck.current_id)

    # ---------- публичный контракт ----------

    def ensure_loaded(self, slide_id: str) -> bool:
        """Запрос данных, если их ещё нет. True — стартовала новая загрузка."""
        view = self.deck.get(slide_id)
        if view is None or view.state == STATE_DATA:
            return False
        return self.start_loading(slide_id)

    def start_loading(self, slide_id: str) -> bool:
        """Placeholder + фоновая загрузка. False — слайд занят или неизвестен."""
        view = self.deck.get(slide_id)
        if view is None:
            return False
        # Решение о старте принимает только worker: он же владеет in_flight.
        if not self._worker.start(slide_id):
            return False

        view.show_loading()
        self._refresh_status()
        return True

    def _apply_data(self, slide_id: str, payload: Any) -> None:
        """Хук применения данных (главный поток): валидация + обновление слайда."""
        view = self.deck.get(slide_id)
        if view is None:
            return

        try:
            view.apply_data(validate_payload(payload))
        except Exception as exc:
            # Битые данные не должны ломать цикл опроса — показываем ошибку.
            self._apply_error(
                slide_id, f"некорректные данные: {type(exc).__name__}: {exc}")

    def _apply_error(self, slide_id: str, error_text: Any) -> None:
        """Хук обработки ошибки (главный поток)."""
        view = self.deck.get(slide_id)
        if view is None:
            return

        try:
            view.show_error(str(error_text or "неизвестная ошибка"))
        except Exception as exc:  # последний рубеж: UI не должен падать
            print(f"[slide {slide_id}] не удалось показать ошибку: {exc}")

    def _on_done(self, slide_id: str) -> None:
        """done без data/error -> ошибка, если по слайду не идёт новая попытка."""
        view = self.deck.get(slide_id)
        if view is None or view.state != STATE_LOADING:
            return
        if self._worker.is_pending(slide_id):
            # Пока обрабатывался старый done, пользователь запустил новую
            # загрузку — она сама пришлёт data/error, ошибку не показываем.
            return
        self._apply_error(
            slide_id,
            "загрузка завершилась без результата (done без data/error)",
        )

    # ---------- сообщения из очереди (главный поток) ----------

    def _on_message(self, kind: MessageKind, slide_id: str,
                    payload: Any) -> None:
        match kind:
            case "data":
                self._apply_data(slide_id, payload)
            case "error":
                self._apply_error(slide_id, payload)
            case "done":
                self._on_done(slide_id)
            case _:
                print(f"[app] неизвестный тип сообщения: {kind!r}")
                return

        self._refresh_status()

    # ---------- адаптивная ширина ----------

    def _on_window_configure(self, event: Any) -> None:
        if event.widget is not self:
            return
        if self._wrap_job is not None:
            try:
                self.after_cancel(self._wrap_job)
            except Exception:
                pass
        self._wrap_job = self.after(WRAP_DEBOUNCE_MS, self._apply_wraplength,
                                    event.width)

    def _apply_wraplength(self, width: int) -> None:
        self._wrap_job = None
        self.deck.set_wraplength(width - WRAP_RESERVED_PX)

    # ---------- завершение ----------

    def _on_close(self) -> None:
        self._pump.stop()
        self.destroy()


if __name__ == "__main__":
    app = SliderApp()
    app.mainloop()

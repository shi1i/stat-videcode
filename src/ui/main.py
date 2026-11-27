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
from typing import Any, Callable

import customtkinter as ctk

from ui.data import DataProvider, MockDataProvider, MockSessionFactory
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
        init_session: Callable[[str], Any] | None = None,
    ) -> None:
        super().__init__()
        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self.title("Слайдер этапов — CustomTkinter")
        self.geometry("900x600")
        self.minsize(780, 520)

        self._session_busy = False
        self._session_active = False
        self._session_action = "init"
        self._queue: queue.Queue[Message] = queue.Queue()
        self._provider: DataProvider = MockDataProvider(
        ) if provider is None else provider
        # init_session(raw_json) в реальной сборке создаёт
        # Session(Config.from_json(raw_json)); по умолчанию — мок для UI.
        self._worker = LoadWorker(
            self._provider,
            self._queue,
            init_session if init_session is not None else MockSessionFactory(),
        )
        self._pump = QueuePump(self._queue, self.after, self.after_cancel,
                               self._on_message)
        self._wrap_job: Any = None
        self._scheduled_width: int | None = None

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

        self.reset_btn = ctk.CTkButton(
            bottom,
            text="Сбросить к умолчаниям",
            width=190,
            fg_color=("gray70", "gray30"),
            hover_color=("gray60", "gray40"),
            command=self._reset_config,
        )
        self.reset_btn.grid(row=0, column=3, padx=(0, 8), pady=12)
        self.reset_btn.grid_remove()

        self.start_btn = ctk.CTkButton(
            bottom,
            text="Инициализировать сессию",
            width=200,
            command=self._submit_config,
        )
        self.start_btn.grid(row=0, column=4, padx=(0, 8), pady=12)
        self.start_btn.grid_remove()

        self.reload_btn = ctk.CTkButton(
            bottom,
            text="Обновить данные",
            width=150,
            fg_color=("gray70", "gray30"),
            hover_color=("gray60", "gray40"),
            command=self._reload_current,
        )
        self.reload_btn.grid(row=0, column=5, padx=(0, 20), pady=12)

    def _sync_navigation(self) -> None:
        view = self.deck.current_view
        if self.deck.current_is_form:
            stage_text = view.spec.title
        else:
            stage_text = f"Этап {self.deck.index + 1}. {view.spec.title}"
        self.stage_title.configure(text=stage_text)
        self.counter_label.configure(
            text=f"Слайд {self.deck.index + 1} из {self.deck.count}")
        self.back_btn.configure(
            state="normal" if self.deck.can_go_prev() else "disabled")
        self.next_btn.configure(
            state="normal" if self.deck.can_go_next() else "disabled")
        self._sync_actions()

    def _sync_actions(self) -> None:
        """Показывает кнопку старта только на формах, обновление — на данных."""
        if self.deck.current_is_form:
            self.start_btn.grid()
            self.start_btn.configure(
                text=("Применить конфиг (S0)"
                      if self._session_active and self._worker.can_patch() else
                      "Инициализировать сессию"),
                state="disabled" if self._session_busy else "normal")
            self.reset_btn.grid()
            self.reload_btn.grid_remove()
        else:
            self.start_btn.grid_remove()
            self.reset_btn.grid_remove()
            self.reload_btn.grid()

    def _refresh_status(self) -> None:
        stats = self.deck.count_by_state()
        parts = [f"Загружено {stats[STATE_DATA]} из {self.deck.count}"]
        if stats[STATE_LOADING]:
            parts.append(f"в процессе {stats[STATE_LOADING]}")
        if stats[STATE_ERROR]:
            parts.append(f"ошибок {stats[STATE_ERROR]}")
        if stats[STATE_IDLE]:
            parts.append(f"не запрошено {stats[STATE_IDLE]}")
        self.status_label.configure(text="   ·   ".join(parts),
                                    text_color=("gray30", "gray70"))

        pending = self._worker.is_pending(self.deck.current_id)
        self.reload_btn.configure(
            state="disabled"
            if pending or self.deck.current_is_form or self._session_busy else
            "normal")
        self._sync_actions()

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

    def _go_to(self, slide_id: str) -> None:
        if self.deck.go_to(slide_id):
            self._sync_navigation()
            self._ensure_visible()
            self._refresh_status()

    # ---------- инициализация сессии ----------

    def _reset_config(self) -> None:
        """Возвращает все конфиг-формы к дефолтам Config()."""
        if self._session_busy:
            return
        self.deck.reset_config()
        self._refresh_status()

    def _submit_config(self) -> None:
        """Валидирует формы и отправляет JSON конфига в worker."""
        if self._session_busy:
            return

        errors = self.deck.validate_config()
        if errors:
            invalid = self.deck.first_invalid_id(errors)
            if invalid is not None:
                self._go_to(invalid)
            self.deck.show_config_message(
                "Проверьте поля: найдено ошибок — "
                f"{len(errors)}.",
                error=True,
            )
            return

        raw_json = self.deck.config_json()
        patch = self._session_active and self._worker.can_patch()
        self._session_busy = True
        self._session_action = "apply" if patch else "init"
        self._sync_actions()
        self.status_label.configure(
            text=("Применение конфига (S0) и переигровка стадий..."
                  if patch else "Инициализация сессии..."))
        started = (self._worker.apply_config(raw_json)
                   if patch else self._worker.start_session(raw_json))
        if not started:
            self._session_busy = False
            self._sync_actions()
            self.deck.show_config_message(
                "Операция с сессией уже выполняется.", error=True)

    # ---------- публичный контракт ----------

    def ensure_loaded(self, slide_id: str) -> bool:
        """Запрос данных, если их ещё нет. True — стартовала новая загрузка."""
        if self.deck.is_form(slide_id):
            return False
        view = self.deck.get(slide_id)
        if view is None or view.state == STATE_DATA:
            return False
        return self.start_loading(slide_id)

    def start_loading(self, slide_id: str) -> bool:
        """Placeholder + фоновая загрузка. False — слайд занят или неизвестен."""
        if self.deck.is_form(slide_id):
            return False
        view = self.deck.get(slide_id)
        if view is None:
            return False
        # Решение о старте принимает только worker: он же владеет in_flight.
        if not self._worker.start(slide_id):
            return False

        if hasattr(view, "show_loading"):
            view.show_loading()
        self._refresh_status()
        return True

    def _apply_data(self, slide_id: str, payload: Any) -> None:
        """Хук применения данных (главный поток): валидация + обновление слайда."""
        if self.deck.is_form(slide_id):
            return
        view = self.deck.get(slide_id)
        if view is None or not hasattr(view, "apply_data"):
            return

        try:
            view.apply_data(validate_payload(payload))
        except Exception as exc:
            # Битые данные не должны ломать цикл опроса — показываем ошибку.
            self._apply_error(
                slide_id, f"некорректные данные: {type(exc).__name__}: {exc}")

    def _apply_error(self, slide_id: str, error_text: Any) -> None:
        """Хук обработки ошибки (главный поток)."""
        if self.deck.is_form(slide_id):
            return
        view = self.deck.get(slide_id)
        if view is None or not hasattr(view, "show_error"):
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
            case "session_ready":
                self._on_session_ready(payload)
                return
            case "session_error":
                self._on_session_error(payload)
                return
            case "config_applied":
                self._on_config_applied(payload)
                return
            case _:
                print(f"[app] неизвестный тип сообщения: {kind!r}")
                return

        self._refresh_status()

    def _on_session_ready(self, payload: Any) -> None:
        """Сессия создана: уходим с форм на первый содержательный слайд."""
        self._session_busy = False
        self._session_active = True
        self.deck.clear_config_errors()
        first = self.deck.first_data_id()
        if first is not None:
            self._go_to(first)
        else:
            self._sync_navigation()
        self._refresh_status()
        self.status_label.configure(
            text="Сессия инициализирована пользовательским конфигом.",
            text_color=("gray30", "gray70"),
        )

    def _on_session_error(self, payload: Any) -> None:
        """Ошибка инициализации/патча: остаёмся на форме и показываем причину."""
        self._session_busy = False
        action = "применить конфиг" if self._session_action == "apply" else (
            "инициализировать сессию")
        self._refresh_status()
        text = str(payload or "неизвестная ошибка")
        self.deck.show_config_message(
            f"Не удалось {action}: {text}",
            error=True,
        )
        self.status_label.configure(
            text="Ошибка операции с сессией.",
            text_color=("#B00020", "#FF7A7A"),
        )

    def _on_config_applied(self, report: Any) -> None:
        """Патч конфига завершён: обновляем устаревшие слайды и статус."""
        self._session_busy = False
        data: dict[str, Any] = report if isinstance(report, dict) else {}
        ok = bool(data.get("ok", False))
        if not ok:
            self._refresh_status()
            reason = data.get("error") or "неизвестная ошибка"
            self.deck.show_config_message(f"Конфиг не применён: {reason}",
                                          error=True)
            self.status_label.configure(
                text="Конфиг не применён.",
                text_color=("#B00020", "#FF7A7A"),
            )
            return

        self.deck.clear_config_errors()
        if not data.get("changes"):
            self._refresh_status()
            self.status_label.configure(
                text="Конфиг не изменился — переигровка не требуется.",
                text_color=("gray30", "gray70"),
            )
            return

        self.deck.invalidate_data()
        first = self.deck.first_data_id()
        if first is not None:
            self._go_to(first)
        else:
            self._ensure_visible()
        self._refresh_status()
        failed = data.get("failed") or []
        self.status_label.configure(
            text=self._patch_summary(data),
            text_color=("#B00020", "#FF7A7A")
            if failed else ("gray30", "gray70"),
        )

    @staticmethod
    def _patch_summary(report: dict[str, Any]) -> str:
        """Короткая сводка патча для строки статуса."""
        changes = report.get("changes") or {}
        parts = [f"Конфиг применён: изменено полей — {len(changes)}"]
        sections = report.get("sections") or []
        if sections:
            parts.append("секции: " + ", ".join(str(item) for item in sections))
        replayed = report.get("replayed") or []
        if replayed:
            parts.append("переиграно: " + ", ".join(str(item)
                                                    for item in replayed))
        invalidated = report.get("invalidated") or []
        if invalidated:
            parts.append("устарело: " + ", ".join(str(item)
                                                  for item in invalidated))
        pending = report.get("pending")
        if pending:
            parts.append(f"ожидает ввода: {pending}")
        failed = report.get("failed") or []
        if failed:
            parts.append("ошибки: " + ", ".join(str(item) for item in failed))
        return "   ·   ".join(parts)

    # ---------- адаптивная ширина ----------

    def _on_window_configure(self, event: Any) -> None:
        if event.widget is not self:
            return
        # Ресайз по высоте (или повтор того же размера) не меняет ширину —
        # не перепланируем дорогой пересчёт переносов и картинок.
        if event.width == self._scheduled_width:
            return
        if self._wrap_job is not None:
            try:
                self.after_cancel(self._wrap_job)
            except Exception:
                pass
        self._scheduled_width = event.width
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

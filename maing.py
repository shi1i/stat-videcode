import queue
import threading
import time
from collections.abc import Callable
from typing import Any, Literal

import customtkinter as ctk

Payload = dict[str, Any]
Message = tuple[Literal["data", "error", "done"], str, Payload | str | None]

SLIDES = (
    ("overview", "Обзор", "label"),
    ("description", "Описание", "textbox"),
    ("metrics", "Показатели", "progressbar"),
    ("details", "Подробности", "textbox"),
    ("summary", "Итог", "label"),
)


def fetch_data(slide_id: str) -> dict:
    """Хук загрузки: заменить мок на реальный источник данных."""
    delays = {
        "overview": 2.0,
        "description": 4.0,
        "metrics": 6.0,
        "details": 3.0,
        "summary": 5.0,
    }
    if slide_id not in delays:
        raise ValueError(f"Неизвестный слайд: {slide_id}")

    # Вызывается исключительно из фонового потока.
    time.sleep(delays[slide_id])

    mock_data = {
        "overview": {
            "title": "Обзор загружен",
            "text": "Здесь появятся основные сведения о проекте.",
        },
        "description": {
            "title":
            "Описание загружено",
            "text": ("Это текстовые мок-данные.\n\n"
                     "Здесь можно разместить описание, инструкции "
                     "или результаты обработки.\n\n"
                     "Переключение этапов не зависит от загрузки."),
        },
        "metrics": {
            "title": "Показатели загружены",
            "text": "Демонстрационный показатель выполнения",
            "progress": 0.75,
        },
        "details": {
            "title":
            "Подробности загружены",
            "text": ("Запись 1: демонстрационные данные\n"
                     "Запись 2: демонстрационные данные\n"
                     "Запись 3: демонстрационные данные"),
        },
        "summary": {
            "title":
            "Итог загружен",
            "text": ("Здесь появится итоговая информация.\n"
                     "Каждый этап получает данные независимо от остальных."),
        },
    }
    return mock_data[slide_id]


def loading_worker(
    slide_id: str,
    messages: queue.Queue[Message],
    loader: Callable[[str], dict],
) -> None:
    """Worker не получает ссылок на приложение или виджеты."""
    try:
        payload = loader(slide_id)
        messages.put(("data", slide_id, payload))
    except Exception as exc:
        messages.put(("error", slide_id, f"{type(exc).__name__}: {exc}"))
    finally:
        messages.put(("done", slide_id, None))


class Slide(ctk.CTkFrame):

    def __init__(self, master: ctk.CTkFrame, title: str, kind: str) -> None:
        super().__init__(master)
        self.kind = kind

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            self,
            text=title,
            font=ctk.CTkFont(size=24, weight="bold"),
        ).grid(row=0, column=0, padx=24, pady=(24, 12), sticky="w")

        self.placeholder = ctk.CTkLabel(
            self,
            text="Загрузка...",
            font=ctk.CTkFont(size=16),
            wraplength=740,
            justify="left",
        )
        self.placeholder.grid(row=1, column=0, padx=24, pady=12, sticky="w")

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=2,
                          column=0,
                          padx=24,
                          pady=(0, 24),
                          sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)

        self.data_title = ctk.CTkLabel(
            self.content,
            text="",
            font=ctk.CTkFont(size=18, weight="bold"),
            anchor="w",
        )
        self.data_title.grid(row=0, column=0, pady=(0, 12), sticky="ew")

        self.textbox: ctk.CTkTextbox | None = None
        self.data_label: ctk.CTkLabel | None = None
        self.progress: ctk.CTkProgressBar | None = None
        self.progress_label: ctk.CTkLabel | None = None

        if kind == "textbox":
            self.content.grid_rowconfigure(1, weight=1)
            self.textbox = ctk.CTkTextbox(self.content, wrap="word")
            self.textbox.grid(row=1, column=0, sticky="nsew")
            self.textbox.configure(state="disabled")
        else:
            self.data_label = ctk.CTkLabel(
                self.content,
                text="",
                wraplength=740,
                justify="left",
                anchor="nw",
                font=ctk.CTkFont(size=16),
            )
            self.data_label.grid(row=1, column=0, sticky="ew")

            if kind == "progressbar":
                self.progress = ctk.CTkProgressBar(self.content,
                                                   mode="determinate")
                self.progress.set(0)
                self.progress.grid(row=2, column=0, pady=(24, 8), sticky="ew")
                self.progress_label = ctk.CTkLabel(self.content, text="")
                self.progress_label.grid(row=3, column=0, sticky="w")

        self.content.grid_remove()

    def show_loading(self) -> None:
        self.content.grid_remove()
        self.placeholder.configure(
            text="Загрузка...",
            text_color=("gray40", "gray70"),
        )
        self.placeholder.grid()

    def show_error(self, error_text: str) -> None:
        self.content.grid_remove()
        self.placeholder.configure(
            text=f"Ошибка загрузки:\n{error_text}",
            text_color=("#B42318", "#FF8A80"),
        )
        self.placeholder.grid()

    def render_data(self, payload: Payload) -> None:
        title = str(payload.get("title", "Данные загружены"))
        text = str(payload.get("text", ""))
        progress = None

        if self.progress is not None:
            progress = max(0.0, min(1.0, float(payload.get("progress", 0))))

        self.data_title.configure(text=title)

        if self.textbox is not None:
            self.textbox.configure(state="normal")
            self.textbox.delete("1.0", "end")
            self.textbox.insert("1.0", text)
            self.textbox.configure(state="disabled")

        if self.data_label is not None:
            self.data_label.configure(text=text)

        if self.progress is not None and progress is not None:
            self.progress.set(progress)
            if self.progress_label is not None:
                self.progress_label.configure(text=f"{progress:.0%}")

        self.placeholder.grid_remove()
        self.content.grid()


class App(ctk.CTk):

    POLL_INTERVAL_MS = 100
    MAX_MESSAGES_PER_POLL = 100

    def __init__(self) -> None:
        super().__init__()
        self.title("Поэтапная загрузка данных")
        self.geometry("900x600")
        self.minsize(700, 450)

        self._messages: queue.Queue[Message] = queue.Queue()
        self._loading: set[str] = set()
        self._states = {slide_id: "pending" for slide_id, _, _ in SLIDES}
        self._current_index = 0
        self._closing = False
        self._poll_job: str | None = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self)
        header.grid(row=0, column=0, padx=16, pady=(16, 8), sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        self.stage_title = ctk.CTkLabel(header,
                                        text="",
                                        font=ctk.CTkFont(size=20,
                                                         weight="bold"))
        self.stage_title.grid(row=0, column=0, padx=16, pady=16, sticky="w")

        self.slide_indicator = ctk.CTkLabel(header, text="")
        self.slide_indicator.grid(row=0,
                                  column=1,
                                  padx=16,
                                  pady=16,
                                  sticky="e")

        self.slide_container = ctk.CTkFrame(self, fg_color="transparent")
        self.slide_container.grid(row=1,
                                  column=0,
                                  padx=16,
                                  pady=8,
                                  sticky="nsew")
        self.slide_container.grid_rowconfigure(0, weight=1)
        self.slide_container.grid_columnconfigure(0, weight=1)

        # Все слайды создаются один раз; переключение — только tkraise().
        self.slides: dict[str, Slide] = {}
        for slide_id, title, kind in SLIDES:
            slide = Slide(self.slide_container, title, kind)
            slide.grid(row=0, column=0, sticky="nsew")
            self.slides[slide_id] = slide

        footer = ctk.CTkFrame(self)
        footer.grid(row=2, column=0, padx=16, pady=(8, 16), sticky="ew")
        footer.grid_columnconfigure(1, weight=1)

        self.back_button = ctk.CTkButton(footer,
                                         text="Назад",
                                         width=110,
                                         command=self._go_back)
        self.back_button.grid(row=0, column=0, padx=12, pady=12)

        self.refresh_button = ctk.CTkButton(footer,
                                            text="Обновить данные",
                                            command=self._refresh_current)
        self.refresh_button.grid(row=0, column=1, padx=12, pady=12)

        self.next_button = ctk.CTkButton(footer,
                                         text="Далее",
                                         width=110,
                                         command=self._go_next)
        self.next_button.grid(row=0, column=2, padx=12, pady=12)

        self.status_label = ctk.CTkLabel(footer, text="", anchor="w")
        self.status_label.grid(
            row=1,
            column=0,
            columnspan=3,
            padx=12,
            pady=(0, 12),
            sticky="ew",
        )

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._show_slide(0)
        self._poll_job = self.after(100, self._poll_queue)

        for slide_id, _, _ in SLIDES:
            self.start_loading(slide_id)

    def start_loading(self, slide_id: str) -> None:
        """Хук запуска загрузки; вызывается только из главного потока."""
        if self._closing or slide_id in self._loading:
            return
        if slide_id not in self.slides:
            raise ValueError(f"Неизвестный слайд: {slide_id}")

        self._loading.add(slide_id)
        self._states[slide_id] = "loading"
        self.slides[slide_id].show_loading()
        self._update_status()

        threading.Thread(
            target=loading_worker,
            args=(slide_id, self._messages, fetch_data),
            name=f"loader-{slide_id}",
            daemon=True,
        ).start()

    def _apply_data(self, slide_id: str, payload: dict) -> None:
        """Хук отображения результата; выполняется в главном потоке."""
        self.slides[slide_id].render_data(payload)
        self._states[slide_id] = "ready"

    def _apply_error(self, slide_id: str, error_text: str) -> None:
        self.slides[slide_id].show_error(error_text)
        self._states[slide_id] = "error"

    def _poll_queue(self) -> None:
        if self._closing:
            return

        self._poll_job = None
        try:
            # Ограничение сохраняет отзывчивость при большой очереди.
            for _ in range(self.MAX_MESSAGES_PER_POLL):
                try:
                    event, slide_id, payload = self._messages.get_nowait()
                except queue.Empty:
                    break

                if slide_id not in self.slides:
                    continue

                if event == "data":
                    try:
                        if not isinstance(payload, dict):
                            raise TypeError("Ожидался словарь с данными")
                        self._apply_data(slide_id, payload)
                    except Exception as exc:
                        self._apply_error(
                            slide_id,
                            f"Ошибка отображения: {type(exc).__name__}: {exc}",
                        )
                elif event == "error":
                    self._apply_error(slide_id, str(payload))
                elif event == "done":
                    self._loading.discard(slide_id)
                    if self._states[slide_id] == "loading":
                        self._apply_error(slide_id,
                                          "Загрузка не вернула данные")

            self._update_status()
        finally:
            if not self._closing:
                self._poll_job = self.after(self.POLL_INTERVAL_MS,
                                            self._poll_queue)

    def _show_slide(self, index: int) -> None:
        if not 0 <= index < len(SLIDES):
            return

        self._current_index = index
        slide_id, title, _ = SLIDES[index]
        self.slides[slide_id].tkraise()
        self.stage_title.configure(text=title)
        self.slide_indicator.configure(
            text=f"Слайд {index + 1} из {len(SLIDES)}")
        self.back_button.configure(
            state="disabled" if index == 0 else "normal")
        self.next_button.configure(state="disabled" if index == len(SLIDES) -
                                   1 else "normal")
        self._update_status()

    def _go_back(self) -> None:
        self._show_slide(self._current_index - 1)

    def _go_next(self) -> None:
        self._show_slide(self._current_index + 1)

    def _refresh_current(self) -> None:
        self.start_loading(SLIDES[self._current_index][0])

    def _update_status(self) -> None:
        slide_id = SLIDES[self._current_index][0]
        labels = {
            "pending": "Ожидание загрузки",
            "loading": "Загрузка...",
            "ready": "Данные готовы",
            "error": "Ошибка загрузки",
        }
        ready = sum(state == "ready" for state in self._states.values())
        self.status_label.configure(
            text=(f"{labels[self._states[slide_id]]}  •  "
                  f"Готово: {ready}/{len(SLIDES)}  •  "
                  f"Активных загрузок: {len(self._loading)}"))
        self.refresh_button.configure(
            state="disabled" if slide_id in self._loading else "normal")

    def _on_close(self) -> None:
        self._closing = True
        if self._poll_job is not None:
            self.after_cancel(self._poll_job)
            self._poll_job = None
        # Daemon-потоки не удерживают процесс; join() не блокирует GUI.
        self.destroy()


if __name__ == "__main__":
    ctk.set_appearance_mode("System")
    ctk.set_default_color_theme("blue")
    app = App()
    app.mainloop()
from typing import Any, Callable, Literal
import customtkinter as ctk
from PIL import Image

from ui.models import Field, SlideSpec

WRAP_DEBOUNCE_MS = 60
WRAP_MIN_WIDTH = 320
WRAP_RESERVED_PX = 120

State = Literal["idle", "loading", "data", "error"]
STATE_IDLE: State = "idle"  # слайд ещё ни разу не запрашивался
STATE_LOADING: State = "loading"
STATE_DATA: State = "data"
STATE_ERROR: State = "error"


class SlideView(ctk.CTkFrame):
    """Один слайд: placeholder загрузки и область данных по self.spec.fields."""

    def __init__(self, master: Any, spec: SlideSpec) -> None:
        super().__init__(master, corner_radius=12)
        self.spec = spec
        self.state: State = STATE_IDLE

        self._wrap_labels: list[ctk.CTkLabel] = []
        self._renderers: dict[Field, Callable[[Any], None]] = {}

        self.value_label: ctk.CTkLabel | None = None
        self.detail_label: ctk.CTkLabel | None = None
        self.textbox: ctk.CTkTextbox | None = None
        self.progress: ctk.CTkProgressBar | None = None
        self.progress_label: ctk.CTkLabel | None = None
        self.image_label: ctk.CTkLabel | None = None

        # Изображение: PIL-источник + CTkImage, чью ссылку обязательно держим,
        # иначе Tk потеряет картинку после сборки мусора.
        self._image_source: Image.Image | None = None
        self._ctk_image: ctk.CTkImage | None = None
        self._image_size: tuple[int, int] | None = None
        self._fit_job: Any = None
        self._fit_retries = 0

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_header()

        # placeholder и контент делят одну ячейку: переключаем grid / grid_remove.
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 20))
        self.body.grid_columnconfigure(0, weight=1)
        self.body.grid_rowconfigure(0, weight=1)

        self.placeholder = self._build_placeholder()
        self.placeholder.grid(row=0, column=0, sticky="nsew")
        # До первого запроса прогресс-бар не нужен: слайд ещё не грузится.
        self.placeholder_bar.grid_remove()

        self.content = self._build_content()
        # content пока не gridded — покажем при получении данных

    # ---------- построение ----------

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text=self.spec.title,
            anchor="w",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).grid(row=0, column=0, sticky="ew")

        ctk.CTkLabel(
            header,
            text=self.spec.hint,
            anchor="w",
            justify="left",
            text_color=("gray30", "gray70"),
        ).grid(row=1, column=0, sticky="ew")

    def _build_placeholder(self) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(self.body, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)

        self.placeholder_label = ctk.CTkLabel(
            frame,
            text="Данные ещё не запрошены.",
            anchor="w",
            justify="left",
            wraplength=WRAP_MIN_WIDTH * 2,
            font=ctk.CTkFont(size=16),
        )
        self.placeholder_label.grid(row=0, column=0, sticky="ew", pady=(8, 12))
        self._wrap_labels.append(self.placeholder_label)

        self.placeholder_bar = ctk.CTkProgressBar(frame,
                                                  mode="indeterminate",
                                                  height=8)
        self.placeholder_bar.grid(row=1, column=0, sticky="ew")

        self.placeholder_hint = ctk.CTkLabel(
            frame,
            text="Слайды можно листать — данные появятся сами.",
            anchor="w",
            justify="left",
            wraplength=WRAP_MIN_WIDTH * 2,
            text_color=("gray40", "gray60"),
        )
        self.placeholder_hint.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        self._wrap_labels.append(self.placeholder_hint)

        return frame

    def _build_content(self) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(self.body, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        row = 0

        for field in self.spec.fields:
            match field:
                case "title":
                    self.value_label = self._make_label(frame, row, bold=True)
                    self._renderers["title"] = self._render_title
                    row += 1
                case "text":
                    self.detail_label = self._make_label(frame, row)
                    self._renderers["text"] = self._render_text
                    row += 1
                case "body":
                    self.textbox = ctk.CTkTextbox(frame,
                                                  height=180,
                                                  wrap="word")
                    self.textbox.grid(row=row,
                                      column=0,
                                      sticky="nsew",
                                      pady=(12, 0))
                    self.textbox.configure(state="disabled")
                    frame.grid_rowconfigure(row, weight=1)
                    self._renderers["body"] = self._render_body
                    row += 1
                case "progress":
                    self.progress = ctk.CTkProgressBar(frame, height=14)
                    self.progress.set(0)
                    self.progress.grid(row=row,
                                       column=0,
                                       sticky="ew",
                                       pady=(14, 6))
                    row += 1

                    self.progress_label = ctk.CTkLabel(
                        frame,
                        text="—",
                        anchor="w",
                        text_color=("gray30", "gray70"),
                    )
                    self.progress_label.grid(row=row, column=0, sticky="ew")
                    self._renderers["progress"] = self._render_progress
                    row += 1
                case "image":
                    self.image_label = ctk.CTkLabel(
                        frame,
                        text="",
                        anchor="center",
                        height=200,
                    )
                    self.image_label.grid(row=row,
                                          column=0,
                                          sticky="nsew",
                                          pady=(12, 0))
                    # Изображению отдаём больше свободного места, чем body.
                    frame.grid_rowconfigure(row, weight=2)
                    self._renderers["image"] = self._render_image
                    row += 1

        return frame

    def _make_label(self,
                    parent: ctk.CTkFrame,
                    row: int,
                    *,
                    bold: bool = False) -> ctk.CTkLabel:
        label = ctk.CTkLabel(
            parent,
            text="",
            anchor="w",
            justify="left",
            wraplength=WRAP_MIN_WIDTH * 2,
            font=ctk.CTkFont(size=18, weight="bold") if bold else ctk.CTkFont(
                size=14),
        )
        label.grid(row=row, column=0, sticky="ew", pady=(0, 6))
        self._wrap_labels.append(label)
        return label

    # ---------- рендер полей ----------

    def _render_title(self, value: Any) -> None:
        if self.value_label is not None:
            self.value_label.configure(
                text="" if value is None else str(value))

    def _render_text(self, value: Any) -> None:
        if self.detail_label is not None:
            self.detail_label.configure(
                text="" if value is None else str(value))

    def _render_body(self, value: Any) -> None:
        if self.textbox is None:
            return
        self.textbox.configure(state="normal")
        self.textbox.delete("1.0", "end")
        self.textbox.insert("1.0", "" if value is None else str(value))
        self.textbox.configure(state="disabled")

    def _render_progress(self, value: Any) -> None:
        if self.progress is None or self.progress_label is None:
            return
        try:
            ratio = float(value)
        except (TypeError, ValueError):
            ratio = 0.0
        ratio = min(1.0, max(0.0, ratio))
        self.progress.set(ratio)
        self.progress_label.configure(text=f"{ratio * 100:.0f}%")

    def _render_image(self, value: Any) -> None:
        """PIL.Image из payload -> CTkImage. Только главный поток."""
        if self.image_label is None:
            return
        if not isinstance(value, Image.Image):
            self._reset_image()
            return

        self._cancel_fit_job()
        self._fit_retries = 0
        self._image_source = value
        self._image_size = None
        self.image_label.configure(text="", text_color=("gray10", "gray90"))
        self._fit_image()

    def _fit_image(self) -> None:
        """Подогнать изображение под текущую геометрию ярлыка."""
        self._fit_job = None
        if self.state != STATE_DATA:
            return  # контент скрыт (loading/error) — подгонять нечего
        if self.image_label is None or self._image_source is None:
            return

        width = self.image_label.winfo_width()
        height = self.image_label.winfo_height()
        if width <= 1 or height <= 1:
            # Виджет ещё не размечен: даём Tk посчитать геометрию и повторяем.
            if self._fit_retries < 20:
                self._fit_retries += 1
                self._fit_job = self.after(50, self._fit_image)
                return
            width = width if width > 1 else WRAP_MIN_WIDTH * 2
            height = height if height > 1 else int(width * 0.6)
        self._fit_retries = 0

        size = (max(1, width - 8), max(1, height - 8))
        if self._ctk_image is not None and self._image_size == size:
            return
        self._image_size = size
        # Ссылку храним в self._ctk_image: без неё Tk покажет пустое место.
        self._ctk_image = ctk.CTkImage(
            light_image=self._image_source,
            dark_image=self._image_source,
            size=size,
        )
        self.image_label.configure(image=self._ctk_image)

    def _cancel_fit_job(self) -> None:
        if self._fit_job is not None:
            try:
                self.after_cancel(self._fit_job)
            except Exception:
                pass
            self._fit_job = None

    def _reset_image(self) -> None:
        self._cancel_fit_job()
        self._image_source = None
        self._ctk_image = None
        self._image_size = None
        self._fit_retries = 0
        if self.image_label is not None:
            # В CTk configure(image=None) не очищает Tk-картинку, а "" — очищает.
            self.image_label.configure(
                image="",
                text="Изображение не приложено",
                text_color=("gray40", "gray60"),
            )

    # ---------- состояния (только главный поток) ----------

    def show_loading(self) -> None:
        self.state = STATE_LOADING
        self.content.grid_remove()
        self.placeholder.grid()
        self.placeholder_label.configure(text="Загрузка...",
                                         text_color=("gray10", "gray90"))
        self.placeholder_hint.grid()
        self.placeholder_bar.grid()
        self.placeholder_bar.stop()
        self.placeholder_bar.start()

    def show_error(self, text: str) -> None:
        self.state = STATE_ERROR
        self.content.grid_remove()
        self.placeholder.grid()
        self.placeholder_bar.stop()
        self.placeholder_bar.grid_remove()
        self.placeholder_hint.grid_remove()
        self.placeholder_label.configure(
            text=f"Не удалось загрузить данные:\n{text}",
            text_color=("#B00020", "#FF7A7A"),
        )

    def apply_data(self, payload: dict[str, Any]) -> None:
        """payload уже прошёл validate_payload(); рендеры дополнительно защищены."""
        self.state = STATE_DATA
        self.placeholder_bar.stop()
        self.placeholder.grid_remove()
        self.content.grid(row=0, column=0, sticky="nsew")

        for field, render in self._renderers.items():
            render(payload.get(field))

    def set_wraplength(self, width: int) -> None:
        wraplength = max(WRAP_MIN_WIDTH, int(width))
        for label in self._wrap_labels:
            label.configure(wraplength=wraplength)
        # Ширина окна изменилась — пережимаем картинку под новый размер.
        self._fit_image()


class SlideDeck(ctk.CTkFrame):
    """Все слайды сразу в одной ячейке grid. Переключение — только tkraise()."""

    def __init__(self, master: Any, specs: tuple[SlideSpec, ...]) -> None:
        super().__init__(master, fg_color="transparent", corner_radius=0)
        if not specs:
            raise ValueError("SlideDeck: нужен хотя бы один слайд")

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._order: tuple[str, ...] = tuple(spec.slide_id for spec in specs)
        if len(set(self._order)) != len(self._order):
            raise ValueError("SlideDeck: slide_id должны быть уникальны")

        self._views: dict[str, SlideView] = {}
        self._index = 0

        for spec in specs:
            view = SlideView(self, spec)
            view.grid(row=0, column=0, sticky="nsew")
            self._views[spec.slide_id] = view

        self.raise_current()

    @property
    def order(self) -> tuple[str, ...]:
        return self._order

    @property
    def count(self) -> int:
        return len(self._order)

    @property
    def index(self) -> int:
        return self._index

    @property
    def current_id(self) -> str:
        return self._order[self._index]

    @property
    def current_view(self) -> SlideView:
        return self._views[self.current_id]

    def get(self, slide_id: str) -> SlideView | None:
        return self._views.get(slide_id)

    def can_go_prev(self) -> bool:
        return self._index > 0

    def can_go_next(self) -> bool:
        return self._index < len(self._order) - 1

    def go_prev(self) -> bool:
        if not self.can_go_prev():
            return False
        self._index -= 1
        self.raise_current()
        return True

    def go_next(self) -> bool:
        if not self.can_go_next():
            return False
        self._index += 1
        self.raise_current()
        return True

    def raise_current(self) -> None:
        self._views[self.current_id].tkraise()

    def set_wraplength(self, width: int) -> None:
        for view in self._views.values():
            view.set_wraplength(width)

    def count_by_state(self) -> dict[State, int]:
        stats: dict[State, int] = {
            STATE_IDLE: 0,
            STATE_LOADING: 0,
            STATE_DATA: 0,
            STATE_ERROR: 0,
        }
        for view in self._views.values():
            stats[view.state] += 1
        return stats


__all__ = [
    "SlideDeck", "SlideView", "STATE_DATA", "STATE_ERROR", "STATE_IDLE",
    "STATE_LOADING", "WRAP_DEBOUNCE_MS", "WRAP_RESERVED_PX", "WRAP_MIN_WIDTH"
]

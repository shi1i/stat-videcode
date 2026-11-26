from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable, Literal

import customtkinter as ctk
import tkinter as tk
from PIL import Image

from ui.config_draft import ConfigDraft
from ui.config_forms import CONFIG_FORMS_BY_ID, ConfigFormSpec, FormControl
from ui.models import Field, SlideSpec

WRAP_DEBOUNCE_MS = 60
WRAP_MIN_WIDTH = 320
WRAP_RESERVED_PX = 120

State = Literal["idle", "loading", "data", "error"]
STATE_IDLE: State = "idle"  # слайд ещё ни разу не запрашивался
STATE_LOADING: State = "loading"
STATE_DATA: State = "data"
STATE_ERROR: State = "error"


def _format_number(value: Any) -> str:
    """Компактное представление числа для поля ввода."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number.is_integer():
        return str(int(number))
    return f"{number:g}"


@dataclass
class _Binding:
    """Связка декларации контрола с его Tk-виджетами."""

    control: FormControl
    container: ctk.CTkFrame
    var: tk.Variable
    entry: ctk.CTkEntry | None = None
    optional_var: tk.BooleanVar | None = None
    error_label: ctk.CTkLabel | None = None


class ConfigFormView(ctk.CTkFrame):
    """Слайд-форма: контролы по декларациям ``ui.config_forms``.

    Значения пишутся в общий ``ConfigDraft`` при ``collect()``; итоговую
    валидацию делает ``ConfigDraft`` через pydantic-модель ``Config``.
    """

    def __init__(
        self,
        master: Any,
        spec: SlideSpec,
        form_spec: ConfigFormSpec,
        draft: ConfigDraft,
    ) -> None:
        super().__init__(master, corner_radius=12)
        self.spec = spec
        self.form_spec = form_spec
        self.draft = draft
        # Форма всегда «готова»: данные для неё не запрашиваются у провайдера.
        self.state: State = STATE_DATA

        self._wrap_labels: list[ctk.CTkLabel] = []
        self._bindings: dict[str, _Binding] = {}
        self.on_change: Callable[[], None] | None = None
        self.preview_box: ctk.CTkTextbox | None = None
        self._suppress_change = False
        self._wraplength: int | None = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_header()

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.grid(row=1,
                         column=0,
                         sticky="nsew",
                         padx=20,
                         pady=(0, 8))
        self.scroll.grid_columnconfigure(1, weight=1)

        self.message_label = ctk.CTkLabel(
            self,
            text="",
            anchor="w",
            justify="left",
            wraplength=WRAP_MIN_WIDTH * 2,
            text_color=("gray30", "gray70"),
        )
        self.message_label.grid(row=2,
                                column=0,
                                sticky="ew",
                                padx=20,
                                pady=(0, 16))
        self._wrap_labels.append(self.message_label)

        for row, control in enumerate(form_spec.controls):
            self._build_control(control, row)

        if form_spec.show_preview:
            preview_row = len(form_spec.controls)
            preview_label = ctk.CTkLabel(
                self.scroll,
                text="JSON конфигурации (только для чтения)",
                anchor="w",
                justify="left",
                text_color=("gray30", "gray70"),
            )
            preview_label.grid(row=preview_row,
                               column=0,
                               columnspan=2,
                               sticky="ew",
                               pady=(8, 4))
            self._wrap_labels.append(preview_label)

            self.preview_box = ctk.CTkTextbox(self.scroll,
                                              height=200,
                                              wrap="none")
            self.preview_box.grid(row=preview_row + 1,
                                  column=0,
                                  columnspan=2,
                                  sticky="ew")
            self.preview_box.configure(state="disabled")

        self.reset_from_draft()
        self._bind_visibility()

    # ---------- построение ----------

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))
        header.grid_columnconfigure(0, weight=1)

        title = ctk.CTkLabel(
            header,
            text=self.spec.title,
            anchor="w",
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        title.grid(row=0, column=0, sticky="ew")

        hint = ctk.CTkLabel(
            header,
            text=self.spec.hint,
            anchor="w",
            justify="left",
            text_color=("gray30", "gray70"),
        )
        hint.grid(row=1, column=0, sticky="ew")
        self._wrap_labels.extend((title, hint))

    def _build_control(self, control: FormControl, row: int) -> None:
        container = ctk.CTkFrame(self.scroll, fg_color="transparent")
        container.grid(row=row,
                       column=0,
                       columnspan=2,
                       sticky="ew",
                       pady=(0, 10))
        container.grid_columnconfigure(1, weight=1)

        binding: _Binding
        if control.kind == "bool":
            var = tk.BooleanVar(value=False)
            ctk.CTkCheckBox(
                container,
                text=control.label,
                variable=var,
                onvalue=True,
                offvalue=False,
            ).grid(row=0, column=0, columnspan=2, sticky="w")
            binding = _Binding(control, container, var)
        elif control.kind == "choice":
            label = ctk.CTkLabel(container, text=control.label, anchor="w")
            label.grid(row=0, column=0, sticky="w", padx=(0, 12))
            self._wrap_labels.append(label)

            var = tk.StringVar(
                value=control.options[0] if control.options else "")
            ctk.CTkOptionMenu(
                container,
                values=list(control.options),
                variable=var,
            ).grid(row=0, column=1, sticky="ew")
            binding = _Binding(control, container, var)
        else:
            label = ctk.CTkLabel(container, text=control.label, anchor="w")
            label.grid(row=0, column=0, sticky="w", padx=(0, 12))
            self._wrap_labels.append(label)

            var = tk.StringVar()
            entry = ctk.CTkEntry(container, textvariable=var)
            entry.grid(row=0, column=1, sticky="ew")
            binding = _Binding(control, container, var, entry=entry)

            if control.kind in ("optional_int", "optional_float"):
                optional_var = tk.BooleanVar(value=False)
                ctk.CTkCheckBox(
                    container,
                    text="не задавать (null)",
                    variable=optional_var,
                    command=lambda key=control.key: self._on_optional_toggle(
                        key),
                ).grid(row=1, column=1, sticky="w", pady=(4, 0))
                binding.optional_var = optional_var

        next_row = 1
        if control.kind in ("optional_int", "optional_float"):
            next_row = 2
        if control.hint:
            hint = ctk.CTkLabel(
                container,
                text=control.hint,
                anchor="w",
                justify="left",
                wraplength=WRAP_MIN_WIDTH * 2,
                text_color=("gray40", "gray60"),
            )
            hint.grid(row=next_row,
                      column=0,
                      columnspan=2,
                      sticky="ew",
                      pady=(4, 0))
            self._wrap_labels.append(hint)
            next_row += 1

        error = ctk.CTkLabel(
            container,
            text="",
            anchor="w",
            justify="left",
            wraplength=WRAP_MIN_WIDTH * 2,
            text_color=("#B00020", "#FF7A7A"),
        )
        error.grid(row=next_row,
                   column=0,
                   columnspan=2,
                   sticky="ew",
                   pady=(2, 0))
        self._wrap_labels.append(error)
        binding.error_label = error

        self._bindings[control.key] = binding

    # ---------- значения ----------

    def reset_from_draft(self) -> None:
        """Показывает в контролах текущие значения общего черновика."""
        self._suppress_change = True
        try:
            for key, binding in self._bindings.items():
                value = self.draft.get(key)
                control = binding.control
                if control.kind == "bool":
                    binding.var.set(bool(value))
                elif control.kind == "choice":
                    if value is None:
                        value = control.options[0] if control.options else ""
                    binding.var.set(str(value))
                elif control.kind in ("optional_int", "optional_float"):
                    is_null = value is None
                    if binding.optional_var is not None:
                        binding.optional_var.set(is_null)
                    binding.var.set("" if is_null else _format_number(value))
                    if binding.entry is not None:
                        binding.entry.configure(
                            state="disabled" if is_null else "normal")
                elif control.kind == "floats":
                    if isinstance(value, (list, tuple)):
                        binding.var.set(", ".join(
                            _format_number(item) for item in value))
                    else:
                        binding.var.set("")
                else:
                    binding.var.set("" if value is None else str(value))
        finally:
            self._suppress_change = False
        self.clear_errors()
        self.show_message("")
        self._sync_visibility()

    def collect(
        self,
        draft: ConfigDraft,
        *,
        show_errors: bool = True,
    ) -> dict[str, str]:
        """Переносит значения формы в общий черновик, возвращая ошибки полей."""
        errors: dict[str, str] = {}
        for key, binding in self._bindings.items():
            if not self._is_visible(binding.control):
                if binding.control.kind in ("floats", "optional_int",
                                            "optional_float"):
                    draft.set(key, None)
                continue
            try:
                value = self._read(binding)
            except ValueError as exc:
                errors[key] = str(exc)
                continue
            draft.set(key, value)
            self.draft.set(key, value)

        if show_errors:
            self.show_errors(errors)
        return errors

    def _read(self, binding: _Binding) -> Any:
        control = binding.control
        var = binding.var

        if control.kind == "bool":
            return bool(var.get())

        if control.kind == "choice":
            return str(var.get())

        if control.kind == "text":
            text = str(var.get()).strip()
            if not text:
                raise ValueError("поле не может быть пустым")
            if control.max_length is not None and len(
                    text) > control.max_length:
                raise ValueError(
                    f"не длиннее {control.max_length} символов")
            return text

        if control.kind == "floats":
            raw = str(var.get()).strip()
            if not raw:
                raise ValueError("укажите границы через запятую")
            parts = [
                part.strip() for part in raw.replace(";", ",").split(",")
                if part.strip()
            ]
            try:
                values = [float(part.replace(",", ".")) for part in parts]
            except ValueError as exc:
                raise ValueError("границы должны быть числами") from exc
            if len(values) < 2:
                raise ValueError("нужно минимум 2 границы")
            if any(right <= left
                   for left, right in zip(values, values[1:])):
                raise ValueError("границы должны строго возрастать")
            return values

        if control.kind in ("optional_int", "optional_float"):
            if binding.optional_var is not None and binding.optional_var.get():
                return None

        raw = str(var.get()).strip()
        if not raw:
            raise ValueError("укажите число")
        if control.kind in ("int", "optional_int"):
            try:
                number = int(raw)
            except ValueError as exc:
                raise ValueError("должно быть целым числом") from exc
            self._check_bounds(control, number)
            return number

        try:
            number = float(raw.replace(",", "."))
        except ValueError as exc:
            raise ValueError("должно быть числом") from exc
        self._check_bounds(control, number)
        return number

    @staticmethod
    def _check_bounds(control: FormControl, value: float) -> None:
        if control.minimum is not None:
            if control.min_exclusive and value <= control.minimum:
                raise ValueError(
                    f"должно быть больше {_format_number(control.minimum)}")
            if not control.min_exclusive and value < control.minimum:
                raise ValueError(
                    f"должно быть не меньше {_format_number(control.minimum)}")
        if control.maximum is not None:
            if control.max_exclusive and value >= control.maximum:
                raise ValueError(
                    f"должно быть меньше {_format_number(control.maximum)}")
            if not control.max_exclusive and value > control.maximum:
                raise ValueError(
                    f"должно быть не больше {_format_number(control.maximum)}")

    def _on_optional_toggle(self, key: str) -> None:
        binding = self._bindings.get(key)
        if binding is None or binding.entry is None:
            return
        optional_var = binding.optional_var
        is_null = bool(optional_var.get()) if optional_var is not None else False
        binding.entry.configure(state="disabled" if is_null else "normal")
        self._notify_change()

    # ---------- видимость ----------

    def _bind_visibility(self) -> None:
        for binding in self._bindings.values():
            binding.var.trace_add("write",
                                  lambda *_args: self._notify_change())
            show_if = binding.control.show_if
            if show_if is None:
                continue
            source = self._bindings.get(show_if[0])
            if source is not None:
                source.var.trace_add("write",
                                     lambda *_args: self._sync_visibility())

    def _notify_change(self) -> None:
        if self._suppress_change:
            return
        self._sync_visibility()
        if self.on_change is not None:
            self.on_change()

    def _is_visible(self, control: FormControl) -> bool:
        show_if = control.show_if
        if show_if is None:
            return True
        source = self._bindings.get(show_if[0])
        if source is None:
            return True
        allowed = {str(value) for value in show_if[1]}
        return str(source.var.get()) in allowed

    def _sync_visibility(self) -> None:
        for binding in self._bindings.values():
            if self._is_visible(binding.control):
                binding.container.grid()
            else:
                binding.container.grid_remove()

    # ---------- ошибки и сервис ----------

    def _error_for(self, key: str, errors: dict[str, str]) -> str:
        if key in errors:
            return errors[key]
        for error_key, message in errors.items():
            if key.startswith(f"{error_key}.") or error_key.startswith(
                    f"{key}."):
                return message
        return ""

    def has_errors(self, errors: dict[str, str]) -> bool:
        return any(self._error_for(key, errors)
                   for key in self._bindings)

    def show_errors(self, errors: dict[str, str]) -> None:
        """Показывает ошибки рядом с контролами; лишние — в общей строке."""
        self.clear_errors()
        matched = False
        for key, binding in self._bindings.items():
            message = self._error_for(key, errors)
            if message and binding.error_label is not None:
                binding.error_label.configure(text=message)
                matched = True
        if errors and not matched:
            self.show_message("Проверьте значения полей.", error=True)
        else:
            self.show_message("")

    def clear_errors(self) -> None:
        for binding in self._bindings.values():
            if binding.error_label is not None:
                binding.error_label.configure(text="")

    def show_message(self, text: str, *, error: bool = False) -> None:
        color = ("#B00020", "#FF7A7A") if error else ("gray30", "gray70")
        self.message_label.configure(text=text, text_color=color)

    def refresh_preview(self, raw_json: str) -> None:
        """Обновляет read-only JSON-preview, если он есть на слайде."""
        if self.preview_box is None:
            return
        self.preview_box.configure(state="normal")
        self.preview_box.delete("1.0", "end")
        self.preview_box.insert("1.0", raw_json)
        self.preview_box.configure(state="disabled")

    def set_wraplength(self, width: int) -> None:
        wraplength = max(WRAP_MIN_WIDTH, int(width))
        if wraplength == self._wraplength:
            return  # ширина не изменилась — не трогаем Tk-виджеты
        self._wraplength = wraplength
        for label in self._wrap_labels:
            label.configure(wraplength=wraplength)

    def refresh_geometry(self, width: int) -> None:
        """Обновляет перенос текста под новую ширину окна."""
        self.set_wraplength(width)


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
        self._wraplength: int | None = None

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

    def reset(self) -> None:
        """Возвращает слайд в исходное состояние «данные не запрошены»."""
        self.state = STATE_IDLE
        self._reset_image()
        self.content.grid_remove()
        self.placeholder.grid()
        self.placeholder_bar.stop()
        self.placeholder_bar.grid_remove()
        self.placeholder_hint.grid()
        self.placeholder_label.configure(text="Данные ещё не запрошены.",
                                         text_color=("gray10", "gray90"))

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
        if wraplength == self._wraplength:
            return  # ширина не изменилась — не трогаем Tk-виджеты
        self._wraplength = wraplength
        for label in self._wrap_labels:
            label.configure(wraplength=wraplength)

    def refresh_geometry(self, width: int) -> None:
        """Перенос текста + пережатие картинки под новый размер окна.

        Картинку пережимаем здесь, а не в set_wraplength: смена только высоты
        окна не меняет wraplength, но должна менять размер изображения.
        """
        self.set_wraplength(width)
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

        has_forms = any(spec.kind == "form" for spec in specs)
        self.config_draft: ConfigDraft | None = (
            ConfigDraft() if has_forms else None)

        self._views: dict[str, SlideView | ConfigFormView] = {}
        self._form_views: dict[str, ConfigFormView] = {}
        self._index = 0
        self._wrap_width: int | None = None

        for spec in specs:
            view: SlideView | ConfigFormView
            if spec.kind == "form":
                form_spec = CONFIG_FORMS_BY_ID.get(spec.slide_id)
                if form_spec is None:
                    raise ValueError(
                        f"SlideDeck: нет декларации формы {spec.slide_id!r}")
                if self.config_draft is None:
                    raise RuntimeError("SlideDeck: не создан ConfigDraft")
                view = ConfigFormView(self, spec, form_spec,
                                      self.config_draft)
                self._form_views[spec.slide_id] = view
            else:
                view = SlideView(self, spec)
            view.grid(row=0, column=0, sticky="nsew")
            self._views[spec.slide_id] = view

        for view in self._form_views.values():
            view.on_change = self.refresh_config_preview
        self.refresh_config_preview()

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
    def current_view(self) -> SlideView | ConfigFormView:
        return self._views[self.current_id]

    def get(self, slide_id: str) -> SlideView | ConfigFormView | None:
        return self._views.get(slide_id)

    def is_form(self, slide_id: str) -> bool:
        return slide_id in self._form_views

    @property
    def current_is_form(self) -> bool:
        return self.current_id in self._form_views

    def first_data_id(self) -> str | None:
        for slide_id in self._order:
            if slide_id not in self._form_views:
                return slide_id
        return None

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

    def go_to(self, slide_id: str) -> bool:
        """Переходит к слайду по id; False — слайда нет или он уже открыт."""
        try:
            target = self._order.index(slide_id)
        except ValueError:
            return False
        if target == self._index:
            return False
        self._index = target
        self.raise_current()
        return True

    def raise_current(self) -> None:
        view = self._views[self.current_id]
        view.tkraise()
        # Скрытые слайды не пересчитываем при ресайзе: догоняем геометрию
        # только когда слайд реально показан. Повторный вызов дёшев —
        # set_wraplength сравнивает ширину и выходит без работы.
        if self._wrap_width is not None:
            view.refresh_geometry(self._wrap_width)

    # ---------- конфиг-формы ----------

    def validate_config(self) -> dict[str, str]:
        """Собирает формы, валидирует ``Config`` и показывает ошибки.

        Returns:
            dict[str, str]: ошибки по ключам контролов; пусто — конфиг валиден.
        """
        draft = self.config_draft
        if draft is None:
            return {}

        errors: dict[str, str] = {}
        for view in self._form_views.values():
            errors.update(view.collect(draft))
        if not errors:
            errors = draft.errors_by_key()

        self.show_config_errors(errors)
        self.refresh_config_preview()
        return errors

    def config_json(self) -> str:
        """JSON пользовательского конфига для воркера (после валидации)."""
        if self.config_draft is None:
            raise RuntimeError("SlideDeck: в колоде нет конфиг-форм")
        return self.config_draft.to_json()

    def refresh_config_preview(self) -> None:
        """Пересобирает JSON-preview из текущих значений всех форм."""
        draft = self.config_draft
        if draft is None:
            return
        for view in self._form_views.values():
            view.collect(draft, show_errors=False)
        try:
            raw_json = draft.to_json()
        except Exception:
            raw_json = json.dumps(draft.as_dict(),
                                  ensure_ascii=False,
                                  indent=2)
        for view in self._form_views.values():
            view.refresh_preview(raw_json)

    def reset_config(self) -> None:
        """Сбрасывает все формы и общий черновик к дефолтам Config()."""
        if self.config_draft is None:
            return
        self.config_draft.reset()
        for view in self._form_views.values():
            view.reset_from_draft()
        self.clear_config_errors()
        self.refresh_config_preview()

    def clear_config_errors(self) -> None:
        for view in self._form_views.values():
            view.clear_errors()

    def show_config_errors(self, errors: dict[str, str]) -> None:
        for view in self._form_views.values():
            view.show_errors(errors)

    def show_config_message(self, text: str, *, error: bool = False) -> None:
        view = self._form_views.get(self.current_id)
        if view is not None:
            view.show_message(text, error=error)

    def first_invalid_id(self, errors: dict[str, str]) -> str | None:
        """Первый слайд-форма, к которому относится хотя бы одна ошибка."""
        for slide_id in self._order:
            view = self._form_views.get(slide_id)
            if view is not None and view.has_errors(errors):
                return slide_id
        return next(iter(self._form_views), None) if errors else None

    def set_wraplength(self, width: int) -> None:
        # Кэшируем ширину колоды; применяем её только к видимому слайду.
        # Остальные обновятся лениво в raise_current().
        self._wrap_width = width
        self.current_view.refresh_geometry(width)

    def invalidate_data(self) -> list[str]:
        """Сбрасывает data-слайды в idle после патча конфига.

        Returns:
            list[str]: id слайдов, которые вернулись в «не запрошено».
        """
        affected: list[str] = []
        for slide_id, view in self._views.items():
            if slide_id in self._form_views:
                continue
            reset = getattr(view, "reset", None)
            if reset is None:
                continue
            reset()
            affected.append(slide_id)
        return affected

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
    "ConfigFormView", "SlideDeck", "SlideView", "STATE_DATA", "STATE_ERROR",
    "STATE_IDLE", "STATE_LOADING", "WRAP_DEBOUNCE_MS", "WRAP_RESERVED_PX",
    "WRAP_MIN_WIDTH"
]

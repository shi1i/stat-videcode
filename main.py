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

import io
import queue
import random
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Literal, Protocol

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont

# --- планировщик
POLL_INTERVAL_MS = 100      # обычный период опроса очереди
POLL_FAST_MS = 10           # доопрос, если за один тик выбран лимит сообщений
MAX_MESSAGES_PER_POLL = 50  # защита от «голодания» UI при большом потоке сообщений

# --- адаптивная ширина текста
WRAP_DEBOUNCE_MS = 60
WRAP_MIN_WIDTH = 320
WRAP_RESERVED_PX = 120

# --- ленивая загрузка
PRELOAD_AHEAD = 1           # сколько следующих слайдов грузить заранее

State = Literal["idle", "loading", "data", "error"]
STATE_IDLE: State = "idle"          # слайд ещё ни разу не запрашивался
STATE_LOADING: State = "loading"
STATE_DATA: State = "data"
STATE_ERROR: State = "error"

Field = Literal["title", "text", "body", "progress", "image"]
ALL_FIELDS: tuple[Field, ...] = ("title", "text", "body", "progress", "image")

MessageKind = Literal["data", "error", "done"]
# (kind, slide_id, payload)
Message = tuple[MessageKind, str, Any]


# --------------------------------------------------------------------------- модель

@dataclass(frozen=True)
class SlideSpec:
    """Декларация слайда: какие поля показывать и в каком порядке."""

    slide_id: str
    title: str
    hint: str
    fields: tuple[Field, ...]

    def __post_init__(self) -> None:
        if not self.slide_id:
            raise ValueError("slide_id не может быть пустым")
        unknown = [field for field in self.fields if field not in ALL_FIELDS]
        if unknown:
            raise ValueError(f"{self.slide_id}: неизвестные поля {unknown}")
        if len(set(self.fields)) != len(self.fields):
            raise ValueError(f"{self.slide_id}: повторяющиеся поля {self.fields}")


SLIDES: tuple[SlideSpec, ...] = (
    SlideSpec("slide_1", "Знакомство", "Профиль пользователя", ("title", "text")),
    SlideSpec("slide_2", "Документы", "Список документов и скан первого", ("body", "image")),
    SlideSpec("slide_3", "Проверка", "Прогресс обработки заявки", ("title", "text", "progress")),
    SlideSpec(
        "slide_4",
        "Сводка",
        "Текст, документы и прогресс на одном слайде",
        ("title", "text", "body", "progress"),
    ),
    SlideSpec("slide_5", "Подтверждение", "Финальный экран со штампом", ("title", "text", "image")),
)

MOCK_DATA: dict[str, dict[str, Any]] = {
    "slide_1": {
        "title": "Анна Петрова · 29 лет · Москва",
        "text": (
            "Мок-профиль из fetch_data(). Позже сюда придут реальные поля: "
            "контакты, тариф, дата регистрации."
        ),
        "progress": 1.0,
    },
    "slide_2": {
        "body": (
            "Документ № 1: паспорт — проверен\n"
            "Документ № 2: ИНН — проверен\n"
            "Документ № 3: договор — ожидает подписи\n\n"
            "Текст сгенерирован заглушкой fetch_data() и подставлен в CTkTextbox "
            "уже после старта приложения."
        ),
    },
    "slide_3": {
        "title": "Проверка документов",
        "text": "Проверено 5 из 7 пунктов, сервис продолжает обработку.",
        "progress": 0.72,
    },
    "slide_4": {
        "title": "Сводка по заявке № 0001234",
        "text": "Смешанный слайд: label + textbox + progressbar.",
        "body": (
            "Итого:\n"
            "  • профиль — ок\n"
            "  • документы — 3 из 3 загружены\n"
            "  • проверка — 72%"
        ),
        "progress": 0.72,
    },
    "slide_5": {
        "title": "Заявка № 0001234 готова к подтверждению",
        "text": "Последний этап. Данные пришли, пока пользователь листал слайды.",
        "progress": 1.0,
    },
}


MOCK_IMAGES: dict[str, str] = {
    "slide_2": "Скан документа № 1",
    "slide_5": "Заявка подтверждена",
}


def _stub_font(size: int) -> Any:
    """Шрифт для заглушки: сначала системный (нужна кириллица), потом встроенный."""
    for name in ("arial.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 9.2
        return ImageFont.load_default()


def make_stub_image(caption: str, size: tuple[int, int] = (960, 540)) -> bytes:
    """PNG-заглушка «скана»: рамка, строки текста и подпись по центру.

    Возвращает байты, как будто картинка пришла из настоящего API:
    декодирует её потом LoadWorker, а не UI-поток.
    """
    width, height = size
    image = Image.new("RGB", size, (238, 241, 246))
    draw = ImageDraw.Draw(image)
    draw.rectangle((10, 10, width - 10, height - 10), outline=(150, 162, 178), width=4)
    draw.line((40, 96, width - 40, 96), fill=(190, 198, 210), width=3)
    for index in range(6):
        y = 140 + index * 46
        draw.line((40, y, width - 40, y), fill=(206, 212, 221), width=3)

    font = _stub_font(34)
    left, top, right, bottom = draw.textbbox((0, 0), caption, font=font)
    draw.text(
        (
            int((width - (right - left)) / 2 - left),
            int((height - (bottom - top)) / 2 - top),
        ),
        caption,
        font=font,
        fill=(60, 72, 90),
    )

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def validate_payload(payload: Any) -> dict[str, Any]:
    """Проверка/нормализация данных перед применением в UI.

    Бросает TypeError/ValueError — вызывающая сторона показывает ошибку на слайде.
    Незнакомые ключи сохраняются: рендер читает только свои поля.
    Изображение сюда приходит уже декодированным (см. decode_images).
    """
    if not isinstance(payload, dict):
        raise TypeError(f"payload должен быть dict, получено {type(payload).__name__}")

    data: dict[str, Any] = dict(payload)

    for field in ("title", "text", "body"):
        value = data.get(field)
        if value is not None and not isinstance(value, str):
            data[field] = str(value)

    if data.get("progress") is not None:
        try:
            data["progress"] = min(1.0, max(0.0, float(data["progress"])))
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"payload['progress'] должен быть числом, получено {data['progress']!r}"
            ) from exc

    image = data.get("image")
    if image is not None and not isinstance(image, Image.Image):
        raise TypeError(
            "payload['image'] должен быть PIL.Image "
            f"(декодирование — в LoadWorker), получено {type(image).__name__}"
        )

    return data


def decode_images(payload: dict[str, Any]) -> dict[str, Any]:
    """Декодирует payload['image'] в PIL.Image.

    Вызывается ТОЛЬКО из worker-потока: PIL-безопасен вне Tk, а CTkImage потом
    создаёт главный поток. Поддерживаются PIL.Image, байты PNG/JPEG и путь к файлу.
    """
    raw = payload.get("image")
    if raw is None:
        return payload

    data = dict(payload)
    if isinstance(raw, Image.Image):
        data["image"] = raw
        return data

    try:
        if isinstance(raw, (bytes, bytearray, memoryview)):
            with Image.open(io.BytesIO(bytes(raw))) as source:
                data["image"] = source.convert("RGB").copy()
        elif isinstance(raw, str):
            with Image.open(raw) as source:
                data["image"] = source.convert("RGB").copy()
        else:
            raise TypeError(f"payload['image']: неподдерживаемый тип {type(raw).__name__}")
    except TypeError:
        raise
    except Exception as exc:  # битые байты, отсутствующий файл и т.п.
        raise ValueError(f"не удалось декодировать изображение: {exc}") from exc

    return data


# --------------------------------------------------------------------- источник данных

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


class FunctionProvider:
    """Адаптер: обычная функция fetch_data(slide_id) -> dict как провайдер."""

    def __init__(self, fetch: Callable[[str], dict[str, Any]]) -> None:
        self._fetch = fetch

    def fetch_data(self, slide_id: str) -> dict[str, Any]:
        return self._fetch(slide_id)


# ------------------------------------------------------------------------- worker

class LoadWorker:
    """Фоновые загрузки. Знает только про DataProvider и queue.Queue."""

    def __init__(self, provider: DataProvider, out_queue: queue.Queue[Message]) -> None:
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
            args=(slide_id,),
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
            self._queue.put(("error", slide_id, f"{type(exc).__name__}: {exc}"))
        else:
            self._queue.put(("data", slide_id, payload))
        finally:
            # Снимаем «в полёте» до отправки done: к моменту обработки done
            # признак уже снят, и fallback может отличить «результата нет»
            # от «уже стартовала новая попытка» (см. SliderApp._on_done).
            with self._lock:
                self._in_flight.discard(slide_id)
            self._queue.put(("done", slide_id, None))


# ---------------------------------------------------------------------- планировщик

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
            print(f"[pump] ошибка обработчика {kind}/{slide_id}: {type(exc).__name__}: {exc}")


# ------------------------------------------------------------------------- виджеты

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

        self.placeholder_bar = ctk.CTkProgressBar(frame, mode="indeterminate", height=8)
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
                    self.textbox = ctk.CTkTextbox(frame, height=180, wrap="word")
                    self.textbox.grid(row=row, column=0, sticky="nsew", pady=(12, 0))
                    self.textbox.configure(state="disabled")
                    frame.grid_rowconfigure(row, weight=1)
                    self._renderers["body"] = self._render_body
                    row += 1
                case "progress":
                    self.progress = ctk.CTkProgressBar(frame, height=14)
                    self.progress.set(0)
                    self.progress.grid(row=row, column=0, sticky="ew", pady=(14, 6))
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
                    self.image_label.grid(row=row, column=0, sticky="nsew", pady=(12, 0))
                    # Изображению отдаём больше свободного места, чем body.
                    frame.grid_rowconfigure(row, weight=2)
                    self._renderers["image"] = self._render_image
                    row += 1

        return frame

    def _make_label(self, parent: ctk.CTkFrame, row: int, *, bold: bool = False) -> ctk.CTkLabel:
        label = ctk.CTkLabel(
            parent,
            text="",
            anchor="w",
            justify="left",
            wraplength=WRAP_MIN_WIDTH * 2,
            font=ctk.CTkFont(size=18, weight="bold") if bold else ctk.CTkFont(size=14),
        )
        label.grid(row=row, column=0, sticky="ew", pady=(0, 6))
        self._wrap_labels.append(label)
        return label

    # ---------- рендер полей ----------

    def _render_title(self, value: Any) -> None:
        if self.value_label is not None:
            self.value_label.configure(text="" if value is None else str(value))

    def _render_text(self, value: Any) -> None:
        if self.detail_label is not None:
            self.detail_label.configure(text="" if value is None else str(value))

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
        self.placeholder_label.configure(text="Загрузка...", text_color=("gray10", "gray90"))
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


# --------------------------------------------------------------------------- окно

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
        self._provider: DataProvider = MockDataProvider() if provider is None else provider
        self._worker = LoadWorker(self._provider, self._queue)
        self._pump = QueuePump(self._queue, self.after, self.after_cancel, self._on_message)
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

        self.back_btn = ctk.CTkButton(
            bottom, text="← Назад", width=110, command=self._go_prev
        )
        self.back_btn.grid(row=0, column=0, padx=(20, 8), pady=12)

        self.next_btn = ctk.CTkButton(
            bottom, text="Далее →", width=110, command=self._go_next
        )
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
        self.stage_title.configure(text=f"Этап {self.deck.index + 1}. {view.spec.title}")
        self.counter_label.configure(text=f"Слайд {self.deck.index + 1} из {self.deck.count}")
        self.back_btn.configure(state="normal" if self.deck.can_go_prev() else "disabled")
        self.next_btn.configure(state="normal" if self.deck.can_go_next() else "disabled")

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
            self._apply_error(slide_id, f"некорректные данные: {type(exc).__name__}: {exc}")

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

    def _on_message(self, kind: MessageKind, slide_id: str, payload: Any) -> None:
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
        self._wrap_job = self.after(WRAP_DEBOUNCE_MS, self._apply_wraplength, event.width)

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
from __future__ import annotations

import logging
import threading
from queue import Empty, Queue

from core.domain.session import SessionState

from .functions import collect_messages
from .messages import ExportResult, Failure, Message, Progress, Success
from .models import AnalysisRequest
from .view import AppView
from .worker import export_report, run_analysis

logger = logging.getLogger(__name__)


class Presenter:
    def __init__(self, view: AppView) -> None:
        self.view = view
        self.queue: Queue[Message] = Queue()
        self._closed = False
        self._thread: threading.Thread | None = None
        self._config = None
        self.view.bind(
            config_next=self.on_config_next,
            config_skip=self.on_config_skip,
            data_back=self.on_data_back,
            run=self.on_run,
            result_back=self.on_result_back,
            export=self.on_export,
        )
        self.view.root.protocol("WM_DELETE_WINDOW", self.close)
        self.view.root.after(50, self.poll)

    def on_config_next(self) -> None:
        try:
            self._config = self.view.config_input()
            self.view._config_error.configure(text="")
            self.view.show_data()
        except (TypeError, ValueError) as exc:
            self.view._config_error.configure(text=f"Проверьте конфигурацию: {exc}")

    def on_config_skip(self) -> None:
        if self.view.confirm_skip():
            self._config = None
            self.view.show_data()

    def on_data_back(self) -> None:
        self.view.show_config()

    def on_result_back(self) -> None:
        self.view.show_data()

    def on_export(self) -> None:
        if not hasattr(self, "_result"):
            return
        path = self.view.choose_export_path()
        if path is None:
            return
        self.view.set_export_busy(True)
        threading.Thread(target=export_report, args=(self._result, path, self.queue), daemon=True, name="markdown-export").start()

    def on_run(self) -> None:
        source = self.view.selected_path
        if source is None:
            self.view.show_error("Сначала выберите CSV или JSON файл.")
            return
        if self._thread is not None and self._thread.is_alive():
            return
        self.view.set_busy(True)
        self.view._data_error.configure(text="")
        try:
            options = self.view.analysis_options()
        except ValueError as exc:
            self.view.show_error(str(exc))
            self.view.set_busy(False)
            return
        request = AnalysisRequest(source=source, config=self._config, options=options)
        self._thread = threading.Thread(
            target=run_analysis,
            args=(request, self.queue),
            daemon=True,
            name="core-analysis",
        )
        self._thread.start()

    def poll(self) -> None:
        if self._closed:
            return
        try:
            while True:
                self.handle(self.queue.get_nowait())
        except Empty:
            pass
        self.view.root.after(50, self.poll)

    def handle(self, message: Message) -> None:
        match message:
            case Progress(stage=stage, total=total, title=title):
                self.view.set_progress(stage, total, title)
            case Success(result=result):
                self._result = result
                self.view.set_busy(False)
                self.view.show_result(result, collect_messages(result))
            case ExportResult(message=text, error=error):
                self.view.set_export_busy(False)
                self.view.show_export_result(text, error=error)
            case Failure(message=text):
                self.view.set_busy(False)
                self.view.show_error(text)

    def close(self) -> None:
        self._closed = True
        self.view.root.destroy()

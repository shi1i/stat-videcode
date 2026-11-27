from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from tkinter import filedialog, messagebox

from core.domain.session import SessionState
from core.enums import BinningRule, CriterionId, DistributionId

from .chart import MatplotlibChartRenderer
from .models import AnalysisOptions, ConfigInput
from .protocols import ChartRenderer

Callback = Callable[[], None]


class AppView:
    def __init__(self, root: ctk.CTk, renderer: ChartRenderer | None = None) -> None:
        self.root = root
        self.renderer = renderer or MatplotlibChartRenderer()
        self.root.title("Статистический анализ — demo")
        self.root.geometry("900x650")
        self.root.minsize(760, 560)

        self._config_frame = ctk.CTkFrame(root)
        self._data_frame = ctk.CTkFrame(root)
        self._result_frame = ctk.CTkFrame(root)
        self._frames = (self._config_frame, self._data_frame, self._result_frame)
        self._build_config()
        self._build_data()
        self._build_result()
        self.show_config()

    def _build_config(self) -> None:
        frame = self._config_frame
        ctk.CTkLabel(frame, text="Шаг 1. Конфигурация", font=ctk.CTkFont(size=24, weight="bold")).pack(pady=(35, 25))
        form = ctk.CTkFrame(frame)
        form.pack(fill="x", padx=80)
        self._title_entry = self._field(form, "Название", "Статистический анализ")
        self._seed_entry = self._field(form, "Seed", "42")
        self._theta_entry = self._field(form, "θ Ястремского", "0.5")
        ctk.CTkLabel(form, text="Правило бинов").pack(anchor="w", padx=20, pady=(12, 2))
        self._binning = ctk.CTkComboBox(form, values=[rule.value for rule in BinningRule])
        self._binning.set(BinningRule.STURGES.value)
        self._binning.pack(fill="x", padx=20)
        self._max_bins_entry = self._field(form, "Максимум бинов", "50")
        self._config_error = ctk.CTkLabel(frame, text="", text_color="#ef4444", wraplength=700)
        self._config_error.pack(pady=12)
        buttons = ctk.CTkFrame(frame, fg_color="transparent")
        buttons.pack(pady=15)
        self._skip_button = ctk.CTkButton(buttons, text="Пропустить", command=lambda: None)
        self._skip_button.pack(side="left", padx=8)
        self._config_next = ctk.CTkButton(buttons, text="Далее", command=lambda: None)
        self._config_next.pack(side="left", padx=8)

    def _entry_grid(self, parent: ctk.CTkFrame, value: str, column: int) -> ctk.CTkEntry:
        entry = ctk.CTkEntry(parent)
        entry.insert(0, value)
        entry.grid(row=1, column=column, sticky="ew", padx=12, pady=(0, 10))
        return entry

    def _field(self, parent: ctk.CTkFrame, label: str, value: str) -> ctk.CTkEntry:
        ctk.CTkLabel(parent, text=label).pack(anchor="w", padx=20, pady=(12, 2))
        entry = ctk.CTkEntry(parent)
        entry.insert(0, value)
        entry.pack(fill="x", padx=20)
        return entry

    def _build_data(self) -> None:
        frame = self._data_frame
        ctk.CTkLabel(frame, text="Шаг 2. Данные и параметры анализа", font=ctk.CTkFont(size=24, weight="bold")).pack(pady=(20, 12))
        self._path_label = ctk.CTkLabel(frame, text="Файл не выбран", wraplength=700)
        self._path_label.pack(pady=10)
        self._choose_button = ctk.CTkButton(frame, text="Выбрать CSV/JSON", command=self._choose_file)
        self._choose_button.pack(pady=8)
        selectors = ctk.CTkFrame(frame)
        selectors.pack(fill="x", padx=35, pady=8)
        ctk.CTkLabel(selectors, text="Законы для проверки (S4)").grid(row=0, column=0, sticky="w", padx=12, pady=(8, 2))
        ctk.CTkLabel(selectors, text="Критерии согласия (S9)").grid(row=0, column=1, sticky="w", padx=12, pady=(8, 2))
        self._families_entry = self._entry_grid(selectors, ", ".join(item.value for item in DistributionId), 0)
        self._criteria_entry = self._entry_grid(selectors, ", ".join(item.value for item in CriterionId), 1)
        ctk.CTkLabel(selectors, text="Допустимые значения разделяйте запятыми").grid(row=2, column=0, columnspan=2, sticky="w", padx=12, pady=(0, 8))
        self._progress = ctk.CTkProgressBar(frame, width=600)
        self._progress.set(0)
        self._progress.pack(pady=(35, 8))
        self._progress_label = ctk.CTkLabel(frame, text="Ожидание")
        self._progress_label.pack()
        self._data_error = ctk.CTkLabel(frame, text="", text_color="#ef4444", wraplength=700)
        self._data_error.pack(pady=12)
        buttons = ctk.CTkFrame(frame, fg_color="transparent")
        buttons.pack(pady=15)
        self._data_back = ctk.CTkButton(buttons, text="Назад", command=lambda: None)
        self._data_back.pack(side="left", padx=8)
        self._run_button = ctk.CTkButton(buttons, text="Запустить анализ", command=lambda: None)
        self._run_button.pack(side="left", padx=8)
        self._selected_path: Path | None = None

    def _choose_file(self) -> None:
        selected = filedialog.askopenfilename(
            title="Выберите данные",
            filetypes=[("CSV и JSON", "*.csv *.json"), ("CSV", "*.csv"), ("JSON", "*.json")],
        )
        if selected:
            self._selected_path = Path(selected)
            self._path_label.configure(text=str(self._selected_path))
            self._data_error.configure(text="")

    def _build_result(self) -> None:
        frame = self._result_frame
        ctk.CTkLabel(frame, text="Шаг 3. Результат", font=ctk.CTkFont(size=24, weight="bold")).pack(pady=(20, 10))
        self._figure = Figure(figsize=(7, 4), dpi=100)
        self._canvas = FigureCanvasTkAgg(self._figure, master=frame)
        self._canvas.get_tk_widget().pack(fill="both", expand=True, padx=20)
        self._result_text = ctk.CTkTextbox(frame, height=120)
        self._result_text.pack(fill="x", padx=20, pady=10)
        self._result_back = ctk.CTkButton(frame, text="Назад", command=lambda: None)
        self._result_back.pack(pady=(0, 15))

    def bind(
        self,
        *,
        config_next: Callback,
        config_skip: Callback,
        data_back: Callback,
        run: Callback,
        result_back: Callback,
    ) -> None:
        self._config_next.configure(command=config_next)
        self._skip_button.configure(command=config_skip)
        self._data_back.configure(command=data_back)
        self._run_button.configure(command=run)
        self._result_back.configure(command=result_back)

    def analysis_options(self) -> AnalysisOptions:
        families = tuple(
            DistributionId(item.strip())
            for item in self._families_entry.get().split(",")
            if item.strip()
        )
        criteria = tuple(
            CriterionId(item.strip())
            for item in self._criteria_entry.get().split(",")
            if item.strip()
        )
        if not families:
            raise ValueError("Выберите хотя бы один закон")
        if not criteria:
            raise ValueError("Выберите хотя бы один критерий")
        return AnalysisOptions(families=families, criteria=criteria)

    def config_input(self) -> ConfigInput:
        return ConfigInput(
            title=self._title_entry.get().strip(),
            seed=int(self._seed_entry.get()),
            theta=float(self._theta_entry.get()),
            binning_rule=BinningRule(self._binning.get()),
            max_bins=int(self._max_bins_entry.get()),
        )

    @property
    def selected_path(self) -> Path | None:
        return self._selected_path

    def confirm_skip(self) -> bool:
        return messagebox.askyesno(
            "Пропустить конфигурацию",
            "Использовать конфигурацию по умолчанию?",
            parent=self.root,
        )

    def show_config(self) -> None:
        self._show(self._config_frame)

    def show_data(self) -> None:
        self._show(self._data_frame)

    def show_result(self, state: SessionState, messages: tuple[str, ...]) -> None:
        self._show(self._result_frame)
        if state.histogram is not None:
            self.renderer.render(state.histogram, self._figure)
            self._canvas.draw()
        self._result_text.delete("1.0", "end")
        selected = state.selected.value if state.selected is not None else "не выбран"
        lines = [f"Выбранный закон: {selected}"]
        lines.extend(f"• {message}" for message in messages)
        self._result_text.insert("1.0", "\n".join(lines) if lines else "Ошибок и предупреждений нет.")

    def set_progress(self, stage: int, total: int, title: str) -> None:
        self._progress.set(stage / total if total else 0)
        self._progress_label.configure(text=f"Стадия {stage}/{total}: {title}")

    def set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        for button in (self._skip_button, self._config_next, self._choose_button, self._data_back, self._run_button):
            button.configure(state=state)

    def show_error(self, message: str) -> None:
        self._data_error.configure(text=message)
        self.show_data()

    def _show(self, frame: ctk.CTkFrame) -> None:
        for item in self._frames:
            item.pack_forget()
        frame.pack(fill="both", expand=True)

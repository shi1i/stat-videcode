"""Сборка ``Report`` из состояния сессии (без scipy и без I/O)."""

from __future__ import annotations

import logging
from typing import Any

from core.domain.report import Report, ReportSection
from core.domain.session import SessionState

logger = logging.getLogger(__name__)


def _dataset_section(state: SessionState) -> dict[str, Any]:
    """Собирает данные секции «Данные».

    Args:
        state: состояние сессии.

    Returns:
        dict[str, Any]: объём, пропуски, границы, характеристики ряда.
    """
    dataset = state.dataset
    variation = state.variation
    payload: dict[str, Any] = dict(state.validation or {})
    if dataset is not None:
        payload.update({
            "name": dataset.name,
            "source": dataset.source.value,
            "source_path": dataset.source_path,
            "n": dataset.n,
            "missing_count": dataset.missing_count,
        })
    if variation is not None:
        payload.update({
            "min": variation.minimum,
            "max": variation.maximum,
            "mean": variation.mean,
            "std": variation.std,
            "variance": variation.variance,
            "median": variation.median,
            "mode": variation.mode,
            "skewness": variation.skewness,
            "kurtosis": variation.kurtosis,
            "n_unique": len(variation.unique_values),
            "discrete": variation.is_discrete,
        })
    return payload


def _context_section(state: SessionState) -> dict[str, Any]:
    """Собирает данные секции «Контекст».

    Args:
        state: состояние сессии.

    Returns:
        dict[str, Any]: контекст данных и конфигурация расчётов.
    """
    context = state.context
    payload: dict[str, Any] = {}
    if context is not None:
        payload.update(context.model_dump(mode="json"))
    payload["computation"] = state.config.computation.model_dump(mode="json")
    return payload


def _estimates_section(state: SessionState) -> dict[str, Any]:
    """Собирает таблицу оценок параметров.

    Args:
        state: состояние сессии.

    Returns:
        dict[str, Any]: заголовок и строки таблицы параметров.
    """
    header = [
        "Закон", "Параметры", "loglik", "Оценено", "Успех", "Предупреждения"
    ]
    rows: list[list[Any]] = []
    for dist_id, estimates in state.estimates.items():
        params = ", ".join(f"{name}={value:.6g}"
                           for name, value in estimates.params.items())
        rows.append([
            dist_id.value,
            params or "—",
            f"{estimates.loglik:.6g}" if estimates.loglik is not None else "—",
            estimates.n_estimated,
            "да" if estimates.success else "нет",
            "; ".join(estimates.warnings) or "—",
        ])
    return {"header": header, "rows": rows}


def _candidates_section(state: SessionState) -> dict[str, Any]:
    """Собирает таблицу кандидатов-законов.

    Args:
        state: состояние сессии.

    Returns:
        dict[str, Any]: заголовок и строки таблицы кандидатов.
    """
    header = ["Закон", "Тип", "Балл", "Включён", "Причины"]
    rows: list[list[Any]] = []
    selection = state.hypothesis
    if selection is not None:
        for candidate in selection.candidates:
            rows.append([
                candidate.distribution.value,
                candidate.kind.value,
                f"{candidate.score:.4f}",
                "да" if candidate.included else "нет",
                "; ".join(candidate.reasons) or "—",
            ])
    return {"header": header, "rows": rows}


def _histogram_section(state: SessionState) -> dict[str, Any]:
    """Собирает данные секции «Гистограмма/ЭФР».

    Args:
        state: состояние сессии.

    Returns:
        dict[str, Any]: границы, частоты, плотности и узлы ЭФР.
    """
    payload: dict[str, Any] = {}
    if state.histogram is not None:
        payload["histogram"] = state.histogram.model_dump(mode="json")
    if state.edf is not None:
        payload["edf"] = state.edf.model_dump(mode="json")
    return payload


def build_report(state: SessionState) -> Report:
    """Собирает отчёт по всем разделам исследования.

    Args:
        state: состояние сессии (только читается).

    Returns:
        Report: отчёт с секциями «Контекст», «Данные», «Гистограмма/ЭФР»,
        «Кандидаты», «Параметры», «Критерии», «Выбранный закон», «Обоснование».
    """
    warnings: list[str] = []
    for stage_id in sorted(state.results, key=lambda item: item.order):
        result = state.results[stage_id]
        warnings.extend(f"{stage_id.value}: {warning}"
                        for warning in result.warnings)

    criteria_table = state.comparison
    sections: list[ReportSection] = [
        ReportSection(
            key="context",
            title="Контекст",
            kind="json",
            description=
            "Тип величины, единицы, ограничения и настройки расчётов.",
            data=_context_section(state),
        ),
        ReportSection(
            key="dataset",
            title="Данные",
            kind="json",
            description=
            "Объём выборки, пропуски, границы и выборочные характеристики.",
            data=_dataset_section(state),
        ),
        ReportSection(
            key="distribution",
            title="Гистограмма и ЭФР",
            kind="json",
            description=
            "Интервалы, частоты, плотности и узлы эмпирической функции.",
            data=_histogram_section(state),
        ),
        ReportSection(
            key="candidates",
            title="Кандидаты",
            kind="table",
            description=
            "Законы-кандидаты с баллами эвристик и причинами отбора.",
            data=_candidates_section(state),
        ),
        ReportSection(
            key="estimates",
            title="Параметры",
            kind="table",
            description="Оценки параметров по законам (scipy.stats.fit).",
            data=_estimates_section(state),
        ),
        ReportSection(
            key="criteria",
            title="Критерии согласия",
            kind="json",
            description="Результаты критериев и таблица сравнения законов.",
            data=(criteria_table.model_dump(
                mode="json") if criteria_table is not None else {}),
        ),
        ReportSection(
            key="selected",
            title="Выбранный закон",
            kind="text",
            description="Лучший закон по правилу выбора (CP6).",
            data=state.selected.value
            if state.selected is not None else "не выбран",
        ),
        ReportSection(
            key="rationale",
            title="Обоснование",
            kind="text",
            description="Почему выбран этот закон.",
            data=state.rationale or "обоснование не сформировано",
        ),
    ]

    logger.debug("build_report: секций — %d", len(sections))
    return Report(
        title=state.config.title,
        session_id=state.session_id,
        config=state.config,
        context=state.context,
        dataset_summary=_dataset_section(state),
        variation=state.variation,
        histogram=state.histogram,
        edf=state.edf,
        candidates=(state.hypothesis.candidates
                    if state.hypothesis is not None else []),
        estimates=state.estimates,
        criteria_table=criteria_table,
        selected=state.selected,
        rationale=state.rationale,
        warnings=warnings,
        sections=sections,
    )


__all__ = ["build_report"]

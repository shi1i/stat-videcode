from __future__ import annotations

from matplotlib.figure import Figure

from core.domain.variation import Histogram


class MatplotlibChartRenderer:
    def render(self, histogram: Histogram, figure: object) -> None:
        if not isinstance(figure, Figure):
            raise TypeError("Ожидался matplotlib.figure.Figure")
        figure.clear()
        axes = figure.add_subplot(111)
        edges = histogram.bin_edges
        counts = histogram.counts
        widths = histogram.widths
        axes.bar(
            edges[:-1],
            counts,
            width=widths,
            align="edge",
            edgecolor="white",
            color="#3b82f6",
        )
        axes.set_title("Гистограмма")
        axes.set_xlabel("Значение")
        axes.set_ylabel("Частота")
        axes.grid(axis="y", alpha=0.25)
        figure.tight_layout()

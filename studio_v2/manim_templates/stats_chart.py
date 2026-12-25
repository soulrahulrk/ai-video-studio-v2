"""Reusable Manim Community animated bar-chart scene (MIT License, Python 3.14 supported in v0.19.2+)."""

from manim import BarChart, Create, FadeIn, Scene, Text, UP, YELLOW


class StatsChartScene(Scene):
    def construct(self):
        title = Text("Haryana Agriculture Share (%)", color=YELLOW, font_size=36).to_edge(UP)
        chart = BarChart(
            values=[1.4, 14.0, 25.0],
            bar_names=["Land Area", "Central Pool", "Wheat Share"],
            y_range=[0, 30, 5],
            y_length=4.5,
            x_length=7.5,
            bar_colors=["#e89818", "#f5be38", "#c84824"],
        )
        labels = chart.get_bar_labels(font_size=26)
        self.play(FadeIn(title))
        self.play(Create(chart), run_time=1.8)
        self.play(FadeIn(labels), run_time=1.0)
        self.wait(2.0)

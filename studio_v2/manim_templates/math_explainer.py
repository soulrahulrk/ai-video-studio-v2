"""Reusable Manim Community mathematical explainer scene (MIT License)."""

from manim import Axes, Create, FadeIn, MathTex, Scene, UP, YELLOW


class MathExplainerScene(Scene):
    def construct(self):
        title = MathTex(r"f(x) = x^2 - 2x + 2", color=YELLOW).to_edge(UP)
        axes = Axes(x_range=[-2, 4, 1], y_range=[0, 8, 2], x_length=7, y_length=4.5)
        curve = axes.plot(lambda x: x ** 2 - 2 * x + 2, color=YELLOW)
        self.play(FadeIn(title))
        self.play(Create(axes), run_time=1.2)
        self.play(Create(curve), run_time=1.8)
        self.wait(1.5)

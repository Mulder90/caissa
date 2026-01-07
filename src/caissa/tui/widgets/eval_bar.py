"""Evaluation bar widget for TUI display."""

from rich.text import Text
from textual.reactive import reactive
from textual.widget import Widget


class EvalBar(Widget):
    """A widget that displays an evaluation bar showing before/after eval."""

    DEFAULT_CSS = """
    EvalBar {
        width: 100%;
        height: 1;
    }
    """

    eval_before: reactive[float | None] = reactive(None)
    eval_after: reactive[float | None] = reactive(None)
    bar_width: reactive[int] = reactive(20)

    def __init__(
        self,
        eval_before: float | None = None,
        eval_after: float | None = None,
        bar_width: int = 20,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.eval_before = eval_before
        self.eval_after = eval_after
        self.bar_width = bar_width

    def render(self) -> Text:
        """Render the evaluation bar."""
        if self.eval_before is None and self.eval_after is None:
            return Text("No evaluation data", style="dim")

        result = Text()

        # Format before eval
        before_str = self._format_eval(self.eval_before)
        after_str = self._format_eval(self.eval_after)

        # Calculate bar position (0 = completely black winning, 1 = completely white winning)
        before_pos = self._eval_to_position(self.eval_before)
        after_pos = self._eval_to_position(self.eval_after)

        # Build the bar
        bar = self._build_bar(before_pos, after_pos)

        # Build the full display
        before_style = self._get_eval_style(self.eval_before)
        after_style = self._get_eval_style(self.eval_after)

        result.append(before_str, style=before_style)
        result.append(" ")
        result.append_text(bar)
        result.append(" ")
        result.append(after_str, style=after_style)

        # Show eval drop if both values present
        if self.eval_before is not None and self.eval_after is not None:
            drop = self.eval_before - self.eval_after
            if abs(drop) > 0.1:
                drop_style = "red bold" if drop > 0 else "green bold"
                drop_char = "\u2193" if drop > 0 else "\u2191"  # Down/Up arrow
                result.append(f" {drop_char}{abs(drop):.1f}", style=drop_style)

        return result

    def _format_eval(self, eval_cp: float | None) -> str:
        """Format centipawn evaluation to display string."""
        if eval_cp is None:
            return "?.?"

        # Check for mate scores
        if abs(eval_cp) > 9000:
            mate_in = int((10000 - abs(eval_cp)) / 1)
            sign = "+" if eval_cp > 0 else "-"
            return f"{sign}M{mate_in}"

        # Regular evaluation (already in pawns from the database)
        sign = "+" if eval_cp > 0 else ""
        return f"{sign}{eval_cp / 100:.1f}"

    def _eval_to_position(self, eval_cp: float | None) -> float:
        """Convert evaluation to bar position (0-1)."""
        if eval_cp is None:
            return 0.5

        # Clamp to reasonable range and convert
        # Use sigmoid-like scaling: +5 pawns = 90%, -5 pawns = 10%
        clamped = max(-500, min(500, eval_cp))
        return 0.5 + (clamped / 1000)

    def _get_eval_style(self, eval_cp: float | None) -> str:
        """Get the style for an evaluation value."""
        if eval_cp is None:
            return "dim"
        if eval_cp > 100:
            return "green bold"
        if eval_cp > 0:
            return "green"
        if eval_cp > -100:
            return "red"
        return "red bold"

    def _build_bar(self, before_pos: float, after_pos: float) -> Text:
        """Build the visual bar showing before/after positions."""
        bar = Text()
        bar.append("[")

        for i in range(self.bar_width):
            pos = i / self.bar_width

            # Determine character and color
            if pos < min(before_pos, after_pos):
                # Black's territory
                char = "\u2588"  # Full block
                style = "blue"
            elif pos > max(before_pos, after_pos):
                # White's territory
                char = "\u2588"
                style = "white"
            elif before_pos <= pos <= after_pos or after_pos <= pos <= before_pos:
                # Transition zone (the drop)
                char = "\u2592"  # Medium shade
                style = "yellow"
            else:
                char = "\u2591"  # Light shade
                style = "dim"

            bar.append(char, style=style)

        bar.append("]")
        return bar

    def update_eval(self, eval_before: float | None, eval_after: float | None) -> None:
        """Update the evaluation values."""
        self.eval_before = eval_before
        self.eval_after = eval_after

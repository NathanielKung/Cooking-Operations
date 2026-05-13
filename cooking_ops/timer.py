"""
Live terminal cooking timer — powered by Rich.

Displays:
  • Time remaining until the meal is ready
  • All currently active steps with progress bars
  • Upcoming steps (next 4) with countdowns
  • Completed steps summary
"""

import time
from datetime import datetime

from rich.columns import Columns
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.progress import BarColumn, Progress, TaskID
from rich.table import Table
from rich.text import Text


# ── Colour scheme ─────────────────────────────────────────────────────────────

# Each recipe gets a colour so you can tell them apart at a glance.
_PALETTE = [
    "cyan", "yellow", "magenta", "green", "blue", "red",
    "bright_cyan", "bright_yellow",
]


def _recipe_colour(recipe_id: str, colour_map: dict[str, str]) -> str:
    if recipe_id not in colour_map:
        idx = len(colour_map) % len(_PALETTE)
        colour_map[recipe_id] = _PALETTE[idx]
    return colour_map[recipe_id]


# ── Formatting helpers ────────────────────────────────────────────────────────

def _fmt_clock(dt: datetime) -> str:
    return dt.strftime("%I:%M %p")


def _fmt_dur(seconds: float) -> str:
    if seconds <= 0:
        return "NOW"
    m, s = divmod(int(abs(seconds)), 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}h {m:02d}m"
    if m:
        return f"{m}m {s:02d}s"
    return f"{s}s"


def _progress_bar(fraction: float, width: int = 24) -> str:
    fraction = max(0.0, min(1.0, fraction))
    filled = int(width * fraction)
    return "█" * filled + "░" * (width - filled)


# ── Main timer ────────────────────────────────────────────────────────────────

def run_timer(schedule: list[dict], serve_time: datetime) -> None:
    console = Console()
    colour_map: dict[str, str] = {}

    with Live(console=console, refresh_per_second=1, screen=True) as live:
        while True:
            now = datetime.now()
            secs_left = (serve_time - now).total_seconds()

            # ── Classify steps ────────────────────────────────────────────────
            active:   list[dict] = []
            upcoming: list[dict] = []
            done:     list[dict] = []

            for step in schedule:
                s_start = (step["start_time"] - now).total_seconds()
                s_end   = (step["end_time"]   - now).total_seconds()
                if s_start > 0:
                    upcoming.append(step)
                elif s_end > 0 or step["duration_secs"] == 0:
                    active.append(step)
                else:
                    done.append(step)

            upcoming_sorted = sorted(upcoming, key=lambda s: s["start_time"])

            # ── Header ────────────────────────────────────────────────────────
            if secs_left > 0:
                header_text = (
                    f"[bold]🍽  Meal ready in:[/]  "
                    f"[bold green]{_fmt_dur(secs_left)}[/]  "
                    f"[dim]({_fmt_clock(serve_time)})[/]"
                )
            else:
                header_text = "[bold green]🎉  TIME TO EAT! 🎉[/]"

            header = Panel(header_text, title="[bold]🍳 Cooking Timer[/]", border_style="bright_white")

            # ── Active steps ──────────────────────────────────────────────────
            active_rows: list[Text] = []
            for step in active:
                col   = _recipe_colour(step["recipe_id"], colour_map)
                title = step["recipe_title"]
                idx   = step["step_index"]
                total = step["step_total"]
                dur   = step["duration_secs"]

                secs_to_end = (step["end_time"] - now).total_seconds()

                if dur > 0:
                    elapsed_frac = (dur - secs_to_end) / dur
                    bar  = _progress_bar(elapsed_frac)
                    time_str = f"{_fmt_dur(max(0, secs_to_end))} left"
                    if step["is_passive"]:
                        time_str += "  [dim](passive — work on other dishes)[/]"
                else:
                    bar, time_str = "", "Do now!"

                t = Text()
                t.append(f"[{title}]", style=f"bold {col}")
                t.append(f"  Step {idx}/{total}\n", style="bold white")
                t.append(f"  {bar}  {time_str}\n", style=col)
                t.append(f"  {step['text']}", style="dim")
                active_rows.append(t)

            if active_rows:
                active_panel_content = "\n\n".join(str(r) for r in active_rows)
            else:
                active_panel_content = "[dim]No active step right now — check upcoming.[/]"

            active_panel = Panel(
                active_panel_content,
                title="[bold red]▶  DO THIS NOW[/]",
                border_style="red",
            )

            # ── Upcoming steps ────────────────────────────────────────────────
            up_table = Table.grid(padding=(0, 2))
            up_table.add_column(no_wrap=True)
            up_table.add_column(no_wrap=True)
            up_table.add_column()

            for step in upcoming_sorted[:4]:
                col   = _recipe_colour(step["recipe_id"], colour_map)
                secs  = (step["start_time"] - now).total_seconds()
                label = f"[bold {col}][{step['recipe_title']}][/]"

                if secs < 90:
                    when = f"[bold red]⚠  START in {_fmt_dur(secs)}![/]"
                elif secs < 300:
                    when = f"[yellow]in {_fmt_dur(secs)}[/]"
                else:
                    when = f"[dim]in {_fmt_dur(secs)}  ({_fmt_clock(step['start_time'])})[/]"

                step_label = f"Step {step['step_index']}/{step['step_total']}"
                up_table.add_row(label, step_label, f"{when}  [dim]{step['text'][:60]}…[/]" if len(step["text"]) > 60 else f"{when}  [dim]{step['text']}[/]")

            upcoming_panel = Panel(
                up_table if upcoming_sorted[:4] else "[dim]All steps accounted for.[/]",
                title="[bold]⏳  Coming Up[/]",
                border_style="yellow",
            )

            # ── Done summary ──────────────────────────────────────────────────
            if done:
                done_text = f"[dim]✓  {len(done)} step(s) done: " + ", ".join(
                    f"[{s['recipe_title']}] {s['step_index']}" for s in done[-4:]
                ) + ("[/]" if len(done) <= 4 else f"  (+{len(done)-4} more)[/]")
            else:
                done_text = ""

            # ── Footer ────────────────────────────────────────────────────────
            footer = "[dim]Ctrl+C to quit[/]"

            # ── Assemble renderable ───────────────────────────────────────────
            from rich.console import Group
            renderable = Group(header, active_panel, upcoming_panel, Text(done_text), Text(footer))
            live.update(renderable)

            if secs_left < -300:
                break

            time.sleep(1)

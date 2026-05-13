#!/usr/bin/env python3
"""
Cooking Operations — main CLI
------------------------------
Commands
  add     <url>      Scrape a recipe from a URL and save it
  list               List all saved recipes
  cook               Interactive session: pick recipes + set meal time → live timer
  show    <id>       Print full recipe details
  delete  <id>       Remove a saved recipe
  help               Show this message
"""

import sys
from datetime import datetime, timedelta

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, IntPrompt, Prompt
from rich.table import Table
from rich.text import Text

from cooking_ops import scheduler, scraper, storage, timer

console = Console()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _fmt_time(minutes: int | None) -> str:
    if minutes is None:
        return "—"
    h, m = divmod(minutes, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m"


def _parse_meal_time(raw: str) -> datetime | None:
    raw = raw.strip().upper()
    for fmt in ("%I:%M %p", "%I:%M%p", "%H:%M", "%I %p", "%I%p"):
        try:
            t = datetime.strptime(raw, fmt)
            candidate = datetime.now().replace(
                hour=t.hour, minute=t.minute, second=0, microsecond=0
            )
            if candidate < datetime.now():
                candidate += timedelta(days=1)
            return candidate
        except ValueError:
            continue
    return None


# ── Commands ──────────────────────────────────────────────────────────────────

def cmd_add(url: str) -> None:
    console.print(f"\n[dim]Fetching recipe from[/] [cyan]{url}[/] …")
    try:
        recipe = scraper.scrape_recipe(url)
    except ValueError as exc:
        console.print(f"[bold red]Error:[/] {exc}")
        return

    rid = storage.save_recipe(recipe)

    console.print(
        Panel(
            f"[bold green]✓  Saved![/]\n\n"
            f"[bold]{recipe['title']}[/]\n"
            f"ID: [yellow]{rid}[/]  │  "
            f"Total time: [cyan]{_fmt_time(recipe['total_time'])}[/]  │  "
            f"Steps: [cyan]{len(recipe['steps'])}[/]\n"
            f"Servings: {recipe['servings'] or '—'}",
            title="Recipe Added",
            border_style="green",
        )
    )


def cmd_list() -> None:
    recipes = storage.list_recipes()
    if not recipes:
        console.print("[dim]No recipes saved yet.  Use:  python main.py add <url>[/]")
        return

    table = Table(title="Saved Recipes", border_style="bright_white", show_lines=True)
    table.add_column("ID",      style="yellow",  no_wrap=True)
    table.add_column("Title",   style="bold white")
    table.add_column("Time",    style="cyan",    justify="right")
    table.add_column("Steps",   style="cyan",    justify="right")
    table.add_column("Servings", style="dim")
    table.add_column("URL",     style="dim",     no_wrap=False, max_width=40)

    for r in recipes:
        table.add_row(
            r["id"],
            r["title"],
            _fmt_time(r.get("total_time")),
            str(len(r.get("steps", []))),
            r.get("servings", "—") or "—",
            r.get("url", ""),
        )

    console.print(table)


def cmd_show(rid: str) -> None:
    try:
        recipe = storage.load_recipe(rid)
    except KeyError as exc:
        console.print(f"[bold red]Error:[/] {exc}")
        return

    console.print(
        Panel(
            f"[bold]{recipe['title']}[/]\n"
            f"URL: [link={recipe['url']}]{recipe['url']}[/link]\n"
            f"Total: [cyan]{_fmt_time(recipe.get('total_time'))}[/]  "
            f"Prep: [cyan]{_fmt_time(recipe.get('prep_time'))}[/]  "
            f"Cook: [cyan]{_fmt_time(recipe.get('cook_time'))}[/]  "
            f"Serves: {recipe.get('servings') or '—'}",
            title=f"[yellow]{rid}[/]",
            border_style="cyan",
        )
    )

    console.print("[bold]Ingredients:[/]")
    for ing in recipe.get("ingredients", []):
        console.print(f"  • {ing}")

    console.print("\n[bold]Steps:[/]")
    for step in recipe.get("steps", []):
        mins = step["duration_secs"] // 60
        passive = "  [dim](passive)[/]" if step.get("is_passive") else ""
        console.print(f"  [cyan]{step['index']:>2}.[/]  {step['text']}")
        console.print(f"       [dim]~{mins}m{passive}[/]")


def cmd_delete(rid: str) -> None:
    try:
        recipe = storage.load_recipe(rid)
    except KeyError as exc:
        console.print(f"[bold red]Error:[/] {exc}")
        return

    if Confirm.ask(f"Delete [bold]{recipe['title']}[/]?", default=False):
        storage.delete_recipe(rid)
        console.print("[green]Deleted.[/]")
    else:
        console.print("[dim]Cancelled.[/]")


def cmd_cook() -> None:
    recipes = storage.list_recipes()
    if not recipes:
        console.print("[dim]No recipes saved yet.  Use:  python main.py add <url>[/]")
        return

    # ── Select recipes ────────────────────────────────────────────────────────
    cmd_list()
    console.print(
        "\nEnter the [bold yellow]IDs[/] of recipes you want to cook "
        "(space-separated, e.g. [yellow]ab12cd34 ef56gh78[/]):"
    )
    raw_ids = Prompt.ask("[bold]IDs").split()

    selected: list[dict] = []
    for rid in raw_ids:
        rid = rid.strip()
        try:
            selected.append(storage.load_recipe(rid))
        except KeyError:
            console.print(f"[yellow]Warning:[/] ID [yellow]{rid}[/] not found, skipping.")

    if not selected:
        console.print("[red]No valid recipes selected.[/]")
        return

    # ── Set meal time ─────────────────────────────────────────────────────────
    max_mins = max(
        sum(s["duration_secs"] for s in r.get("steps", [])) // 60
        for r in selected
    )
    default_serve = datetime.now() + timedelta(minutes=max_mins + 5)

    console.print(
        f"\nCombined cooking time: ~[cyan]{max_mins}m[/]  "
        f"(default meal time: [green]{default_serve.strftime('%I:%M %p')}[/])"
    )
    raw_time = Prompt.ask(
        "When do you want to eat?  (e.g. [dim]7:30 PM[/] or press Enter for default)",
        default="",
    ).strip()

    if raw_time:
        serve_time = _parse_meal_time(raw_time)
        if serve_time is None:
            console.print("[red]Couldn't parse that time — using default.[/]")
            serve_time = default_serve
    else:
        serve_time = default_serve

    # ── Build and preview schedule ────────────────────────────────────────────
    schedule = scheduler.build_schedule(selected, serve_time)
    kitchen_time = scheduler.earliest_start(selected, serve_time)

    console.print()
    table = Table(title="Cooking Schedule", border_style="bright_white", show_lines=True)
    table.add_column("Clock",   style="dim",    no_wrap=True)
    table.add_column("Recipe",  style="bold")
    table.add_column("Step",    style="cyan",   justify="right")
    table.add_column("~Time",   style="yellow", justify="right")
    table.add_column("Action",  style="white",  max_width=50)
    table.add_column("",        style="dim")

    for item in schedule:
        clock    = item["start_time"].strftime("%I:%M %p")
        step_str = f"{item['step_index']}/{item['step_total']}"
        dur_str  = f"{item['duration_secs']//60}m"
        passive  = "passive" if item["is_passive"] else ""
        excerpt  = item["text"][:50] + "…" if len(item["text"]) > 50 else item["text"]
        table.add_row(clock, item["recipe_title"], step_str, dur_str, excerpt, passive)

    # Serve row
    table.add_row(
        serve_time.strftime("%I:%M %p"),
        "[bold green]🍽  SERVE[/]", "—", "—", "All dishes ready!", "",
    )

    console.print(table)
    console.print(
        f"\n[bold]Start cooking at:[/]  [bold yellow]{kitchen_time.strftime('%I:%M %p')}[/]  "
        f"(meal at {serve_time.strftime('%I:%M %p')})"
    )

    # ── Confirm and launch timer ──────────────────────────────────────────────
    if not Confirm.ask("\nLaunch the live cooking timer?", default=True):
        console.print("[dim]Ok — run again whenever you're ready.[/]")
        return

    try:
        timer.run_timer(schedule, serve_time)
    except KeyboardInterrupt:
        console.print("\n[yellow]Timer stopped.  Happy cooking! 👨‍🍳[/]")


def cmd_help() -> None:
    console.print(
        Panel(
            "[bold]python main.py add <url>[/]      Scrape & save a recipe\n"
            "[bold]python main.py list[/]            List all saved recipes\n"
            "[bold]python main.py show <id>[/]       Show a recipe's full details\n"
            "[bold]python main.py cook[/]            Start a guided cooking session\n"
            "[bold]python main.py delete <id>[/]     Remove a recipe\n"
            "[bold]python main.py help[/]            Show this message",
            title="[bold]🍳  Cooking Operations — Help[/]",
            border_style="cyan",
        )
    )


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    args = sys.argv[1:]

    if not args or args[0] in ("help", "--help", "-h"):
        cmd_help()
        return

    command = args[0].lower()

    if command == "add":
        if len(args) < 2:
            console.print("[red]Usage: python main.py add <url>[/]")
        else:
            cmd_add(args[1])

    elif command == "list":
        cmd_list()

    elif command == "show":
        if len(args) < 2:
            console.print("[red]Usage: python main.py show <id>[/]")
        else:
            cmd_show(args[1])

    elif command == "delete":
        if len(args) < 2:
            console.print("[red]Usage: python main.py delete <id>[/]")
        else:
            cmd_delete(args[1])

    elif command == "cook":
        cmd_cook()

    else:
        console.print(f"[red]Unknown command:[/] {command!r}  — run [bold]python main.py help[/]")


if __name__ == "__main__":
    main()

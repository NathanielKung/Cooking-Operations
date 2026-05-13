#!/usr/bin/env python3
"""
Cooking Timer: Japchae + Mango Coconut Sticky Rice
Coordinates both dishes to finish at the same time (~40 min total).
"""

import time
import sys
import os
from datetime import datetime, timedelta


# ── ANSI colours ─────────────────────────────────────────────────────────────

class C:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"
    RED     = "\033[91m"
    GREEN   = "\033[92m"
    YELLOW  = "\033[93m"
    BLUE    = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN    = "\033[96m"
    WHITE   = "\033[97m"
    BG_RED  = "\033[41m"
    BG_GRN  = "\033[42m"
    BG_YLW  = "\033[43m"


# ── Cooking steps ─────────────────────────────────────────────────────────────
# start_at = minutes before serve time when this step begins
# duration = how many minutes this step takes (0 = instantaneous / serve signal)

STEPS = [
    {
        "start_at":  40,
        "duration":   5,
        "dish":       "STICKY RICE",
        "title":      "Start coconut mixture",
        "instruction": (
            "  Mix together in a medium pot:\n"
            "    • 1 can (14 oz) coconut milk\n"
            "    • 1 cup water\n"
            "    • ½ cup sugar\n"
            "  Bring to a boil over medium-high heat."
        ),
    },
    {
        "start_at":  35,
        "duration":  30,
        "dish":      "STICKY RICE",
        "title":     "Add rice & simmer (passive)",
        "instruction": (
            "  Add ½ cup jasmine rice to the boiling coconut mixture.\n"
            "  Reduce heat to LOW. Cover and simmer ~30 min\n"
            "  until ALL liquid is absorbed. Resist peeking!"
        ),
    },
    {
        "start_at":  35,
        "duration":  15,
        "dish":      "JAPCHAE",
        "title":     "Prep all ingredients",
        "instruction": (
            "  While the rice simmers, prep everything for japchae:\n"
            "    • 1 carrot → matchsticks\n"
            "    • ½ onion → thin slices\n"
            "    • 2 scallions → 2-inch pieces (halve thick ones)\n"
            "    • 3–4 oz shiitake mushrooms → ¼-inch strips (stems removed)\n"
            "    • 4 oz beef (sirloin/chuck) → thin 2-inch strips"
        ),
    },
    {
        "start_at":  20,
        "duration":   2,
        "dish":      "JAPCHAE",
        "title":     "Mix the sauce",
        "instruction": (
            "  In a small bowl, combine until sugar dissolves:\n"
            "    • 3½ tbsp soy sauce\n"
            "    • 3 tbsp sugar (brown sugar preferred)\n"
            "    • 2 tbsp sesame oil\n"
            "    • 2 tsp minced garlic\n"
            "    • 1 tbsp roasted sesame seeds\n"
            "    • Black pepper to taste\n"
            "  Set aside — you'll use this throughout cooking."
        ),
    },
    {
        "start_at":  18,
        "duration":   8,
        "dish":      "JAPCHAE",
        "title":     "Cook the noodles",
        "instruction": (
            "  Bring 5 cups water to boil in a large non-stick pan.\n"
            "  Cook 7 oz potato starch noodles 6–8 min until translucent & soft\n"
            "  (NOT al dente — they should be completely cooked through).\n"
            "  Drain, rinse under cold water, drain well.\n"
            "  Cut into 6–7-inch lengths with kitchen shears.\n"
            "  Transfer to large bowl and toss with 3 tbsp of the sauce."
        ),
    },
    {
        "start_at":  10,
        "duration":   2,
        "dish":      "JAPCHAE",
        "title":     "Blanch spinach",
        "instruction": (
            "  Add 2 cups water to the same pan and bring to boil.\n"
            "  Blanch 6 oz fresh spinach until just wilted (~30 sec).\n"
            "  Drain immediately, shock in cold water, squeeze out all water.\n"
            "  Run knife through squeezed spinach a couple of times.\n"
            "  Season lightly with a pinch of salt. Set aside."
        ),
    },
    {
        "start_at":   8,
        "duration":   4,
        "dish":      "JAPCHAE",
        "title":     "Stir fry noodles",
        "instruction": (
            "  Add ½ tbsp oil to pan over medium to medium-high heat.\n"
            "  Stir fry noodles ~4 min, stirring frequently,\n"
            "  until translucent and slightly sticky.\n"
            "  Transfer back to the large mixing bowl."
        ),
    },
    {
        "start_at":   5,
        "duration":   1,
        "dish":      "STICKY RICE",
        "title":     "Check rice",
        "instruction": (
            "  Peek at the rice — liquid should be fully absorbed.\n"
            "  If done: turn off heat, leave covered to rest & cool slightly.\n"
            "  If still wet: leave on low heat 2–3 more minutes."
        ),
    },
    {
        "start_at":   4,
        "duration":   2,
        "dish":      "JAPCHAE",
        "title":     "Stir fry carrot, onion & scallion",
        "instruction": (
            "  Add ½ tbsp oil. Stir fry carrot with a pinch of salt ~1 min.\n"
            "  Push to one side. Add onion slices, cook until translucent.\n"
            "  Stir in scallions, cook briefly. Keep vegetables CRISP.\n"
            "  Transfer everything to the bowl with noodles."
        ),
    },
    {
        "start_at":   2,
        "duration":   2,
        "dish":      "JAPCHAE",
        "title":     "Cook beef & mushrooms",
        "instruction": (
            "  Add beef and mushrooms to pan with 2 tbsp sauce.\n"
            "  Cook 2–3 min until beef is cooked through.\n"
            "  Transfer to the bowl with noodles and vegetables."
        ),
    },
    {
        "start_at":   0,
        "duration":   0,
        "dish":      "BOTH",
        "title":     "FINAL ASSEMBLY — TIME TO EAT!",
        "instruction": (
            "  JAPCHAE:\n"
            "    Add spinach + remaining sauce to the big bowl.\n"
            "    Toss well by hand until everything is coated.\n"
            "    Taste and adjust with extra soy sauce or sugar.\n\n"
            "  STICKY RICE:\n"
            "    Spoon rice into a small bowl to mould it.\n"
            "    Invert the bowl onto a serving plate.\n"
            "    Slice 1 mango and arrange slices on top.\n\n"
            "  Serve together and ENJOY your meal!"
        ),
    },
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def clear():
    os.system("cls" if os.name == "nt" else "clear")


def fmt_clock(dt: datetime) -> str:
    return dt.strftime("%I:%M %p")


def fmt_countdown(seconds: float) -> str:
    if seconds <= 0:
        return "NOW"
    m, s = divmod(int(seconds), 60)
    return f"{m}m {s:02d}s" if m else f"{s}s"


def dish_color(dish: str) -> str:
    return {
        "STICKY RICE": C.YELLOW,
        "JAPCHAE":     C.CYAN,
        "BOTH":        C.GREEN,
    }.get(dish, C.WHITE)


def dish_tag(dish: str) -> str:
    col = dish_color(dish)
    label = "🎉 BOTH" if dish == "BOTH" else dish
    return f"{col}{C.BOLD}[{label}]{C.RESET}"


def progress_bar(elapsed_frac: float, width: int = 22) -> str:
    elapsed_frac = max(0.0, min(1.0, elapsed_frac))
    filled = int(width * elapsed_frac)
    bar = f"{C.GREEN}{'█' * filled}{C.DIM}{'░' * (width - filled)}{C.RESET}"
    return f"[{bar}]"


# ── Schedule display ──────────────────────────────────────────────────────────

def print_schedule(serve_time: datetime) -> None:
    W = 64
    print(f"\n{C.BOLD}{C.WHITE}{'═' * W}{C.RESET}")
    print(f"{C.BOLD}  📋  FULL COOKING SCHEDULE{C.RESET}")
    print(f"  Target meal time: {C.GREEN}{C.BOLD}{fmt_clock(serve_time)}{C.RESET}")
    print(f"  Start cooking at: {C.YELLOW}{C.BOLD}"
          f"{fmt_clock(serve_time - timedelta(minutes=40))}{C.RESET}")
    print(f"{C.BOLD}{C.WHITE}{'─' * W}{C.RESET}")

    for step in sorted(STEPS, key=lambda s: -s["start_at"]):
        start = serve_time - timedelta(minutes=step["start_at"])
        tag   = dish_tag(step["dish"])
        when  = f"T-{step['start_at']}m" if step["start_at"] else "SERVE "
        dur   = f"({step['duration']} min)" if step["duration"] else ""
        print(f"  {C.DIM}{fmt_clock(start)}{C.RESET}  "
              f"{C.BOLD}{when:7s}{C.RESET}  {tag}  {step['title']}  {C.DIM}{dur}{C.RESET}")

    print(f"{C.BOLD}{C.WHITE}{'═' * W}{C.RESET}\n")


# ── Live timer ────────────────────────────────────────────────────────────────

def run_timer(serve_time: datetime) -> None:
    W = 64

    while True:
        now             = datetime.now()
        secs_to_serve   = (serve_time - now).total_seconds()

        clear()

        # Header
        print(f"{C.BOLD}{C.WHITE}{'═' * W}{C.RESET}")
        print(f"{C.BOLD}  🍳  Japchae  +  Mango Coconut Sticky Rice{C.RESET}")
        print(f"{C.BOLD}{C.WHITE}{'─' * W}{C.RESET}")
        print(f"  Now:        {C.CYAN}{fmt_clock(now)}{C.RESET}")

        if secs_to_serve > 0:
            print(f"  Serve in:   {C.GREEN}{C.BOLD}{fmt_countdown(secs_to_serve)}{C.RESET}"
                  f"  {C.DIM}({fmt_clock(serve_time)}){C.RESET}")
        else:
            print(f"  {C.BG_GRN}{C.BOLD}   🎉  TIME TO EAT! 🎉   {C.RESET}")

        # Classify steps
        active_steps    = []
        upcoming_steps  = []
        done_steps      = []

        for step in STEPS:
            step_start = serve_time - timedelta(minutes=step["start_at"])
            step_end   = (step_start + timedelta(minutes=step["duration"])
                          if step["duration"] > 0
                          else serve_time + timedelta(seconds=30))

            secs_to_start = (step_start - now).total_seconds()
            secs_to_end   = (step_end   - now).total_seconds()

            if secs_to_start > 0:
                upcoming_steps.append((step, secs_to_start, step_start))
            elif secs_to_end > 0 or step["duration"] == 0:
                active_steps.append((step, secs_to_start, secs_to_end))
            else:
                done_steps.append(step)

        # ── Active steps
        if active_steps:
            print(f"\n{C.BG_RED}{C.BOLD}  ▶ DO THIS NOW  {C.RESET}")
            for step, secs_since_start, secs_to_end in active_steps:
                tag = dish_tag(step["dish"])
                print(f"\n  {tag}  {C.BOLD}{step['title']}{C.RESET}")
                if step["duration"] > 0:
                    total_secs  = step["duration"] * 60
                    elapsed     = total_secs - secs_to_end
                    frac        = elapsed / total_secs
                    remaining   = max(0, secs_to_end)
                    print(f"  {progress_bar(frac)}  "
                          f"{C.YELLOW}{fmt_countdown(remaining)} remaining{C.RESET}")
                for line in step["instruction"].split("\n"):
                    print(f"  {C.DIM}{line}{C.RESET}")

        # ── Upcoming steps (show next 3)
        upcoming_sorted = sorted(upcoming_steps, key=lambda x: x[1])
        if upcoming_sorted:
            print(f"\n  {C.BOLD}⏳ COMING UP:{C.RESET}")
            for step, secs_away, step_start in upcoming_sorted[:3]:
                tag = dish_tag(step["dish"])
                if secs_away < 90:
                    urgency = f"{C.RED}{C.BOLD} ⚠  START IN {fmt_countdown(secs_away)}!{C.RESET}"
                elif secs_away < 300:
                    urgency = f"{C.YELLOW}  in {fmt_countdown(secs_away)}{C.RESET}"
                else:
                    urgency = f"{C.DIM}  in {fmt_countdown(secs_away)}  ({fmt_clock(step_start)}){C.RESET}"
                print(f"  {tag}  {step['title']}{urgency}")

        # ── Completed steps summary
        if done_steps:
            names = [s["title"] for s in done_steps]
            summary = ", ".join(names[-3:])
            extra   = f" (+{len(names)-3} more)" if len(names) > 3 else ""
            print(f"\n  {C.DIM}✓ Done: {summary}{extra}{C.RESET}")

        print(f"\n{C.BOLD}{C.WHITE}{'═' * W}{C.RESET}")
        print(f"  {C.DIM}Ctrl+C to quit{C.RESET}")

        # Auto-exit 5 minutes after serve time
        if secs_to_serve < -300:
            print(f"\n  {C.GREEN}{C.BOLD}Bon appétit! Timer finished.{C.RESET}\n")
            break

        time.sleep(1)


# ── Entry point ───────────────────────────────────────────────────────────────

def parse_time_input(raw: str) -> datetime | None:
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


def main() -> None:
    print(f"\n{C.BOLD}{C.MAGENTA}"
          f"🥭  Japchae + Mango Coconut Sticky Rice — Cooking Timer  🍚"
          f"{C.RESET}")
    print(f"{C.DIM}  Both dishes are timed to finish together in ~40 minutes.{C.RESET}\n")

    serve_time: datetime | None = None

    while serve_time is None:
        print(f"  {C.CYAN}1{C.RESET})  Start cooking now  (eat in ~40 min)")
        print(f"  {C.CYAN}2{C.RESET})  I want to eat at a specific time")
        print(f"  {C.CYAN}3{C.RESET})  Show the full schedule first, then decide")
        choice = input(f"\n{C.BOLD}  Choice [1/2/3]: {C.RESET}").strip()

        if choice in ("1", ""):
            serve_time = datetime.now() + timedelta(minutes=40)

        elif choice == "2":
            raw = input("  Enter meal time (e.g. 7:30 PM or 19:30): ")
            parsed = parse_time_input(raw)
            if parsed is None:
                print(f"  {C.RED}Couldn't parse that. Try '7:30 PM' or '19:30'.{C.RESET}\n")
            else:
                serve_time = parsed

        elif choice == "3":
            preview = datetime.now() + timedelta(minutes=40)
            print_schedule(preview)
            raw = input("  Enter meal time (or press Enter for +40 min from now): ").strip()
            if raw == "":
                serve_time = preview
            else:
                parsed = parse_time_input(raw)
                if parsed is None:
                    print(f"  {C.RED}Couldn't parse that.{C.RESET}\n")
                else:
                    serve_time = parsed
        else:
            print(f"  {C.RED}Please enter 1, 2, or 3.{C.RESET}\n")

    print_schedule(serve_time)

    start_cooking = serve_time - timedelta(minutes=40)
    now           = datetime.now()
    secs_to_start = (start_cooking - now).total_seconds()

    if secs_to_start > 90:
        print(f"  {C.YELLOW}⚠  Don't start yet — begin cooking at "
              f"{C.BOLD}{fmt_clock(start_cooking)}{C.RESET}"
              f"{C.YELLOW} (in {fmt_countdown(secs_to_start)}){C.RESET}\n")
    elif secs_to_start > 0:
        print(f"  {C.RED}{C.BOLD}⚠  Start cooking in {fmt_countdown(secs_to_start)}!{C.RESET}\n")
    else:
        behind = fmt_countdown(-secs_to_start)
        print(f"  {C.RED}{C.BOLD}⚠  You should have started {behind} ago — jump in!{C.RESET}\n")

    input(f"  Press {C.BOLD}Enter{C.RESET} to launch the live timer…  ")

    try:
        run_timer(serve_time)
    except KeyboardInterrupt:
        print(f"\n\n  {C.YELLOW}Timer stopped. Happy cooking! 👨‍🍳{C.RESET}\n")


if __name__ == "__main__":
    main()

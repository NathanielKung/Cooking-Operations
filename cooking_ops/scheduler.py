"""
Given a list of recipes and a target serve time, build a flat chronological
schedule of cooking steps across all recipes.

Strategy
--------
Each recipe starts early enough that its last step ends exactly at serve_time.
Passive steps (simmering, baking…) are flagged so the user knows they can
work on another recipe during that window.
"""

from datetime import datetime, timedelta


def build_schedule(recipes: list[dict], serve_time: datetime) -> list[dict]:
    """
    Returns a flat list of step dicts sorted by start_time.

    Each dict has:
        recipe_id, recipe_title,
        step_index, step_total,
        text, is_passive,
        start_time (datetime), end_time (datetime), duration_secs (int)
    """
    scheduled: list[dict] = []

    for recipe in recipes:
        steps = recipe.get("steps", [])
        if not steps:
            continue

        total_secs = sum(s["duration_secs"] for s in steps)
        cursor = serve_time - timedelta(seconds=total_secs)

        for step in steps:
            dur = step["duration_secs"]
            scheduled.append(
                {
                    "recipe_id":    recipe["id"],
                    "recipe_title": recipe["title"],
                    "step_index":   step["index"],
                    "step_total":   len(steps),
                    "text":         step["text"],
                    "is_passive":   step.get("is_passive", False),
                    "start_time":   cursor,
                    "end_time":     cursor + timedelta(seconds=dur),
                    "duration_secs": dur,
                }
            )
            cursor += timedelta(seconds=dur)

    scheduled.sort(key=lambda s: s["start_time"])
    return scheduled


def earliest_start(recipes: list[dict], serve_time: datetime) -> datetime:
    """Return the earliest moment the user must be in the kitchen."""
    if not recipes:
        return serve_time
    max_secs = max(
        sum(s["duration_secs"] for s in r.get("steps", []))
        for r in recipes
    )
    return serve_time - timedelta(seconds=max_secs)

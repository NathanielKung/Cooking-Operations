"""
Fetch a recipe from a URL and parse it into a structured dict.

Tries three strategies in order:
  1. recipe-scrapers (wild_mode) — handles 500+ sites via schema.org
  2. Custom JSON-LD parser — handles @graph arrays that recipe-scrapers misses
  3. WPRM HTML parser — handles WordPress Recipe Maker plugin pages
"""

import json
import re
from datetime import datetime

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    )
}


# ── Duration estimation ───────────────────────────────────────────────────────

_PASSIVE_KEYWORDS = (
    "simmer", "bake", "roast", "rest", "cool", "chill",
    "refrigerate", "marinate", "rise", "stand", "freeze",
    "soak", "steep", "set aside",
)
_ACTIVE_COOK_KEYWORDS = (
    "fry", "sauté", "saute", "boil", "blanch", "grill",
    "broil", "steam", "stir fry", "stir-fry",
)
_MIX_KEYWORDS  = ("mix", "stir", "whisk", "combine", "blend", "toss", "fold")
_PREP_KEYWORDS = (
    "chop", "slice", "dice", "cut", "mince", "peel", "grate",
    "shred", "trim", "season", "pat dry",
)


def estimate_step_duration(text: str) -> int:
    t = text.lower()

    m = re.search(r"(\d+)\s*[-–]\s*(\d+)\s*(min|minute|hour|hr|sec)", t)
    if m:
        lo, hi, unit = int(m.group(1)), int(m.group(2)), m.group(3)
        avg = (lo + hi) / 2
        return int(avg * (3600 if unit in ("hour","hr") else 1 if unit == "sec" else 60))

    m = re.search(r"(\d+(?:\.\d+)?)\s*(hour|hr)", t)
    if m:
        return int(float(m.group(1)) * 3600)

    m = re.search(r"(\d+)\s*(min|minute)", t)
    if m:
        return int(m.group(1)) * 60

    m = re.search(r"(\d+)\s*(sec|second)", t)
    if m:
        return int(m.group(1))

    if any(w in t for w in _PASSIVE_KEYWORDS + _ACTIVE_COOK_KEYWORDS):
        return 10 * 60
    if any(w in t for w in _MIX_KEYWORDS):
        return 2 * 60
    if any(w in t for w in _PREP_KEYWORDS):
        return 5 * 60
    return 3 * 60


def is_passive_step(text: str) -> bool:
    return any(w in text.lower() for w in _PASSIVE_KEYWORDS)


def build_steps(instructions: list[str]) -> list[dict]:
    steps = []
    for i, raw in enumerate(instructions):
        text = raw.strip()
        if not text:
            continue
        steps.append({
            "index":         i + 1,
            "text":          text,
            "duration_secs": estimate_step_duration(text),
            "is_passive":    is_passive_step(text),
        })
    return steps


def _parse_iso_duration(iso: str | None) -> int | None:
    """Convert ISO 8601 duration (PT30M, PT1H20M) to minutes."""
    if not iso:
        return None
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    if not m:
        return None
    days, hours, mins, secs = (int(g or 0) for g in m.groups())
    total = days * 1440 + hours * 60 + mins + secs // 60
    return total or None


# ── Strategy 1: recipe-scrapers ───────────────────────────────────────────────

def _try_recipe_scrapers(html: str, url: str) -> dict | None:
    try:
        from recipe_scrapers import scrape_html
        scraper = scrape_html(html, org_url=url, wild_mode=True)

        try:
            raw_instr = scraper.instructions_list()
        except Exception:
            try:
                raw = scraper.instructions()
                raw_instr = [
                    l.strip()
                    for l in re.split(r"\n+|(?<=\.)\s+(?=[A-Z])", raw)
                    if l.strip()
                ]
            except Exception:
                raw_instr = []

        if not raw_instr:
            return None

        def _safe(fn):
            try:
                v = fn()
                return v if v else None
            except Exception:
                return None

        steps      = build_steps(raw_instr)
        total_time = _safe(scraper.total_time)
        prep_time  = _safe(scraper.prep_time)
        cook_time  = _safe(scraper.cook_time)
        ingredients = _safe(scraper.ingredients) or []
        servings    = str(_safe(scraper.yields) or "")
        title       = _safe(scraper.title) or url

        if not total_time:
            total_time = max(1, sum(s["duration_secs"] for s in steps) // 60)

        return {
            "title": title, "url": url,
            "total_time": total_time, "prep_time": prep_time, "cook_time": cook_time,
            "servings": servings, "ingredients": ingredients, "steps": steps,
        }
    except Exception:
        return None


# ── Strategy 2: JSON-LD @graph parser ────────────────────────────────────────

def _try_json_ld(html: str, url: str) -> dict | None:
    """Find Recipe schema in JSON-LD, including when nested inside @graph."""
    blocks = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html, re.S | re.I
    )
    schema: dict | None = None
    for block in blocks:
        try:
            data = json.loads(block.strip())
        except Exception:
            continue

        # Unwrap @graph
        if isinstance(data, dict) and "@graph" in data:
            for node in data["@graph"]:
                if isinstance(node, dict) and node.get("@type") in ("Recipe", ["Recipe"]):
                    schema = node
                    break
        elif isinstance(data, list):
            for node in data:
                if isinstance(node, dict) and node.get("@type") in ("Recipe", ["Recipe"]):
                    schema = node
                    break
        elif isinstance(data, dict) and data.get("@type") in ("Recipe", ["Recipe"]):
            schema = data

        if schema:
            break

    if not schema:
        return None

    # Extract instructions
    raw_instr_field = schema.get("recipeInstructions", [])
    raw_instr: list[str] = []
    if isinstance(raw_instr_field, str):
        raw_instr = [l.strip() for l in re.split(r"\n+", raw_instr_field) if l.strip()]
    elif isinstance(raw_instr_field, list):
        for item in raw_instr_field:
            if isinstance(item, str):
                raw_instr.append(item.strip())
            elif isinstance(item, dict):
                # HowToStep or HowToSection
                if item.get("@type") == "HowToSection":
                    for sub in item.get("itemListElement", []):
                        if isinstance(sub, dict):
                            raw_instr.append(sub.get("text", "").strip())
                else:
                    raw_instr.append(item.get("text", "").strip())

    raw_instr = [t for t in raw_instr if t]
    if not raw_instr:
        return None

    # Extract ingredients
    ing_field = schema.get("recipeIngredient", [])
    ingredients = ing_field if isinstance(ing_field, list) else []

    # Extract times
    total_time = _parse_iso_duration(schema.get("totalTime"))
    prep_time  = _parse_iso_duration(schema.get("prepTime"))
    cook_time  = _parse_iso_duration(schema.get("cookTime"))

    steps = build_steps(raw_instr)
    if not total_time:
        total_time = max(1, sum(s["duration_secs"] for s in steps) // 60)

    # Yield / servings
    yield_field = schema.get("recipeYield", "")
    servings    = yield_field if isinstance(yield_field, str) else (yield_field[0] if yield_field else "")

    return {
        "title":      schema.get("name", url),
        "url":        url,
        "total_time": total_time,
        "prep_time":  prep_time,
        "cook_time":  cook_time,
        "servings":   str(servings),
        "ingredients": ingredients,
        "steps":      steps,
    }


# ── Strategy 3: WPRM HTML parser ─────────────────────────────────────────────

def _try_wprm(html: str, url: str) -> dict | None:
    """Parse WordPress Recipe Maker (WPRM) plugin markup."""
    from html.parser import HTMLParser

    if "wprm-recipe" not in html:
        return None

    # Look for the JSON data that WPRM embeds as a JS variable
    m = re.search(r'wprm_recipes\s*=\s*(\{.*?\});', html, re.S)
    if m:
        try:
            data = json.loads(m.group(1))
            recipe_data = next(iter(data.values()))

            def _clean(s: str) -> str:
                return re.sub(r"<[^>]+>", "", s).strip()

            instructions: list[str] = []
            for group in recipe_data.get("instructions", []):
                for step in group.get("instructions", []):
                    text = _clean(step.get("text", ""))
                    if text:
                        instructions.append(text)

            ingredients: list[str] = []
            for group in recipe_data.get("ingredients", []):
                for ing in group.get("ingredients", []):
                    parts = [
                        ing.get("amount", ""), ing.get("unit", ""),
                        _clean(ing.get("name", "")), _clean(ing.get("notes", "")),
                    ]
                    line = " ".join(p for p in parts if p).strip()
                    if line:
                        ingredients.append(line)

            steps = build_steps(instructions)
            total_time = (recipe_data.get("total_time") or None)
            if not total_time:
                total_time = max(1, sum(s["duration_secs"] for s in steps) // 60)

            return {
                "title":       recipe_data.get("name", url),
                "url":         url,
                "total_time":  total_time,
                "prep_time":   recipe_data.get("prep_time") or None,
                "cook_time":   recipe_data.get("cook_time") or None,
                "servings":    str(recipe_data.get("servings", "")),
                "ingredients": ingredients,
                "steps":       steps,
            }
        except Exception:
            pass

    return None


# ── Public API ────────────────────────────────────────────────────────────────

def scrape_recipe(url: str) -> dict:
    """
    Scrape *url* and return a structured recipe dict.
    Raises ValueError with a human-readable message if scraping fails.
    """
    try:
        resp = requests.get(url, headers=_HEADERS, timeout=15, verify=False)
        resp.raise_for_status()
        html = resp.text
    except Exception as exc:
        raise ValueError(f"Could not fetch {url!r}: {exc}") from exc

    for strategy in (_try_recipe_scrapers, _try_json_ld, _try_wprm):
        result = strategy(html, url)
        if result:
            result["id"]       = ""
            result["added_at"] = datetime.now().isoformat()
            return result

    raise ValueError(
        f"Could not find recipe data at {url!r}.\n"
        "The page may not contain structured recipe markup.\n"
        "Try a URL from a major recipe site (AllRecipes, Food Network, BBC Good Food, etc.)"
    )

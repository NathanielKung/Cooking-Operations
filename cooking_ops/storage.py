"""
Persist recipes as JSON files in the recipes/ directory.
"""

import json
import uuid
from pathlib import Path

RECIPES_DIR = Path(__file__).parent.parent / "recipes"


def _ensure_dir() -> None:
    RECIPES_DIR.mkdir(exist_ok=True)


def save_recipe(recipe: dict) -> str:
    """Save *recipe* to disk, assign a new ID, return that ID."""
    _ensure_dir()
    rid = uuid.uuid4().hex[:8]
    recipe = {**recipe, "id": rid}
    (RECIPES_DIR / f"{rid}.json").write_text(
        json.dumps(recipe, indent=2, ensure_ascii=False)
    )
    return rid


def load_recipe(rid: str) -> dict:
    _ensure_dir()
    path = RECIPES_DIR / f"{rid}.json"
    if not path.exists():
        raise KeyError(f"No recipe with id {rid!r}")
    return json.loads(path.read_text())


def list_recipes() -> list[dict]:
    _ensure_dir()
    recipes = []
    for path in sorted(RECIPES_DIR.glob("*.json")):
        try:
            recipes.append(json.loads(path.read_text()))
        except Exception:
            pass
    return recipes


def delete_recipe(rid: str) -> None:
    _ensure_dir()
    path = RECIPES_DIR / f"{rid}.json"
    if not path.exists():
        raise KeyError(f"No recipe with id {rid!r}")
    path.unlink()

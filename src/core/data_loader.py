"""JSON data loader and schema repository for ÉTRAVEN."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

from src.config import DATA_DIR


@dataclass
class GameDatabase:
    """In-memory repository of JSON game definitions."""

    player: Dict[str, Any]
    weapons: Dict[str, Dict[str, Any]]
    techniques: Dict[str, Dict[str, Any]]
    items: Dict[str, Dict[str, Any]]
    monsters: Dict[str, Dict[str, Any]]


def _load_json(path: Path) -> Any:
    if not path.exists():
        raise FileNotFoundError(f"Required data file missing: {path}")
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_game_database(data_dir: Path = DATA_DIR) -> GameDatabase:
    """Load and validate all core JSON databases."""
    player = _load_json(data_dir / "player.json")
    weapons = _load_json(data_dir / "weapons.json")
    techniques = _load_json(data_dir / "techniques.json")
    items = _load_json(data_dir / "items.json")
    monsters = _load_json(data_dir / "monsters.json")

    if player.get("weapon_id") not in weapons:
        raise ValueError(f"Player weapon_id '{player.get('weapon_id')}' not found in weapons.json")
    for tech_id in player.get("techniques", []):
        if tech_id not in techniques:
            raise ValueError(f"Player technique '{tech_id}' not found in techniques.json")
    for entry in player.get("starting_items", []):
        if entry.get("item_id") not in items:
            raise ValueError(f"Starting item '{entry.get('item_id')}' not found in items.json")

    return GameDatabase(
        player=player,
        weapons=weapons,
        techniques=techniques,
        items=items,
        monsters=monsters,
    )

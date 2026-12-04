"""Entry point for ÉTRAVEN — 2D Side-View Monster Hunting RPG Combat Prototype."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Ensure project root is importable when launched from any working directory
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.app import GameApp


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ÉTRAVEN — 2D Anime Monster Hunting RPG Combat Prototype")
    parser.add_argument(
        "--battle",
        choices=["frostfang", "carapax"],
        default=None,
        help="Jump directly into battle against Frostfang or Carapax.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.battle:
        app = GameApp(start_scene="battle", monster_id=args.battle)
    else:
        app = GameApp(start_scene="title", monster_id="frostfang")
    app.run()


if __name__ == "__main__":
    main()

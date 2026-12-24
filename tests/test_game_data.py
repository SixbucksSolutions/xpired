from pathlib import Path

from xpired import game_data

FILE = Path(__file__).parents[1] / "engine" / "data" / "game.json"


def test_the_data_of_the_sim_engine_in_rust_is_up_to_date() -> None:
    assert FILE.read_text(encoding="utf-8") == game_data.generate(), "Run `uv run xpired data`"

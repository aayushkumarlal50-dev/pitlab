"""PitLab — teaching project for open-pit optimisation and information value."""

from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def config():
    with (ROOT / "config.toml").open("rb") as stream:
        return tomllib.load(stream)

from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).parent.parent


def load_yaml(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_global_settings() -> dict:
    return load_yaml(PROJECT_ROOT / "config" / "global_settings.yaml")


def load_series_bible(category: str, series_id: str) -> dict:
    return load_yaml(PROJECT_ROOT / "series_bibles" / category / f"{series_id}.yaml")


def load_episode_config(episode_dir: Path) -> dict:
    path = episode_dir / "episode_config.yaml"
    if not path.exists():
        return {}
    return load_yaml(path)


def resolve_episode_dir(
    category: str,
    series_id: str,
    default_season: str = "staffel_01",
    default_episode: str = "episode_01",
) -> Path:
    """Ermittelt den Episoden-Ordner anhand der episode_config.yaml."""
    from utils.file_manager import get_episode_dir

    default_dir = get_episode_dir(category, series_id, default_season, default_episode)
    episode_config = load_episode_config(default_dir)
    season = episode_config.get("season", default_season)
    episode = episode_config.get("episode", default_episode)
    return get_episode_dir(category, series_id, season, episode)

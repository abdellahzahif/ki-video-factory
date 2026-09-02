from pathlib import Path
import yaml

from utils.file_manager import get_episode_dir, get_next_episode_dir, get_next_episode_info

PROJECT_ROOT = Path(__file__).parent.parent


def load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def save_yaml(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True)


def load_global_settings() -> dict:
    return load_yaml(PROJECT_ROOT / "config" / "global_settings.yaml")


def load_series_bible(category: str, series_id: str) -> dict:
    return load_yaml(PROJECT_ROOT / "series_bibles" / category / f"{series_id}.yaml")


def load_episode_config(episode_dir: Path) -> dict:
    path = episode_dir / "episode_config.yaml"
    return load_yaml(path)


def save_episode_config(episode_dir: Path, config: dict) -> None:
    path = episode_dir / "episode_config.yaml"
    save_yaml(path, config)


def resolve_episode_dir(
    category: str,
    series_id: str,
    default_season: str = "staffel_01",
    default_episode: str | None = None,
    topic: str | None = None,
    auto_increment: bool = True,
) -> Path:
    """
    Ermittelt den Episoden-Ordner:
    - Wenn auto_increment=True und kein default_episode vorgegeben ist,
      wird automatisch die nächste freie Episode (z.B. episode_02) ermittelt.
    - Andernfalls wird der angegebene Pfad verwendet.
    """
    if auto_increment and default_episode is None:
        return get_next_episode_dir(category, series_id, season=default_season, topic=topic)

    episode = default_episode or "episode_01"
    return get_episode_dir(category, series_id, default_season, episode)

import re
from pathlib import Path
import yaml


def get_episode_dir(category: str, series: str, season: str, episode: str, base_dir: Path | None = None) -> Path:
    """Baut den Pfad für eine Episode dynamisch zusammen und erstellt die Ordner."""
    root = base_dir if base_dir is not None else Path("output")
    path = root / category / series / season / episode
    path.mkdir(parents=True, exist_ok=True)

    # Direkt auch die Unterordner für Audio, Bilder und Temp anrichten
    (path / "audio").mkdir(exist_ok=True)
    (path / "images").mkdir(exist_ok=True)
    (path / "temp").mkdir(exist_ok=True)

    return path


def find_existing_seasons(category: str, series: str, base_dir: Path | None = None) -> list[tuple[int, str, Path]]:
    """Findet alle existierenden Staffeln für eine Serie, sortiert nach Staffelnummer."""
    root = base_dir if base_dir is not None else Path("output")
    series_dir = root / category / series

    if not series_dir.exists():
        return []

    seasons = []
    for item in series_dir.iterdir():
        if item.is_dir():
            match = re.match(r"^(?:staffel|season)_(\d+)$", item.name, flags=re.IGNORECASE)
            if match:
                seasons.append((int(match.group(1)), item.name, item))

    seasons.sort(key=lambda x: x[0])
    return seasons


def find_existing_episodes(season_dir: Path) -> list[tuple[int, str, Path]]:
    """Findet alle existierenden Episoden in einem Staffelordner, sortiert nach Episodennummer."""
    if not season_dir.exists():
        return []

    episodes = []
    for item in season_dir.iterdir():
        if item.is_dir():
            match = re.match(r"^(?:episode|ep|folge)_(\d+)$", item.name, flags=re.IGNORECASE)
            if match:
                episodes.append((int(match.group(1)), item.name, item))

    episodes.sort(key=lambda x: x[0])
    return episodes


def is_episode_occupied(episode_dir: Path) -> bool:
    """Prüft, ob in einem Episodenordner bereits Inhalte (Skript, Video, Metadata etc.) vorhanden sind."""
    if not episode_dir.exists():
        return False

    markers = [
        episode_dir / "final_video.mp4",
        episode_dir / "script.json",
        episode_dir / "script.txt",
        episode_dir / "metadata.json",
        episode_dir / "episode_config.yaml",
    ]

    for marker in markers:
        if marker.exists():
            return True

    # Prüfen, ob in Unterordnern Bilder oder Audio liegen
    audio_files = list((episode_dir / "audio").glob("*")) if (episode_dir / "audio").exists() else []
    image_files = list((episode_dir / "images").glob("*.png")) if (episode_dir / "images").exists() else []

    return bool(audio_files or image_files)


def get_next_episode_info(
    category: str,
    series: str,
    season: str | None = None,
    base_dir: Path | None = None,
) -> tuple[str, str, int]:
    """
    Ermittelt die nächste freie Staffel und Episode für eine Serie.
    Gibt (season_str, episode_str, episode_number) zurück, z.B. ('staffel_01', 'episode_02', 2).
    """
    root = base_dir if base_dir is not None else Path("output")

    if season is None:
        seasons = find_existing_seasons(category, series, base_dir=root)
        if seasons:
            season_str = seasons[-1][1]  # Höchste existierende Staffel
            season_dir = seasons[-1][2]
        else:
            season_str = "staffel_01"
            season_dir = root / category / series / season_str
    else:
        season_str = season
        season_dir = root / category / series / season_str

    episodes = find_existing_episodes(season_dir)

    if not episodes:
        return season_str, "episode_01", 1

    highest_num, highest_name, highest_dir = episodes[-1]

    if is_episode_occupied(highest_dir):
        next_num = highest_num + 1
    else:
        # Falls der Ordner komplett leer ist, kann er verwendet werden
        next_num = highest_num

    return season_str, f"episode_{next_num:02d}", next_num


def get_next_episode_dir(
    category: str,
    series: str,
    season: str | None = None,
    topic: str | None = None,
    base_dir: Path | None = None,
) -> Path:
    """
    Erstellt automatisch den nächsten freien Episodenordner (z.B. episode_02)
    und legt falls gewünscht eine episode_config.yaml an.
    """
    season_str, episode_str, _ = get_next_episode_info(category, series, season=season, base_dir=base_dir)
    episode_dir = get_episode_dir(category, series, season_str, episode_str, base_dir=base_dir)

    config_path = episode_dir / "episode_config.yaml"
    if topic and not config_path.exists():
        config_data = {
            "season": season_str,
            "episode": episode_str,
            "topic": topic,
        }
        config_path.write_text(
            yaml.safe_dump(config_data, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )

    return episode_dir

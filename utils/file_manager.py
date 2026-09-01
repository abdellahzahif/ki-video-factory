from pathlib import Path

def get_episode_dir(category: str, series: str, season: str, episode: str) -> Path:
    """Baut den Pfad für eine Episode dynamisch zusammen und erstellt die Ordner."""
    path = Path("output") / category / series / season / episode
    path.mkdir(parents=True, exist_ok=True)
    
    # Direkt auch die Unterordner für Audio und Bilder anrichten
    (path / "audio").mkdir(exist_ok=True)
    (path / "images").mkdir(exist_ok=True)
    
    return path

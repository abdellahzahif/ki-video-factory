from pathlib import Path

from gtts import gTTS

from utils.logger import get_logger
from utils.metadata import is_step_complete, mark_step

logger = get_logger("audio_factory")


def run(episode_dir: Path, global_settings: dict, script_text: str | None = None) -> Path:
    """Generiert die Erzähler-Sprachdatei per gTTS aus dem Skript."""
    audio_path = episode_dir / "audio" / "erzaehler.mp3"

    if is_step_complete(episode_dir, "audio", [audio_path]):
        logger.info("Audio-Schritt bereits abgeschlossen – überspringe (%s)", audio_path)
        return audio_path

    logger.info("Audio-Fabrik: Generiere Sprachausgabe...")
    mark_step(episode_dir, "audio", "in_progress")

    if script_text is None:
        script_path = episode_dir / "script.txt"
        if not script_path.exists():
            mark_step(episode_dir, "audio", "failed")
            raise FileNotFoundError(f"Kein Skript gefunden: {script_path}")
        script_text = script_path.read_text(encoding="utf-8")

    language = global_settings.get("video", {}).get("default_language", "de")
    tts = gTTS(text=script_text[:1500], lang=language, slow=False)
    audio_path.parent.mkdir(exist_ok=True)
    tts.save(str(audio_path))

    mark_step(episode_dir, "audio", "completed", output=str(audio_path))
    logger.info("Sprachdatei erfolgreich gespeichert unter: %s", audio_path)
    return audio_path

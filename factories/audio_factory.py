import re
from pathlib import Path

from gtts import gTTS

from factories.script_models import EpisodeScript, Scene
from utils.ffmpeg_helper import require_ffmpeg, run_command
from utils.logger import get_logger
from utils.metadata import is_step_complete, mark_step

logger = get_logger("audio_factory")


def extract_scenes_from_text_fallback(script_text: str) -> list[tuple[int, str]]:
    """Extrahiert Szenennummern und Erzählertexte aus unstrukturiertem Text."""
    pattern = (
        r"(?is)(?:^|\n)(?:#{1,3}\s*)?SZENE\s+(\d+)[^\n]*\n"
        r"(.*?)(?=\n(?:#{1,3}\s*)?SZENE\s+\d+|\Z)"
    )
    matches = re.findall(pattern, script_text)
    if not matches:
        return [(1, script_text[:1500].strip())]

    scenes = []
    for num_str, block in matches:
        scene_num = int(num_str)
        narr_match = re.search(r"(?is)\*\*ERZÄHLER(?:\s*\(V\.O\.\))?:\*\*\s*(.*?)(?=\n\*\*(?:VISUELL|AUDIO|DIALOG)|\Z)", block)
        narration = narr_match.group(1).strip() if narr_match else block[:300]
        scenes.append((scene_num, narration))
    return scenes


def generate_silent_audio(output_path: Path, duration_seconds: float = 2.0) -> Path:
    """Generiert eine kurze Stille-MP3-Datei, falls eine Szene keinen Sprechertext hat."""
    ffmpeg, _ = require_ffmpeg()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    run_command(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"anullsrc=r=24000:cl=mono",
            "-t",
            str(duration_seconds),
            "-c:a",
            "libmp3lame",
            "-b:a",
            "128k",
            str(output_path),
        ],
        f"Generiere Stille für {output_path.name}",
    )
    return output_path


def generate_scene_audio_files(
    episode_dir: Path,
    scenes_data: list[tuple[int, str]],
    language: str = "de",
) -> list[Path]:
    """Generiert für jede Szene eine separate Audiodatei (audio/szene_01.mp3, audio/szene_02.mp3, ...)."""
    audio_dir = episode_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    generated_paths: list[Path] = []

    for scene_num, narration_text in scenes_data:
        scene_audio_path = audio_dir / f"szene_{scene_num:02d}.mp3"
        generated_paths.append(scene_audio_path)

        if scene_audio_path.exists() and scene_audio_path.stat().st_size > 512:
            logger.info("Szenen-Audio %02d existiert bereits – überspringe (%s)", scene_num, scene_audio_path)
            continue

        clean_text = narration_text.strip()
        if clean_text:
            logger.info(
                "Generiere Sprachausgabe für Szene %02d (%d Zeichen)...",
                scene_num,
                len(clean_text),
            )
            tts = gTTS(text=clean_text, lang=language, slow=False)
            tts.save(str(scene_audio_path))
        else:
            logger.info("Szene %02d hat keinen Sprechertext – erzeuge 2s Stille...", scene_num)
            generate_silent_audio(scene_audio_path, duration_seconds=2.0)

    return generated_paths


def combine_scene_audios_to_full_track(
    scene_audio_paths: list[Path],
    output_full_path: Path,
) -> Path:
    """Fügt alle Szenen-Audios zu einer vollständigen erzaehler.mp3-Gesamtspur zusammen."""
    if not scene_audio_paths:
        raise ValueError("Keine Szenen-Audiodateien zum Zusammenfügen vorhanden")

    if len(scene_audio_paths) == 1:
        import shutil
        shutil.copy2(scene_audio_paths[0], output_full_path)
        return output_full_path

    ffmpeg, _ = require_ffmpeg()
    concat_list_path = output_full_path.parent / "audio_concat.txt"
    lines = [f"file '{p.resolve()}'" for p in scene_audio_paths]
    concat_list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    run_command(
        [
            ffmpeg,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list_path),
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(output_full_path),
        ],
        "Füge Szenen-Audios zusammen",
    )
    if concat_list_path.exists():
        concat_list_path.unlink()

    return output_full_path


def run(
    episode_dir: Path,
    global_settings: dict,
    script_data: EpisodeScript | dict | str | None = None,
) -> list[Path]:
    """Generiert szene-spezifische Audiodateien (audio/szene_XX.mp3) und die Gesamtspur (audio/erzaehler.mp3)."""
    audio_dir = episode_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    full_audio_path = audio_dir / "erzaehler.mp3"

    scenes_data: list[tuple[int, str]] = []

    # 1. Szenen aus strukturierten Daten oder Dateien ermitteln
    if isinstance(script_data, EpisodeScript):
        scenes_data = [(s.scene_number, s.narration_text) for s in script_data.scenes]
    elif isinstance(script_data, dict) and "scenes" in script_data:
        scenes_data = [
            (int(s.get("scene_number", idx)), s.get("narration_text", ""))
            for idx, s in enumerate(script_data["scenes"], start=1)
        ]
    else:
        loaded_script = EpisodeScript.load_from_directory(episode_dir)
        if loaded_script:
            scenes_data = [(s.scene_number, s.narration_text) for s in loaded_script.scenes]
        else:
            script_path = episode_dir / "script.txt"
            if not script_path.exists():
                raise FileNotFoundError(f"Keine Skriptdaten gefunden in: {episode_dir}")
            scenes_data = extract_scenes_from_text_fallback(script_path.read_text(encoding="utf-8"))

    if not scenes_data:
        raise ValueError("Keine Szenen für die Audio-Generierung gefunden")

    expected_scene_paths = [audio_dir / f"szene_{num:02d}.mp3" for num, _ in scenes_data]
    all_required = expected_scene_paths + [full_audio_path]

    if is_step_complete(episode_dir, "audio", all_required):
        logger.info("Audio-Schritt bereits vollständig abgeschlossen – überspringe (%d Szenen-Audios)", len(expected_scene_paths))
        return expected_scene_paths

    logger.info("Audio-Fabrik: Starte szene-spezifische Audio-Generierung für %d Szenen...", len(scenes_data))
    mark_step(episode_dir, "audio", "in_progress", scene_count=len(scenes_data))

    language = global_settings.get("video", {}).get("default_language", "de")
    scene_paths = generate_scene_audio_files(episode_dir, scenes_data, language=language)

    # Gesamtspur erstellen
    combine_scene_audios_to_full_track(scene_paths, full_audio_path)

    mark_step(
        episode_dir,
        "audio",
        "completed",
        output=[str(p) for p in scene_paths] + [str(full_audio_path)],
        scene_count=len(scene_paths),
    )
    logger.info("Audio-Fabrik abgeschlossen: %d Szenen-Audiodateien und erzaehler.mp3 bereit.", len(scene_paths))
    return scene_paths

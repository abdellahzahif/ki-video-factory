import re
from pathlib import Path

from utils.ffmpeg_helper import (
    FFmpegError,
    get_media_duration,
    is_valid_video,
    require_ffmpeg,
    resolve_resolution,
    run_command,
)
from utils.logger import get_logger
from utils.metadata import is_step_complete, mark_step

logger = get_logger("assembler_factory")


def _collect_scene_images(images_dir: Path) -> list[Path]:
    """Sammelt alle Szenenbilder sortiert nach Szenennummer (szene_01.png, szene_02.png, ...)."""
    return sorted(images_dir.glob("szene_*.png"))


def _scale_filter(width: int, height: int, fps: int) -> str:
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
        f"setsar=1,fps={fps},format=yuv420p"
    )


def _resolve_scene_audio(audio_dir: Path, scene_number: int) -> Path | None:
    """Findet die spezifische Audiodatei für eine Szene (z.B. szene_01.mp3)."""
    candidate = audio_dir / f"szene_{scene_number:02d}.mp3"
    if candidate.exists() and candidate.stat().st_size > 0:
        return candidate
    return None


def _create_scene_clip(
    image_path: Path,
    audio_path: Path | None,
    scene_number: int,
    output_clip_path: Path,
    temp_dir: Path,
    global_settings: dict,
) -> tuple[Path, float]:
    """
    Erstellt einen frame-synchronen Einzel-Videoclip für eine Szene:
    - Bild wird exakt für die Dauer der Sprachaufnahme angezeigt.
    - Falls kein Audio existiert, wird eine konfigurierte Mindestdauer verwendet.
    """
    ffmpeg, _ = require_ffmpeg()
    video_settings = global_settings.get("video", {})
    assembler_config = global_settings.get("assembler", {})

    width, height = resolve_resolution(video_settings.get("resolution", "1080p"))
    fps = int(video_settings.get("fps", 30))
    min_duration = float(assembler_config.get("min_scene_duration_seconds", 2.0))

    if audio_path and audio_path.exists():
        raw_audio_dur = get_media_duration(audio_path)
        scene_duration = max(raw_audio_dur, min_duration)

        # Falls scene_duration > raw_audio_dur, Audio mit Stille auffüllen (apad)
        audio_filter = f"apad=whole_dur={scene_duration:.3f}"

        command = [
            ffmpeg,
            "-y",
            "-loop",
            "1",
            "-t",
            f"{scene_duration:.3f}",
            "-i",
            str(image_path),
            "-i",
            str(audio_path),
            "-vf",
            _scale_filter(width, height, fps),
            "-af",
            audio_filter,
            "-c:v",
            assembler_config.get("video_codec", "libx264"),
            "-pix_fmt",
            assembler_config.get("pixel_format", "yuv420p"),
            "-c:a",
            assembler_config.get("audio_codec", "aac"),
            "-b:a",
            "192k",
            "-shortest",
            str(output_clip_path),
        ]
    else:
        # Keine Audiodatei: Bild mit Stille-Audiospur erzeugen
        scene_duration = float(assembler_config.get("fixed_scene_duration_seconds", 5.0))
        command = [
            ffmpeg,
            "-y",
            "-loop",
            "1",
            "-t",
            f"{scene_duration:.3f}",
            "-i",
            str(image_path),
            "-f",
            "lavfi",
            "-t",
            f"{scene_duration:.3f}",
            "-i",
            "anullsrc=r=44100:cl=stereo",
            "-vf",
            _scale_filter(width, height, fps),
            "-c:v",
            assembler_config.get("video_codec", "libx264"),
            "-pix_fmt",
            assembler_config.get("pixel_format", "yuv420p"),
            "-c:a",
            assembler_config.get("audio_codec", "aac"),
            "-b:a",
            "192k",
            str(output_clip_path),
        ]

    run_command(command, f"Erstelle synchronen Clip für Szene {scene_number:02d}")
    actual_duration = get_media_duration(output_clip_path)
    return output_clip_path, actual_duration


def _concat_clips(
    clip_paths: list[Path],
    output_path: Path,
    temp_dir: Path,
    global_settings: dict,
) -> Path:
    """Fügt alle synchronisierten Szenen-Clips nahtlos zusammen."""
    ffmpeg, _ = require_ffmpeg()
    assembler_config = global_settings.get("assembler", {})

    concat_file = temp_dir / "clips_concat.txt"
    lines = [f"file '{clip.resolve()}'" for clip in clip_paths]
    concat_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    run_command(
        [
            ffmpeg,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_file),
            "-c:v",
            assembler_config.get("video_codec", "libx264"),
            "-pix_fmt",
            assembler_config.get("pixel_format", "yuv420p"),
            "-c:a",
            assembler_config.get("audio_codec", "aac"),
            "-b:a",
            "192k",
            str(output_path),
        ],
        "Füge Szenen-Clips zusammen",
    )
    return output_path


def _prepend_intro(
    intro_path: Path,
    scenes_video_path: Path,
    output_path: Path,
    global_settings: dict,
) -> tuple[Path, float]:
    """Hängt das Intro-Video vor die Szenenfolge (unter Erhalt der Tonspuren)."""
    ffmpeg, _ = require_ffmpeg()
    video_settings = global_settings.get("video", {})
    assembler_config = global_settings.get("assembler", {})

    width, height = resolve_resolution(video_settings.get("resolution", "1080p"))
    fps = int(video_settings.get("fps", 30))
    intro_duration = get_media_duration(intro_path)

    scale = _scale_filter(width, height, fps)

    # Filter-Complex: Skalierung + Zusammenfügen von Bild und Ton
    filter_complex = (
        f"[0:v]{scale}[v0];"
        f"[1:v]{scale}[v1];"
        f"[0:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[a0];"
        f"[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[a1];"
        f"[v0][a0][v1][a1]concat=n=2:v=1:a=1[outv][outa]"
    )

    run_command(
        [
            ffmpeg,
            "-y",
            "-i",
            str(intro_path),
            "-i",
            str(scenes_video_path),
            "-filter_complex",
            filter_complex,
            "-map",
            "[outv]",
            "-map",
            "[outa]",
            "-c:v",
            assembler_config.get("video_codec", "libx264"),
            "-pix_fmt",
            assembler_config.get("pixel_format", "yuv420p"),
            "-c:a",
            assembler_config.get("audio_codec", "aac"),
            "-b:a",
            "192k",
            str(output_path),
        ],
        "Füge Intro und Szenen zusammen",
    )
    return output_path, intro_duration


def _resolve_intro_path(series_bible: dict) -> Path | None:
    category = series_bible.get("category", "")
    series_id = series_bible.get("series_id", "")
    intro_path = Path("assets") / category / series_id / "intro.mp4"
    if intro_path.exists():
        return intro_path
    logger.info("Kein Intro gefunden unter %s – fahre ohne Intro fort", intro_path)
    return None


def assemble_final_video(
    episode_dir: Path,
    global_settings: dict,
    series_bible: dict,
    final_video_path: Path,
) -> Path:
    """Schneidet alle Szenenbilder und szene-spezifischen Audiodateien synchron zusammen."""
    images_dir = episode_dir / "images"
    audio_dir = episode_dir / "audio"
    temp_dir = episode_dir / "temp"
    temp_dir.mkdir(parents=True, exist_ok=True)

    scene_images = _collect_scene_images(images_dir)
    if not scene_images:
        raise FileNotFoundError(f"Keine Szenenbilder gefunden in: {images_dir}")

    logger.info("Assembler: Starte szene-synchronen Schnitt für %d Szenenbilder...", len(scene_images))

    # 1. Für jedes Szenenbild den synchronen Clip erstellen
    scene_clips: list[Path] = []
    durations: list[float] = []

    for index, image_path in enumerate(scene_images, start=1):
        # Szenennummer aus Dateinamen ermitteln (szene_01.png -> 1)
        match = re.search(r"szene_(\d+)", image_path.name, flags=re.IGNORECASE)
        scene_num = int(match.group(1)) if match else index

        audio_path = _resolve_scene_audio(audio_dir, scene_num)
        clip_path = temp_dir / f"scene_{scene_num:02d}_clip.mp4"

        created_clip, clip_dur = _create_scene_clip(
            image_path,
            audio_path,
            scene_num,
            clip_path,
            temp_dir,
            global_settings,
        )
        scene_clips.append(created_clip)
        durations.append(clip_dur)

    logger.info(
        "Szenen-Clips erstellt (%d Clips, Gesamtlänge: %.2fs): %s",
        len(scene_clips),
        sum(durations),
        ", ".join(f"Szene {i+1}: {d:.2f}s" for i, d in enumerate(durations)),
    )

    # 2. Szenen-Clips zusammenfügen
    scenes_combined_path = temp_dir / "scenes_combined.mp4"
    _concat_clips(scene_clips, scenes_combined_path, temp_dir, global_settings)

    # 3. Intro hinzufügen falls vorhanden
    intro_path = _resolve_intro_path(series_bible)
    if intro_path and is_valid_video(intro_path):
        _prepend_intro(intro_path, scenes_combined_path, final_video_path, global_settings)
    else:
        import shutil
        shutil.copy2(scenes_combined_path, final_video_path)

    if not is_valid_video(final_video_path):
        raise FFmpegError(f"Fertiges Video ist ungültig oder hat 0s Dauer: {final_video_path}")

    final_duration = get_media_duration(final_video_path)
    logger.info("Finales szene-synchrones Video erfolgreich erstellt: %s (%.2fs)", final_video_path, final_duration)
    return final_video_path


def run(episode_dir: Path, global_settings: dict, series_bible: dict) -> Path:
    """Orchestriert den synchronen Videoschnitt und speichert final_video.mp4."""
    final_video_path = episode_dir / "final_video.mp4"

    if is_step_complete(episode_dir, "assembler", [final_video_path]) and is_valid_video(final_video_path):
        logger.info("Assembler-Schritt bereits abgeschlossen – überspringe (%s)", final_video_path)
        return final_video_path

    logger.info("Assembler-Fabrik: Starte szene-synchronen FFmpeg-Videoschnitt...")
    mark_step(episode_dir, "assembler", "in_progress")

    try:
        assemble_final_video(episode_dir, global_settings, series_bible, final_video_path)
    except Exception as exc:
        mark_step(episode_dir, "assembler", "failed", error=str(exc))
        logger.error("Assembler fehlgeschlagen: %s", exc)
        raise

    mark_step(episode_dir, "assembler", "completed", output=str(final_video_path))
    return final_video_path

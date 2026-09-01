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
    return sorted(images_dir.glob("szene_*.png"))


def _calculate_scene_durations(
    scene_count: int,
    total_duration: float,
    global_settings: dict,
) -> list[float]:
    assembler_config = global_settings.get("assembler", {})
    timing_mode = assembler_config.get("timing_mode", "proportional")
    min_duration = float(assembler_config.get("min_scene_duration_seconds", 2))

    if scene_count <= 0:
        raise ValueError("Keine Szenenbilder für den Videoschnitt vorhanden")

    if timing_mode == "fixed":
        fixed_duration = float(assembler_config.get("fixed_scene_duration_seconds", 5))
        durations = [max(fixed_duration, min_duration)] * scene_count
    else:
        duration_per_scene = total_duration / scene_count
        durations = [max(duration_per_scene, min_duration) for _ in range(scene_count)]

        duration_sum = sum(durations)
        if duration_sum > total_duration:
            scale = total_duration / duration_sum
            durations = [duration * scale for duration in durations]

    return durations


def _scale_filter(width: int, height: int, fps: int) -> str:
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
        f"setsar=1,fps={fps},format=yuv420p"
    )


def _write_image_concat_file(images: list[Path], durations: list[float], concat_file: Path) -> None:
    lines: list[str] = ["ffconcat version 1.0"]
    for image_path, duration in zip(images, durations):
        escaped = str(image_path.resolve()).replace("'", r"'\''")
        lines.append(f"file '{escaped}'")
        lines.append(f"duration {duration:.3f}")

    last_image = str(images[-1].resolve()).replace("'", r"'\''")
    lines.append(f"file '{last_image}'")

    concat_file.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _create_slideshow(
    images: list[Path],
    durations: list[float],
    output_path: Path,
    temp_dir: Path,
    global_settings: dict,
) -> Path:
    ffmpeg, _ = require_ffmpeg()
    video_settings = global_settings.get("video", {})
    assembler_config = global_settings.get("assembler", {})

    width, height = resolve_resolution(video_settings.get("resolution", "1080p"))
    fps = int(video_settings.get("fps", 30))
    concat_file = temp_dir / "images_concat.ffconcat"
    _write_image_concat_file(images, durations, concat_file)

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
            "-vf",
            _scale_filter(width, height, fps),
            "-c:v",
            assembler_config.get("video_codec", "libx264"),
            "-pix_fmt",
            assembler_config.get("pixel_format", "yuv420p"),
            "-crf",
            str(assembler_config.get("crf", 23)),
            str(output_path),
        ],
        "Erstelle Szenen-Slideshow",
    )
    return output_path


def _prepend_intro(
    intro_path: Path,
    slideshow_path: Path,
    output_path: Path,
    global_settings: dict,
) -> tuple[Path, float]:
    ffmpeg, _ = require_ffmpeg()
    video_settings = global_settings.get("video", {})
    assembler_config = global_settings.get("assembler", {})

    width, height = resolve_resolution(video_settings.get("resolution", "1080p"))
    fps = int(video_settings.get("fps", 30))
    intro_duration = get_media_duration(intro_path)

    scale = _scale_filter(width, height, fps)
    filter_complex = (
        f"[0:v]{scale}[v0];"
        f"[1:v]{scale}[v1];"
        f"[v0][v1]concat=n=2:v=1:a=0[outv]"
    )

    run_command(
        [
            ffmpeg,
            "-y",
            "-i",
            str(intro_path),
            "-i",
            str(slideshow_path),
            "-filter_complex",
            filter_complex,
            "-map",
            "[outv]",
            "-c:v",
            assembler_config.get("video_codec", "libx264"),
            "-pix_fmt",
            assembler_config.get("pixel_format", "yuv420p"),
            "-crf",
            str(assembler_config.get("crf", 23)),
            str(output_path),
        ],
        "Füge Intro und Slideshow zusammen",
    )
    return output_path, intro_duration


def _mux_audio(
    video_path: Path,
    audio_path: Path,
    output_path: Path,
    global_settings: dict,
    audio_delay_seconds: float = 0.0,
) -> Path:
    ffmpeg, _ = require_ffmpeg()
    assembler_config = global_settings.get("assembler", {})

    command = [
        ffmpeg,
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
    ]

    if audio_delay_seconds > 0:
        delay_ms = int(audio_delay_seconds * 1000)
        command.extend(
            [
                "-filter_complex",
                f"[1:a]adelay={delay_ms}|{delay_ms}[aout]",
                "-map",
                "0:v:0",
                "-map",
                "[aout]",
            ]
        )
    else:
        command.extend(["-map", "0:v:0", "-map", "1:a:0"])

    command.extend(
        [
            "-c:v",
            "copy",
            "-c:a",
            assembler_config.get("audio_codec", "aac"),
            "-shortest",
            str(output_path),
        ]
    )

    run_command(command, "Muxe Video und Erzähler-Audio")
    return output_path


def _validate_inputs(
    episode_dir: Path,
) -> tuple[Path, Path, list[Path], Path | None]:
    script_path = episode_dir / "script.txt"
    audio_path = episode_dir / "audio" / "erzaehler.mp3"
    images_dir = episode_dir / "images"
    scene_images = _collect_scene_images(images_dir)

    missing = []
    if not script_path.exists():
        missing.append("script.txt")
    if not audio_path.exists():
        missing.append("audio/erzaehler.mp3")
    if not scene_images:
        missing.append("images/szene_*.png")

    if missing:
        raise FileNotFoundError(f"Fehlende Artefakte: {', '.join(missing)}")

    return script_path, audio_path, scene_images, images_dir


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
    _, audio_path, scene_images, _ = _validate_inputs(episode_dir)
    intro_path = _resolve_intro_path(series_bible)

    temp_dir = episode_dir / "temp"
    temp_dir.mkdir(exist_ok=True)

    audio_duration = get_media_duration(audio_path)
    scene_durations = _calculate_scene_durations(len(scene_images), audio_duration, global_settings)

    logger.info(
        "Timing: %.2fs Audio, %d Szenen, Dauer pro Szene: %s",
        audio_duration,
        len(scene_images),
        ", ".join(f"{duration:.2f}s" for duration in scene_durations),
    )

    slideshow_path = temp_dir / "slideshow.mp4"
    _create_slideshow(scene_images, scene_durations, slideshow_path, temp_dir, global_settings)

    if intro_path:
        combined_video_path = temp_dir / "combined_no_audio.mp4"
        combined_video_path, intro_duration = _prepend_intro(
            intro_path,
            slideshow_path,
            combined_video_path,
            global_settings,
        )
        logger.info("Intro eingefügt (%.2fs)", intro_duration)
    else:
        combined_video_path = slideshow_path
        intro_duration = 0.0

    _mux_audio(
        combined_video_path,
        audio_path,
        final_video_path,
        global_settings,
        audio_delay_seconds=intro_duration,
    )

    if not is_valid_video(final_video_path):
        raise FFmpegError(f"Fertiges Video ist ungültig: {final_video_path}")

    final_duration = get_media_duration(final_video_path)
    logger.info("Fertiges Video erstellt: %s (%.2fs)", final_video_path, final_duration)
    return final_video_path


def run(episode_dir: Path, global_settings: dict, series_bible: dict) -> Path | None:
    """Fügt Intro, Szenenbilder und Audio per FFmpeg zu final_video.mp4 zusammen."""
    final_video_path = episode_dir / "final_video.mp4"

    if is_step_complete(episode_dir, "assembler", [final_video_path]) and is_valid_video(
        final_video_path
    ):
        logger.info("Assembler-Schritt bereits abgeschlossen – überspringe (%s)", final_video_path)
        return final_video_path

    if final_video_path.exists() and is_valid_video(final_video_path):
        logger.info("Gültiges final_video.mp4 gefunden – überspringe Schnitt (%s)", final_video_path)
        mark_step(episode_dir, "assembler", "completed", output=str(final_video_path))
        return final_video_path

    logger.info("Assembler-Fabrik: Starte FFmpeg-Videoschnitt...")
    mark_step(episode_dir, "assembler", "in_progress")

    try:
        assemble_final_video(episode_dir, global_settings, series_bible, final_video_path)
    except (FFmpegError, FileNotFoundError, ValueError) as exc:
        mark_step(episode_dir, "assembler", "failed", error=str(exc))
        logger.error("Assembler fehlgeschlagen: %s", exc)
        raise

    mark_step(episode_dir, "assembler", "completed", output=str(final_video_path))
    return final_video_path

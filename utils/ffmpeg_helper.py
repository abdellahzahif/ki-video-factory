import shutil
import subprocess
from pathlib import Path

from utils.logger import get_logger

logger = get_logger("ffmpeg_helper")

RESOLUTION_MAP = {
    "1080p": (1920, 1080),
    "720p": (1280, 720),
    "576p": (1024, 576),
}


class FFmpegError(RuntimeError):
    """Fehler bei einem FFmpeg-/FFprobe-Aufruf."""


def require_ffmpeg() -> tuple[str, str]:
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise FFmpegError(
            "FFmpeg/FFprobe nicht gefunden. Bitte installieren (z.B. apt install ffmpeg)."
        )
    return ffmpeg, ffprobe


def resolve_resolution(resolution: str) -> tuple[int, int]:
    return RESOLUTION_MAP.get(resolution, (1920, 1080))


def run_command(command: list[str], description: str) -> subprocess.CompletedProcess[str]:
    logger.info("%s: %s", description, " ".join(command))
    try:
        result = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )
        if result.stderr:
            logger.debug("FFmpeg stderr: %s", result.stderr.strip())
        return result
    except subprocess.CalledProcessError as exc:
        logger.error("%s fehlgeschlagen (Exit %s)", description, exc.returncode)
        if exc.stdout:
            logger.error("FFmpeg stdout:\n%s", exc.stdout.strip())
        if exc.stderr:
            logger.error("FFmpeg stderr:\n%s", exc.stderr.strip())
        raise FFmpegError(f"{description} fehlgeschlagen") from exc


def get_media_duration(media_path: Path) -> float:
    _, ffprobe = require_ffmpeg()
    result = run_command(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        f"Ermittle Dauer von {media_path.name}",
    )
    return float(result.stdout.strip())


def is_valid_video(video_path: Path, min_size_bytes: int = 1024) -> bool:
    if not video_path.exists() or video_path.stat().st_size < min_size_bytes:
        return False
    try:
        return get_media_duration(video_path) > 0
    except (FFmpegError, ValueError):
        return False

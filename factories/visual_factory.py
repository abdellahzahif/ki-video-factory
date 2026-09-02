import base64
import json
import re
from pathlib import Path

import requests

from factories.script_models import EpisodeScript, Scene
from utils.logger import get_logger
from utils.metadata import is_step_complete, mark_step

logger = get_logger("visual_factory")

NEGATIVE_PROMPT = (
    "blurry, low quality, distorted, deformed, inconsistent character design, "
    "wrong proportions, text, watermark, logo, oversaturated, dark and muddy colors"
)

RESOLUTION_MAP = {
    "1080p": (1920, 1080),
    "720p": (1280, 720),
    "576p": (1024, 576),
}


def _build_positive_prompt(series_bible: dict, visual_description: str, narration: str) -> str:
    world = series_bible.get("world", {})
    characters = series_bible.get("characters", [])
    character_desc = ", ".join(
        f"{char['name']} ({char['description']})" for char in characters
    )

    return (
        f"{series_bible.get('style_guideline', '')}. "
        f"Setting: {world.get('name', '')}, {world.get('description', '')}. "
        f"Characters: {character_desc}. "
        f"Scene: {visual_description}. "
        f"Mood from narration: {narration[:200]}"
    ).strip()


def _prompt_path(prompts_dir: Path, scene_index: int) -> Path:
    return prompts_dir / f"szene_{scene_index:02d}.prompt.json"


def _image_path(images_dir: Path, scene_index: int) -> Path:
    return images_dir / f"szene_{scene_index:02d}.png"


def _build_prompt_payload_from_scene(
    scene: Scene | dict,
    series_bible: dict,
    global_settings: dict,
) -> dict:
    """Erstellt den Prompt-Payload direkt aus dem typisierten Scene-Modell (ohne Regex)."""
    if isinstance(scene, Scene):
        scene_number = scene.scene_number
        visual_description = scene.visual_description
        narration = scene.narration_text
        audio_cues = scene.audio_cues
        title = scene.title
    else:
        scene_number = int(scene.get("scene_number", 1))
        visual_description = scene.get("visual_description", "")
        narration = scene.get("narration_text", "")
        audio_cues = scene.get("audio_cues", "")
        title = scene.get("title", f"Szene {scene_number}")

    positive_prompt = _build_positive_prompt(series_bible, visual_description, narration)
    video_settings = global_settings.get("video", {})

    return {
        "scene_id": f"szene_{scene_number:02d}",
        "scene_number": scene_number,
        "title": title,
        "series_name": series_bible.get("series_name", ""),
        "style_guideline": series_bible.get("style_guideline", ""),
        "world": series_bible.get("world", {}),
        "characters": series_bible.get("characters", []),
        "visual_description": visual_description,
        "narration": narration,
        "audio_cues": audio_cues,
        "positive_prompt": positive_prompt,
        "negative_prompt": NEGATIVE_PROMPT,
        "technical": {
            "resolution": video_settings.get("resolution", "1080p"),
            "aspect_ratio": "16:9",
            "output_image": f"images/szene_{scene_number:02d}.png",
        },
    }


def _extract_scenes_fallback(script_text: str) -> list[dict]:
    """Legacy-Fallback für unstrukturierte Text-Skripte."""
    pattern = (
        r"(?is)(?:^|\n)(?:#{1,3}\s*)?SZENE\s+(\d+)[^\n]*\n"
        r"(.*?)(?=\n(?:#{1,3}\s*)?SZENE\s+\d+|\Z)"
    )
    matches = re.findall(pattern, script_text)
    if not matches:
        return [
            {
                "scene_number": 1,
                "title": "Szene 1",
                "visual_description": script_text[:500],
                "narration_text": script_text[:200],
                "audio_cues": "",
            }
        ]

    scenes = []
    for num_str, block in matches:
        scene_num = int(num_str)
        vis_match = re.search(r"(?is)\*\*VISUELL:\*\*\s*(.*?)(?=\n\*\*(?:AUDIO|ERZÄHLER|DIALOG)|\Z)", block)
        narr_match = re.search(r"(?is)\*\*ERZÄHLER:\*\*\s*(.*?)(?=\n\*\*(?:AUDIO|VISUELL)|\Z)", block)

        scenes.append({
            "scene_number": scene_num,
            "title": f"Szene {scene_num}",
            "visual_description": vis_match.group(1).strip() if vis_match else block[:400],
            "narration_text": narr_match.group(1).strip() if narr_match else "",
            "audio_cues": "",
        })
    return scenes


def _resolve_dimensions(prompt_payload: dict, global_settings: dict) -> tuple[int, int]:
    sd_config = global_settings.get("stable_diffusion", {})
    if "width" in sd_config and "height" in sd_config:
        return int(sd_config["width"]), int(sd_config["height"])

    resolution = prompt_payload.get("technical", {}).get(
        "resolution",
        global_settings.get("video", {}).get("resolution", "1080p"),
    )
    return RESOLUTION_MAP.get(resolution, (1024, 576))


def _load_prompt_payload(prompt_path: Path) -> dict:
    return json.loads(prompt_path.read_text(encoding="utf-8"))


def _resolve_output_image_path(episode_dir: Path, prompt_payload: dict, scene_number: int) -> Path:
    relative_path = prompt_payload.get("technical", {}).get(
        "output_image",
        f"images/szene_{scene_number:02d}.png",
    )
    return episode_dir / relative_path


def _ensure_prompt_files(
    episode_dir: Path,
    scenes: list[Scene] | list[dict],
    series_bible: dict,
    global_settings: dict,
) -> list[Path]:
    """Erstellt fehlende Prompt-JSON-Dateien für alle strukturierten Szenen."""
    prompts_dir = episode_dir / "images" / "prompts"
    prompts_dir.mkdir(parents=True, exist_ok=True)

    prompt_paths: list[Path] = []
    for index, scene in enumerate(scenes, start=1):
        prompt_path = _prompt_path(prompts_dir, index)

        if prompt_path.exists():
            logger.info("Prompt für Szene %02d existiert bereits", index)
            prompt_paths.append(prompt_path)
            continue

        payload = _build_prompt_payload_from_scene(scene, series_bible, global_settings)
        prompt_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        prompt_paths.append(prompt_path)
        logger.info("Prompt erstellt: %s", prompt_path)

    return prompt_paths


def _generate_image_via_api(
    prompt_payload: dict,
    output_path: Path,
    global_settings: dict,
) -> None:
    """Sendet einen txt2img-Request an die lokale Stable Diffusion WebUI API."""
    sd_config = global_settings.get("stable_diffusion", {})
    api_url = sd_config.get("api_url", "http://127.0.0.1:7860").rstrip("/")
    endpoint = sd_config.get("txt2img_endpoint", "/sdapi/v1/txt2img")
    url = f"{api_url}{endpoint}"

    width, height = _resolve_dimensions(prompt_payload, global_settings)
    request_payload = {
        "prompt": prompt_payload["positive_prompt"],
        "negative_prompt": prompt_payload.get("negative_prompt", NEGATIVE_PROMPT),
        "steps": sd_config.get("steps", 20),
        "cfg_scale": sd_config.get("cfg_scale", 7),
        "width": width,
        "height": height,
        "sampler_name": sd_config.get("sampler_name", "Euler a"),
    }

    scene_id = prompt_payload.get("scene_id", output_path.stem)
    logger.info(
        "Generiere Bild für %s via Stable Diffusion (%dx%d)...",
        scene_id,
        width,
        height,
    )

    try:
        response = requests.post(
            url,
            json=request_payload,
            timeout=sd_config.get("timeout_seconds", 300),
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        logger.error("API-Fehler für %s: %s", scene_id, exc)
        raise

    try:
        data = response.json()
    except ValueError as exc:
        logger.error("Ungültige API-Antwort für %s: %s", scene_id, exc)
        raise

    images = data.get("images", [])
    if not images:
        logger.error("API-Antwort ohne Bild für %s", scene_id)
        raise RuntimeError(f"Stable Diffusion API lieferte kein Bild für {scene_id}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(base64.b64decode(images[0]))
    logger.info("Bild gespeichert: %s", output_path)


def _generate_scene_images(
    episode_dir: Path,
    prompt_paths: list[Path],
    global_settings: dict,
) -> list[Path]:
    """Generiert PNG-Bilder für alle Szenen (idempotent pro Szene)."""
    image_paths: list[Path] = []

    for prompt_path in sorted(prompt_paths):
        prompt_payload = _load_prompt_payload(prompt_path)
        scene_number = int(prompt_payload.get("scene_number", 0))
        scene_id = prompt_payload.get("scene_id", prompt_path.stem)
        output_path = _resolve_output_image_path(episode_dir, prompt_payload, scene_number)
        image_paths.append(output_path)

        if output_path.exists():
            logger.info("Bild für %s existiert bereits – überspringe (%s)", scene_id, output_path)
            continue

        try:
            _generate_image_via_api(prompt_payload, output_path, global_settings)
        except Exception:
            mark_step(
                episode_dir,
                "visual",
                "failed",
                output=[str(path) for path in image_paths if path.exists()],
                failed_scene=scene_id,
            )
            raise

    return image_paths


def run(
    episode_dir: Path,
    series_bible: dict,
    script_data: EpisodeScript | dict | str | None = None,
    global_settings: dict | None = None,
) -> list[Path]:
    """Erzeugt Prompt-Dateien aus strukturierten Szenen und generiert Bilder via Stable Diffusion."""
    if global_settings is None:
        from utils.config_loader import load_global_settings
        global_settings = load_global_settings()

    scenes: list[Scene] | list[dict] = []

    # 1. Strukturierte Eingabe prüfen
    if isinstance(script_data, EpisodeScript):
        scenes = script_data.scenes
    elif isinstance(script_data, dict) and "scenes" in script_data:
        scenes = script_data["scenes"]
    elif script_data is None:
        # Aus script.json laden
        loaded_script = EpisodeScript.load_from_directory(episode_dir)
        if loaded_script:
            scenes = loaded_script.scenes
        else:
            script_path = episode_dir / "script.txt"
            if not script_path.exists():
                raise FileNotFoundError(f"Kein Skript (weder script.json noch script.txt) gefunden in: {episode_dir}")
            scenes = _extract_scenes_fallback(script_path.read_text(encoding="utf-8"))
    elif isinstance(script_data, str):
        # Fallback falls reiner Text übergeben wurde
        scenes = _extract_scenes_fallback(script_data)

    if not scenes:
        raise ValueError("Keine Szenen für die Bildgenerierung verfügbar")

    prompt_paths = _ensure_prompt_files(episode_dir, scenes, series_bible, global_settings)

    image_paths: list[Path] = []
    for prompt_path in prompt_paths:
        prompt_payload = _load_prompt_payload(prompt_path)
        scene_number = int(prompt_payload.get("scene_number", len(image_paths) + 1))
        image_paths.append(_resolve_output_image_path(episode_dir, prompt_payload, scene_number))

    if is_step_complete(episode_dir, "visual", image_paths):
        logger.info(
            "Visual-Schritt bereits abgeschlossen – überspringe (%d Bilder)",
            len(image_paths),
        )
        return image_paths

    logger.info(
        "Visual-Fabrik: Starte Bildgenerierung für %d Szenen...",
        len(prompt_paths),
    )
    mark_step(episode_dir, "visual", "in_progress", scene_count=len(prompt_paths))

    image_paths = _generate_scene_images(episode_dir, prompt_paths, global_settings)

    mark_step(
        episode_dir,
        "visual",
        "completed",
        output=[str(path) for path in image_paths],
        scene_count=len(image_paths),
    )
    logger.info("Visual-Fabrik abgeschlossen: %d Bilder generiert", len(image_paths))
    return image_paths

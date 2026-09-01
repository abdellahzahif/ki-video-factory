import json
from datetime import datetime, timezone
from pathlib import Path

STEPS = ("script", "audio", "visual", "assembler")


def metadata_path(episode_dir: Path) -> Path:
    return episode_dir / "metadata.json"


def load_metadata(episode_dir: Path) -> dict:
    path = metadata_path(episode_dir)
    if not path.exists():
        return {"topic": None, "steps": {}, "last_updated": None}
    return json.loads(path.read_text(encoding="utf-8"))


def save_metadata(episode_dir: Path, metadata: dict) -> None:
    metadata["last_updated"] = datetime.now(timezone.utc).isoformat()
    metadata_path(episode_dir).write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def init_metadata(episode_dir: Path, topic: str) -> dict:
    metadata = load_metadata(episode_dir)
    metadata["topic"] = topic
    if "steps" not in metadata:
        metadata["steps"] = {}
    save_metadata(episode_dir, metadata)
    return metadata


def get_step(episode_dir: Path, step: str) -> dict:
    return load_metadata(episode_dir).get("steps", {}).get(step, {})


def mark_step(
    episode_dir: Path,
    step: str,
    status: str,
    output: str | list[str] | None = None,
    **extra,
) -> None:
    metadata = load_metadata(episode_dir)
    step_data = {
        "status": status,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if output is not None:
        step_data["output"] = output
    step_data.update(extra)

    metadata.setdefault("steps", {})[step] = step_data
    save_metadata(episode_dir, metadata)


def is_step_complete(episode_dir: Path, step: str, required_paths: list[Path]) -> bool:
    step_data = get_step(episode_dir, step)
    if step_data.get("status") != "completed":
        return False
    return all(path.exists() for path in required_paths)

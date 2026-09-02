import json
from pathlib import Path
from pydantic import BaseModel, Field


class Scene(BaseModel):
    """Repräsentiert eine einzelne, konsistente Szene der Episode."""

    scene_number: int = Field(
        ...,
        description="Fortlaufende Nummer der Szene (1, 2, 3...)",
        ge=1,
    )
    title: str = Field(
        ...,
        description="Kurzer, prägnanter Titel oder Name der Szene",
    )
    visual_description: str = Field(
        ...,
        description=(
            "Detaillierte visuelle Beschreibung der Szene für die Bildgenerierung "
            "(Charaktere, Umgebung, Beleuchtung, Kameraperspektive, Pixar-3D-Stil)"
        ),
    )
    narration_text: str = Field(
        ...,
        description="Der gesprochene Erzählertext für diese Szene (prägnant, kindgerecht, max. 2 Sätze)",
    )
    audio_cues: str = Field(
        default="",
        description="Regieanweisungen für Soundeffekte (SFX) und musikalische Atmosphäre",
    )


class EpisodeScript(BaseModel):
    """Repräsentiert das vollständige, strukturierte Drehbuch einer Episode."""

    series_name: str = Field(
        default="",
        description="Name der Serie (z. B. 'Bello Abenteuer')",
    )
    episode_title: str = Field(
        ...,
        description="Titel der Episode",
    )
    topic: str = Field(
        ...,
        description="Das behandelte Hauptthema der Episode",
    )
    target_duration_minutes: int = Field(
        default=10,
        description="Geschätzte Gesamtlänge in Minuten",
    )
    scenes: list[Scene] = Field(
        ...,
        description="Liste aller sequenziellen Szenen der Episode",
        min_length=1,
    )

    def to_formatted_text(self) -> str:
        """Erzeugt das lesbare Standard-Markdown-Skript aus den strukturierten Daten."""
        lines = [
            f"# {self.series_name} - {self.episode_title}",
            f"**Thema:** {self.topic}",
            f"**Ziel-Länge:** ca. {self.target_duration_minutes} Minuten",
            "",
        ]
        for scene in self.scenes:
            lines.append(f"# SZENE {scene.scene_number}: {scene.title}")
            lines.append(f"**VISUELL:** {scene.visual_description}")
            lines.append(f"**ERZÄHLER:** {scene.narration_text}")
            if scene.audio_cues:
                lines.append(f"**AUDIO:** {scene.audio_cues}")
            lines.append("")
        return "\n".join(lines).strip()

    def get_full_narration(self) -> str:
        """Gibt den gesamten zusammenhängenden Erzählertext aller Szenen zurück."""
        narrations = [scene.narration_text.strip() for scene in self.scenes if scene.narration_text.strip()]
        return " ".join(narrations)

    def save_to_directory(self, episode_dir: Path) -> tuple[Path, Path]:
        """Speichert sowohl script.json als auch script.txt im Episodenordner."""
        episode_dir.mkdir(parents=True, exist_ok=True)
        json_path = episode_dir / "script.json"
        txt_path = episode_dir / "script.txt"

        json_path.write_text(
            json.dumps(self.model_dump(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        txt_path.write_text(self.to_formatted_text(), encoding="utf-8")
        return json_path, txt_path

    @classmethod
    def load_from_directory(cls, episode_dir: Path) -> "EpisodeScript | None":
        """Lädt EpisodeScript aus script.json oder rekonstruiert es aus script.txt."""
        json_path = episode_dir / "script.json"
        if json_path.exists():
            data = json.loads(json_path.read_text(encoding="utf-8"))
            return cls.model_validate(data)
        return None

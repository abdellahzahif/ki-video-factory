from pathlib import Path

from crewai import Agent, Crew, LLM, Task

from utils.logger import get_logger
from utils.metadata import is_step_complete, mark_step

logger = get_logger("script_factory")


def build_script_context(series_bible: dict, global_settings: dict) -> str:
    """Baut den Serien-Kontext für den Skript-Agenten aus Bible und globalen Regeln."""
    world = series_bible.get("world", {})
    characters = series_bible.get("characters", [])
    character_lines = "\n".join(
        f"- {char['name']}: {char['description']}" for char in characters
    )
    script_rules = global_settings.get("script", {})

    return f"""Serie: {series_bible.get('series_name', '')}
Stil: {series_bible.get('style_guideline', '')}
Welt ({world.get('name', '')}): {world.get('description', '')}
Charaktere:
{character_lines}
Ziel-Länge: ca. {script_rules.get('target_duration_minutes', 10)} Minuten
Max. Sätze pro Szene: {script_rules.get('max_sentences_per_scene', 2)}"""


def run(topic: str, episode_dir: Path, global_settings: dict, series_bible: dict) -> str:
    """Generiert ein Videoskript via CrewAI und speichert es als script.txt."""
    script_path = episode_dir / "script.txt"

    if is_step_complete(episode_dir, "script", [script_path]):
        script_content = script_path.read_text(encoding="utf-8")
        logger.info("Script-Schritt bereits abgeschlossen – überspringe (%s)", script_path)
        return script_content

    logger.info("Script-Fabrik: Starte CrewAI-Generierung für Thema '%s'", topic)
    mark_step(episode_dir, "script", "in_progress")

    script_context = build_script_context(series_bible, global_settings)
    llm_model = global_settings.get("llm", {}).get("default_model", "gemini/gemini-3.6-flash")
    llm = LLM(model=llm_model)

    script_writer = Agent(
        role="Master Script Writer for Epic Videos",
        goal=f"Schreibe ein detailliertes Videoskript zum Thema: {topic}",
        backstory=(
            "Du bist ein professioneller Autor für packende Video-Skripte im Stil von Pixar. "
            f"Du kennst die Series Bible dieser Serie:\n{script_context}"
        ),
        llm=llm,
        verbose=True,
    )

    task = Task(
        description=(
            f"Erstelle ein strukturiertes Skript zum Thema: {topic}. "
            f"Halte dich strikt an diese Serien-Vorgaben:\n{script_context}\n"
            "Teile das Skript in logische Szenen auf."
        ),
        expected_output="Eine saubere, szenebasierte Auflistung des Skripts mit visuellen Beschreibungen und Erzähltext.",
        agent=script_writer,
    )

    crew = Crew(
        agents=[script_writer],
        tasks=[task],
        verbose=True,
    )

    result = crew.kickoff()
    script_content = str(result)
    script_path.write_text(script_content, encoding="utf-8")

    mark_step(episode_dir, "script", "completed", output=str(script_path))
    logger.info("Skript erfolgreich gespeichert unter: %s", script_path)
    return script_content

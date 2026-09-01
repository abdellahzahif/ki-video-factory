from dotenv import load_dotenv

from factories import assembler_factory, audio_factory, script_factory, visual_factory
from utils.config_loader import (
    load_episode_config,
    load_global_settings,
    load_series_bible,
    resolve_episode_dir,
)
from utils.logger import get_logger
from utils.metadata import init_metadata

load_dotenv()

DEFAULT_CATEGORY = "kinder_geschichten"
DEFAULT_SERIES_ID = "bello_abenteuer"

logger = get_logger("main")


def run_pipeline(topic: str):
    """Orchestriert alle Fabriken nacheinander für eine Episode."""
    global_settings = load_global_settings()
    series_bible = load_series_bible(DEFAULT_CATEGORY, DEFAULT_SERIES_ID)

    category = series_bible.get("category", DEFAULT_CATEGORY)
    series_id = series_bible.get("series_id", DEFAULT_SERIES_ID)
    episode_dir = resolve_episode_dir(category, series_id)

    init_metadata(episode_dir, topic)

    logger.info("Ziel-Ordner bereit: %s", episode_dir)
    logger.info("Pipeline gestartet – Thema: %s", topic)

    script_content = script_factory.run(topic, episode_dir, global_settings, series_bible)
    audio_factory.run(episode_dir, global_settings, script_content)
    visual_factory.run(episode_dir, series_bible, script_content, global_settings)
    assembler_factory.run(episode_dir, global_settings, series_bible)

    logger.info("Pipeline abgeschlossen.")


def main():
    series_bible = load_series_bible(DEFAULT_CATEGORY, DEFAULT_SERIES_ID)
    episode_dir = resolve_episode_dir(
        series_bible.get("category", DEFAULT_CATEGORY),
        series_bible.get("series_id", DEFAULT_SERIES_ID),
    )
    episode_config = load_episode_config(episode_dir)
    default_topic = episode_config.get("topic", "Ein neues Abenteuer")

    print("=" * 60)
    print("🤖 KI Video Factory - Master-Agent (Chat-Modus) ist online!")
    print(f"Serie: {series_bible.get('series_name', DEFAULT_SERIES_ID)}")
    print(f"Standard-Thema: {default_topic}")
    print("Schreibe dein Thema, drücke Enter für das Standard-Thema, oder tippe 'exit'.")
    print("=" * 60 + "\n")

    while True:
        try:
            user_input = input("Du: ")

            if user_input.lower() in ["exit", "quit", "schließen"]:
                print("\nMaster-Agent: Fabrik wird heruntergefahren. Tschüss!")
                break

            topic = user_input.strip() or default_topic
            if not user_input.strip():
                print(f"Master-Agent: Nutze Standard-Thema: {topic}")

            print("\nMaster-Agent: Verstanden! Starte Pipeline...")
            run_pipeline(topic)

        except KeyboardInterrupt:
            print("\nMaster-Agent: Abgebrochen.")
            break


if __name__ == "__main__":
    main()

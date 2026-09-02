from dotenv import load_dotenv

from factories import assembler_factory, audio_factory, script_factory, visual_factory
from utils.config_loader import (
    load_episode_config,
    load_global_settings,
    load_series_bible,
    resolve_episode_dir,
)
from utils.file_manager import get_next_episode_info
from utils.logger import get_logger
from utils.metadata import init_metadata

load_dotenv()

DEFAULT_CATEGORY = "kinder_geschichten"
DEFAULT_SERIES_ID = "bello_abenteuer"

logger = get_logger("main")


def run_pipeline(topic: str) -> None:
    """Orchestriert alle Fabriken nacheinander für eine neue Episode mit Auto-Increment."""
    global_settings = load_global_settings()
    series_bible = load_series_bible(DEFAULT_CATEGORY, DEFAULT_SERIES_ID)

    category = series_bible.get("category", DEFAULT_CATEGORY)
    series_id = series_bible.get("series_id", DEFAULT_SERIES_ID)

    # Automatisch nächste freie Episode (z. B. episode_02) anlegen
    episode_dir = resolve_episode_dir(category, series_id, topic=topic, auto_increment=True)

    init_metadata(episode_dir, topic)

    logger.info("Ziel-Ordner bereit: %s", episode_dir)
    logger.info("Pipeline gestartet – Thema: '%s'", topic)

    script_data = script_factory.run(topic, episode_dir, global_settings, series_bible)
    audio_factory.run(episode_dir, global_settings, script_data)
    visual_factory.run(episode_dir, series_bible, script_data, global_settings)
    assembler_factory.run(episode_dir, global_settings, series_bible)

    logger.info("Pipeline für Episode '%s' erfolgreich abgeschlossen.", episode_dir.name)


def main():
    series_bible = load_series_bible(DEFAULT_CATEGORY, DEFAULT_SERIES_ID)
    category = series_bible.get("category", DEFAULT_CATEGORY)
    series_id = series_bible.get("series_id", DEFAULT_SERIES_ID)

    print("=" * 60)
    print("🤖 KI Video Factory - Master-Agent (Chat-Modus) ist online!")
    print(f"Serie: {series_bible.get('series_name', DEFAULT_SERIES_ID)}")
    print("=" * 60 + "\n")

    while True:
        try:
            # Dynamisch den nächsten Episodennamen ermitteln
            season, next_ep, ep_num = get_next_episode_info(category, series_id)
            default_topic = f"Ein neues Abenteuer (Folge {ep_num})"

            print(f"🎬 Nächste Episode: {next_ep} ({season})")
            print(f"Vorschlag-Thema: {default_topic}")
            print("Schreibe dein Thema, drücke Enter für den Vorschlag, oder tippe 'exit'.")

            user_input = input("Du: ")

            if user_input.lower() in ["exit", "quit", "schließen"]:
                print("\nMaster-Agent: Fabrik wird heruntergefahren. Tschüss!")
                break

            topic = user_input.strip() or default_topic
            if not user_input.strip():
                print(f"Master-Agent: Nutze Thema: {topic}")

            print(f"\nMaster-Agent: Starte Generierung für {next_ep}...")
            run_pipeline(topic)
            print(f"✅ {next_ep} wurde erfolgreich generiert!\n" + "-" * 60 + "\n")

        except KeyboardInterrupt:
            print("\nMaster-Agent: Abgebrochen.")
            break


if __name__ == "__main__":
    main()

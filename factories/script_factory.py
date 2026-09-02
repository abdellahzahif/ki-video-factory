import json
import re
from pathlib import Path

from crewai import Agent, Crew, LLM, Process, Task

from factories.script_models import EpisodeScript, Scene
from utils.logger import get_logger
from utils.metadata import is_step_complete, mark_step

logger = get_logger("script_factory")


def build_script_context(series_bible: dict, global_settings: dict) -> str:
    """Baut den Serien-Kontext für die CrewAI-Agenten aus Series Bible und globalen Einstellungen."""
    world = series_bible.get("world", {})
    characters = series_bible.get("characters", [])
    character_lines = "\n".join(
        f"- {char.get('name', 'Unbekannt')}: {char.get('description', '')}"
        for char in characters
    )
    script_rules = global_settings.get("script", {})
    video_rules = global_settings.get("video", {})

    return f"""Serie: {series_bible.get('series_name', 'KI Serie')}
Kategorie / Genre: {series_bible.get('category', 'Allgemein')}
Visueller Stil & Look: {series_bible.get('style_guideline', 'Hochwertige 3D-Animation, lebendige Farben')}
Welt / Schauplatz ({world.get('name', 'Hauptwelt')}): {world.get('description', 'Keine Beschreibung vorhanden.')}
Hauptfiguren:
{character_lines or '- Keine spezifischen Charaktere definiert'}
Ziel-Länge: ca. {script_rules.get('target_duration_minutes', 10)} Minuten
Max. Sätze pro Szene (Erzähler): {script_rules.get('max_sentences_per_scene', 2)}
Sprache: {video_rules.get('default_language', 'de')}"""


def create_producer_agent(llm: LLM, script_context: str, verbose: bool = True) -> Agent:
    """Erstellt den Master-Manager-Agenten ('Producer & Showrunner')."""
    return Agent(
        role="Executive Producer & Showrunner",
        goal=(
            "Koordiniere und leite die gesamte Episoden-Produktion. Stelle sicher, "
            "dass Story, visueller Stil und Sound perfekt zur Series Bible passen "
            "und das finale Skript als saubere Pydantic-Struktur ohne Formatfehler erzeugt wird."
        ),
        backstory=(
            "Du bist ein weltweit anerkannter Executive Producer und Showrunner für erfolgreiche "
            "Animations- und Videoserien. Du hast den Gesamtüberblick, steuerst die Zusammenarbeit "
            "von Drehbuchautor, Visual Director, Audio Director und Qualitätsprüfer. Du stellst sicher, "
            "dass alle Datenstrukturen exakt dem Schema entsprechen.\n"
            f"Serien-Bibel & Vorgaben:\n{script_context}"
        ),
        llm=llm,
        verbose=verbose,
    )


def create_script_writer_agent(llm: LLM, script_context: str, verbose: bool = True) -> Agent:
    """Erstellt den spezialisierten Drehbuch-Agenten ('Script-Writer')."""
    return Agent(
        role="Lead Screenwriter",
        goal=(
            "Verfasse eine fesselnde, zielgruppengerechte Geschichte mit klarem Handlungsbogen, "
            "aufgeteilt in logische, sequenzielle Einzelszenen."
        ),
        backstory=(
            "Du bist ein preisgekrönter Drehbuchautor mit Spezialisierung auf narrative Spannungsbögen "
            "und emotionale Charakterführung. Du schreibst prägnante, lebendige Dialoge und Erzähltexte "
            "unter strikter Einhaltung der Serienwelt und Charakterprofile.\n"
            f"Serien-Bibel & Vorgaben:\n{script_context}"
        ),
        llm=llm,
        verbose=verbose,
    )


def create_visual_director_agent(llm: LLM, script_context: str, verbose: bool = True) -> Agent:
    """Erstellt den spezialisierten Bildregie-Agenten ('Visual-Director')."""
    return Agent(
        role="Visual Director & Cinematographer",
        goal=(
            "Definiere für jede Szene detailreiche, bildgewaltige Visualisierungs-Prompts, "
            "Kamerawinkel, Lichtstimmungen, Farbpaletten und Kompositionen im exakten Stil der Series Bible."
        ),
        backstory=(
            "Du bist ein visionärer Art Director und Kameramann für 3D-Animationsstudios (Pixar/Disney-Stil). "
            "Du verstehst Bildästhetik, Komposition und Prompt-Design für KI-Bildgeneratoren (Stable Diffusion). "
            "Du stellst sicher, dass alle visuellen Beschreibungen ('visual_description') konsistente Figuren und Welten zeigen.\n"
            f"Serien-Bibel & Vorgaben:\n{script_context}"
        ),
        llm=llm,
        verbose=verbose,
    )


def create_audio_director_agent(llm: LLM, script_context: str, verbose: bool = True) -> Agent:
    """Erstellt den spezialisierten Tonregie-Agenten ('Audio-Director')."""
    return Agent(
        role="Audio Director & Sound Designer",
        goal=(
            "Gestalte die akustische Atmosphäre jeder Szene: Erzähler-Intonation, "
            "Sprechdynamik, markante Soundeffekte (SFX) und Hintergrundmusik-Stimmung."
        ),
        backstory=(
            "Du bist ein renommierter Sound Designer und Audio-Regisseur. Du sorgst für emotionale "
            "Klanglandschaften, passende Musikstile und präzises Timing für die Sprachausgabe (TTS). "
            "Du lieferst klare Regieanweisungen im 'audio_cues'- und 'narration_text'-Abschnitt jeder Szene.\n"
            f"Serien-Bibel & Vorgaben:\n{script_context}"
        ),
        llm=llm,
        verbose=verbose,
    )


def create_quality_reviewer_agent(llm: LLM, script_context: str, verbose: bool = True) -> Agent:
    """Erstellt den Review- und Qualitäts-Agenten ('Quality-Reviewer' / Script Doctor)."""
    return Agent(
        role="Quality Assurance & Continuity Supervisor",
        goal=(
            "Überprüfe das Skript penibel auf Serien-Konsistenz, Einhaltung der Satz- und Längenlimits "
            "sowie exakte Strukturierung im Pydantic-Schema (EpisodeScript mit Szenen-Liste). "
            "Liefere ein valides, strukturiertes Ergebnis."
        ),
        backstory=(
            "Du bist der unbestechliche Script Doctor und technische Qualitätsprüfer der Video Factory. "
            "Du prüfst, ob Charaktere und Schauplätze exakt zur Series Bible passen, ob die maximale Satzanzahl "
            "pro Szene eingehalten wurde und validierst die Pydantic-Struktur für die nachgelagerten Fabriken.\n"
            f"Serien-Bibel & Vorgaben:\n{script_context}"
        ),
        llm=llm,
        verbose=verbose,
    )


def build_crew(
    topic: str,
    script_context: str,
    global_settings: dict,
    series_bible: dict | None = None,
) -> tuple[Crew, dict[str, Agent]]:
    """Baut die hierarchische CrewAI-Struktur mit Master-Manager und Pydantic Structured Output zusammen."""
    llm_model = global_settings.get("llm", {}).get("default_model", "gemini/gemini-3.6-flash")
    llm = LLM(model=llm_model)

    crew_config = global_settings.get("crew", {})
    verbose = crew_config.get("verbose", True)
    script_rules = global_settings.get("script", {})
    max_sentences = script_rules.get("max_sentences_per_scene", 2)
    target_duration = script_rules.get("target_duration_minutes", 10)
    series_name = (series_bible or {}).get("series_name", "KI Serie")

    producer = create_producer_agent(llm, script_context, verbose=verbose)
    script_writer = create_script_writer_agent(llm, script_context, verbose=verbose)
    visual_director = create_visual_director_agent(llm, script_context, verbose=verbose)
    audio_director = create_audio_director_agent(llm, script_context, verbose=verbose)
    quality_reviewer = create_quality_reviewer_agent(llm, script_context, verbose=verbose)

    agents_dict = {
        "producer": producer,
        "script_writer": script_writer,
        "visual_director": visual_director,
        "audio_director": audio_director,
        "quality_reviewer": quality_reviewer,
    }

    task_story = Task(
        description=(
            f"1. Entwickle eine strukturierte, dramaturgisch packende Geschichte zum Thema: '{topic}'.\n"
            f"2. Halte dich exakt an die Serien-Vorgaben:\n{script_context}\n"
            "3. Teile die Episode in fortlaufend nummerierte Szenen (1, 2, 3...).\n"
            "4. Verfasse für jede Szene die grundlegende Handlung und die Erzählertexte / Dialoge."
        ),
        expected_output="Ein strukturierter Drehbuchentwurf mit Szenenaufteilung, Handlung und Dialogen.",
        agent=script_writer,
    )

    task_direction = Task(
        description=(
            "Arbeite den Drehbuchentwurf für jede Szene mit visuellen und auditiven Regieanweisungen aus:\n"
            "- Visual Director: Erstelle für jede Szene eine detaillierte 'visual_description' mit präzisen visuellen "
            "Details (Charaktere, Handlungen, Umgebung, Beleuchtung, Kameraperspektive im geforderten Serien-Stil).\n"
            "- Audio Director: Erstelle für jede Szene 'audio_cues' (Soundeffekte, Hintergrundmusik) "
            "und optimiere 'narration_text' für natürliche Sprachausgabe."
        ),
        expected_output="Szenenweises Drehbuch inklusive detailreicher visual_description, narration_text und audio_cues.",
        agent=visual_director,
    )

    task_quality_review = Task(
        description=(
            "Führe die finale Qualitäts- und Schema-Validierung durch:\n"
            f"1. Serie: '{series_name}', Thema: '{topic}', Ziel-Länge: {target_duration} Minuten.\n"
            f"2. Prüfe, dass jede Szene maximal {max_sentences} Erzählersätze hat.\n"
            "3. Prüfe, dass visual_description, narration_text und audio_cues für jede Szene vollständig befüllt sind.\n"
            "4. Gib das Ergebnis exakt als EpisodeScript-Datenstruktur aus."
        ),
        expected_output="Ein vollständig validiertes EpisodeScript-Objekt mit allen Szenen.",
        agent=quality_reviewer,
        output_pydantic=EpisodeScript,
    )

    crew = Crew(
        agents=[script_writer, visual_director, audio_director, quality_reviewer],
        tasks=[task_story, task_direction, task_quality_review],
        process=Process.hierarchical,
        manager_agent=producer,
        verbose=verbose,
    )

    return crew, agents_dict


def parse_raw_output_to_script(raw_output: str, topic: str, series_bible: dict) -> EpisodeScript:
    """Fallback-Parser: Rekonstruiert ein EpisodeScript aus Roh-JSON oder Markdown-Text."""
    series_name = series_bible.get("series_name", "KI Serie")
    cleaned = raw_output.strip()

    # 1. Versuch: JSON parsen
    try:
        json_match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if json_match:
            data = json.loads(json_match.group(0))
            return EpisodeScript.model_validate(data)
    except Exception as exc:
        logger.debug("Direktes JSON-Parsing fehlgeschlagen: %s", exc)

    # 2. Versuch: Markdown-Szenen parsen
    scenes: list[Scene] = []
    scene_blocks = re.findall(
        r"(?is)(?:^|\n)(?:#{1,3}\s*)?SZENE\s+(\d+)[^\n]*\n(.*?)(?=\n(?:#{1,3}\s*)?SZENE\s+\d+|\Z)",
        cleaned,
    )

    for match in scene_blocks:
        scene_num = int(match[0])
        block = match[1].strip()

        vis_m = re.search(r"(?is)\*\*VISUELL:\*\*\s*(.*?)(?=\n\*\*(?:ERZÄHLER|AUDIO)|\Z)", block)
        narr_m = re.search(r"(?is)\*\*ERZÄHLER:\*\*\s*(.*?)(?=\n\*\*(?:VISUELL|AUDIO)|\Z)", block)
        aud_m = re.search(r"(?is)\*\*AUDIO:\*\*\s*(.*?)(?=\n\*\*(?:VISUELL|ERZÄHLER)|\Z)", block)

        visual_desc = vis_m.group(1).strip() if vis_m else block[:400]
        narration = narr_m.group(1).strip() if narr_m else block[:200]
        audio = aud_m.group(1).strip() if aud_m else "Hintergrundmusik."

        scenes.append(
            Scene(
                scene_number=scene_num,
                title=f"Szene {scene_num}",
                visual_description=visual_desc,
                narration_text=narration,
                audio_cues=audio,
            )
        )

    if not scenes:
        scenes.append(
            Scene(
                scene_number=1,
                title="Eröffnung",
                visual_description=cleaned[:500] or "Szene im Serien-Stil",
                narration_text=cleaned[:300] or topic,
                audio_cues="Atmosphärische Musik",
            )
        )

    return EpisodeScript(
        series_name=series_name,
        episode_title=topic,
        topic=topic,
        scenes=scenes,
    )


def run(
    topic: str,
    episode_dir: Path,
    global_settings: dict,
    series_bible: dict,
) -> EpisodeScript:
    """Generiert ein strukturiertes Videoskript via CrewAI Pydantic-Output und speichert script.json & script.txt."""
    json_path = episode_dir / "script.json"
    txt_path = episode_dir / "script.txt"

    if is_step_complete(episode_dir, "script", [json_path, txt_path]):
        loaded_script = EpisodeScript.load_from_directory(episode_dir)
        if loaded_script:
            logger.info("Script-Schritt bereits abgeschlossen – überspringe (%s)", json_path)
            return loaded_script

    logger.info("Script-Fabrik: Starte hierarchisches CrewAI-System mit Pydantic-Output für Thema '%s'", topic)
    mark_step(episode_dir, "script", "in_progress")

    script_context = build_script_context(series_bible, global_settings)
    crew, agents_dict = build_crew(topic, script_context, global_settings, series_bible)

    logger.info(
        "Multi-Agenten-Team bereit: Producer=%s, ScriptWriter=%s, VisualDirector=%s, AudioDirector=%s, QualityReviewer=%s",
        agents_dict["producer"].role,
        agents_dict["script_writer"].role,
        agents_dict["visual_director"].role,
        agents_dict["audio_director"].role,
        agents_dict["quality_reviewer"].role,
    )

    result = crew.kickoff()

    # Strukturierte Pydantic-Daten aus Crew-Ergebnis extrahieren
    if hasattr(result, "pydantic") and isinstance(result.pydantic, EpisodeScript):
        episode_script = result.pydantic
    else:
        raw_content = str(result)
        logger.info("Verwende Fallback-Struktur-Parser für Crew-Ergebnis...")
        episode_script = parse_raw_output_to_script(raw_content, topic, series_bible)

    # Validierte Daten speichern
    episode_script.save_to_directory(episode_dir)
    mark_step(
        episode_dir,
        "script",
        "completed",
        output=[str(json_path), str(txt_path)],
        scene_count=len(episode_script.scenes),
    )
    logger.info(
        "Strukturiertes Skript erfolgreich gespeichert (%d Szenen): %s",
        len(episode_script.scenes),
        json_path,
    )

    return episode_script

# KI Video Factory - Technischer Masterplan & Architektur

## 1. Projektziel & Vision
Aufbau einer modularen, ausfallsicheren Content-Maschine zur automatisierten Erstellung von Serien-Videos (Kinderserien, Dokus). Das System garantiert absolute Konsistenz bei Charakteren, Welten und Stilen über verschiedene Episoden hinweg durch zentrale "Series Bibles" und einen definierten Datenfluss.

---

## 2. Vollständige Verzeichnis- und Dateistruktur

```text
ki-video-generator/
│
├── venv/                      <-- Python-Umgebung
├── config/
│   └── global_settings.yaml   <-- Globale Parameter (Auflösung: 1080p, FPS: 30, Default-Sprache)
│
├── series_bibles/
│   └── kinder_geschichten/
│       └── bello_abenteuer.yaml <-- Feste Beschreibung von Charakteren, Aussehen, Stil & Welt
│
├── prompts/
│   └── script_prompt.txt      <-- Strukturierte Anweisungen für den Skript-Agenten
│
├── assets/
│   └── kinder_geschichten/
│       └── intro.mp4          <-- Universelles Intro-Video für diese Serie
│
├── factories/
│   ├── __init__.py
│   ├── script_factory.py      <-- Generiert Skript.txt via hierarchischem CrewAI Multi-Agenten-System (Producer, Writer, Visual/Audio Director, Quality Reviewer)
│   ├── audio_factory.py       <-- Generiert MP3-Sprachdateien (Erzähler/Dialoge)
│   ├── visual_factory.py      <-- Generiert konsistente Szenenbilder basierend auf Serie & Skript
│   └── assembler_factory.py   <-- Schneidet Bilder, Audio, Intro und Untertitel zu final_video.mp4 zusammen
│
├── utils/
│   ├── file_manager.py        <-- Dynamischer Pfad-Ersteller via pathlib (vermeidet Hardcoding)
│   └── logger.py              <-- Zentrales Logging für Fehler und Fabrik-Status
│
├── logs/                      <-- Textbasierte Fehlerprotokolle
├── temp/                      <-- Zwischenspeicher für Rohdaten (Absturzsicherung)
│
├── output/
│   └── kinder_geschichten/
│       └── bello_abenteuer/
│           └── staffel_01/
│               └── episode_01/
│                   ├── episode_config.yaml <-- Spezifische Einstellungen nur für diese Episode
│                   ├── metadata.json       <-- Tracking-Datei für Idempotenz (welcher Schritt ist fertig?)
│                   ├── script.txt          <-- Das fertige Textskript
│                   ├── audio/              <-- Generierte Sprach- und Sounddateien
│                   ├── images/             <-- Generierte Szenenbilder (Szene_01.png etc.)
│                   └── final_video.mp4     <-- Das fertige Endprodukt
│
├── main.py                    <-- Zentrale Steuerung (CLI-Chat-Modus & Orchestrierung der Pipeline)
└── MASTERPLAN.md              <-- Dieser Leitfaden

```






KI Video Factory - Technischer Masterplan und Architektur.

Projektziel und Vision:
Aufbau einer modularen, ausfallsicheren Content-Maschine zur automatisierten Erstellung von Serien-Videos (Kinderserien, Dokus). Das System garantiert absolute Konsistenz bei Charakteren, Welten und Stilen über verschiedene Episoden hinweg durch zentrale Series Bibles und einen definierten Datenfluss.

Verzeichnis- und Dateistruktur:

ki-video-generator/venv/ (Python-Umgebung)

ki-video-generator/config/global_settings.yaml (Globale Parameter wie Auflösung und Framerate)

ki-video-generator/series_bibles/kinder_geschichten/bello_abenteuer.yaml (Feste Charakter- und Welt-Beschreibungen)

ki-video-generator/prompts/script_prompt.txt (Strukturierte Anweisungen für den Skript-Agenten)

ki-video-generator/assets/kinder_geschichten/intro.mp4 (Universelles Intro-Video)

ki-video-generator/factories/script_factory.py (Generiert das Skript via CrewAI)

ki-video-generator/factories/audio_factory.py (Generiert Sprachdateien via gTTS)

ki-video-generator/factories/visual_factory.py (Generiert konsistente Szenenbilder)

ki-video-generator/factories/assembler_factory.py (Schneidet alles zu final_video.mp4 zusammen)

ki-video-generator/utils/file_manager.py (Dynamischer Pfad-Ersteller via pathlib)

ki-video-generator/utils/logger.py (Zentrales Logging für Fehler und Status)

ki-video-generator/logs/ (Fehlerprotokolle)

ki-video-generator/temp/ (Zwischenspeicher für Rohdaten)

ki-video-generator/output/kinder_geschichten/bello_abenteuer/staffel_01/episode_01/ (Episoden-Ordner mit Config, Metadata, Skript, Audio, Images, Video)

ki-video-generator/main.py (Zentrale Steuerung und Pipeline-Orchestrierung)

ki-video-generator/MASTERPLAN.md (Dieser Leitfaden)

Detaillierte Schritt-für-Schritt Implementierungs-Phasen:

Phase 1: Fundament und Konfiguration

Schritt 1.1: config/global_settings.yaml anlegen (Definition von Video-Auflösung, Framerate, Standard-Modell).

Schritt 1.2: series_bibles/kinder_geschichten/bello_abenteuer.yaml anlegen (Exakte Beschreibungen der Hauptfiguren für den Bildgenerator).

Schritt 1.3: utils/logger.py implementieren (Zentrales Logging für Terminal und Log-Dateien).

Phase 2: Die Fabriken

Schritt 2.1: factories/script_factory.py (Hierarchisches Multi-Agenten-System mit Producer, Script-Writer, Visual-Director, Audio-Director und Quality-Reviewer).

Schritt 2.2: factories/audio_factory.py (Parst script.txt, generiert MP3-Sprachdateien im Audio-Ordner).

Schritt 2.3: factories/visual_factory.py (Generiert passend zum Skript und zur Series Bible die Szenenbilder).

Schritt 2.4: factories/assembler_factory.py (Verschmilzt Intro, Bilder, Audio und Untertitel zum finalen Video).

Phase 3: Ausfallsicherheit und Orchestrierung

Schritt 3.1: metadata.json-Logik (Jede Fabrik trackt ihren Status, damit abgebrochene Renderings fortgesetzt werden können).

Schritt 3.2: Verknüpfung in main.py (Der Master-Agent ruft alle Fabriken nacheinander auf).

Phase 4: Test und Live-Betrieb

Schritt 4.1: Testlauf der ersten Episode von Bello und Barnaby.

Schritt 4.2: Feinjustierung der Prompts bei Abweichungen.

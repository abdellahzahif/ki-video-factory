# KI Video Factory

Eine professionelle, skalierbare und modulare Pipeline zur vollautomatischen Generierung von Serien-Videos (Skript, Audio, Bilder und Videoschnitt) unter Verwendung von CrewAI und KI-APIs.

## Projektstruktur
```text
ki-video-generator/
│
├── venv/                       <-- Python-Umgebung (hier läuft dein Code)
│
├── config/                     <-- Allgemeine Grundeinstellungen
│   └── global_settings.yaml    <-- Datei für systemweite Standardwerte (Auflösung, Formate)
│
├── series_bibles/              <-- Das Herzstück für konsistente Serien
│   └── kinder_geschichten/     
│       └── bello_abenteuer.yaml<-- Feste Charaktere, Stimmen & Regeln (stoppt Qualitätsverlust)
│
├── prompts/                    <-- Ausgelagerte KI-Anweisungen mit {platzhaltern}
│   └── script_prompt.txt       <-- Textdatei mit Variablen wie {thema} oder {charakter_name}
│   └── visual_prompt.txt       <-- Textdatei für Bild-Anweisungen, dynamisch befüllbar
│
├── assets/                     <-- Feste Mediendateien pro Serie
│   └── kinder_geschichten/     
│       └── bello_abenteuer/    
│           └── intro.mp4       <-- Immer gleiches Intro für diese Serie
│
├── factories/                  <-- Deine unveränderlichen Arbeitsschritte (Fabriken)
│   ├── __init__.py             <-- Macht den Ordner für Python lesbar
│   ├── script_factory.py       <-- Schreibt das Skript
│   ├── audio_factory.py        <-- Generiert die Sprachausgabe
│   ├── visual_factory.py       <-- Erstellt Bilder/Videos
│   └── assembler_factory.py    <-- Schneidet alles zusammen
│
├── utils/                      <-- Zentrale Hilfswerkzeuge
│   ├── file_manager.py         <-- Baut alle Pfade dynamisch zusammen & erstellt Ordner automatisch
│   └── logger.py               <-- Schreibt Fehler- und Laufprotokolle
│
├── logs/                       <-- Speicherort für die Log-Dateien bei Fehlern
│
├── temp/                       <-- Temporärer Cache für unfertige Rohdaten (Absturzsicherung)
│
├── output/                     <-- Der finale Speicher, perfekt einsortiert
│   └── kinder_geschichten/     
│       └── bello_abenteuer/    
│           └── staffel_01/     
│               └── episode_01/ 
│                   ├── episode_config.yaml  <-- Extrawünsche nur für diese eine Folge
│                   ├── metadata.json        <-- Status-Tracking (ermöglicht Idempotenz/Neustart)
│                   ├── script.txt           <-- Das fertige Textskript
│                   ├── audio/               <-- Ordner für die Sprachdateien
│                   ├── images/              <-- Ordner für die generierten Bilder
│                   └── final_video.mp4      <-- Das fertige Endprodukt!
│
├── main.py                     <-- Die Hauptzentrale (liest Configs, steuert die Pipeline)
│
└── .env                        <-- Geheime API-Schlüssel (Gemini, ElevenLabs etc.)
```
## Kern-Architektur-Prinzipien

1. **Dynamische Pfad-Verwaltung:** Der `file_manager.py` baut alle Zielpfade dynamisch via `pathlib` auf, es gibt kein Hardcoding im Code.
2. **Prompt-Variablen:** Prompts liegen als Textdateien vor und werden zur Laufzeit per Python befüllt (z.B. `{thema}`).
3. **Serien-Konsistenz:** Die `series_bibles/` garantieren, dass Charaktere und Welten über alle Episoden hinweg identisch bleiben.
4. **Absturzsicherung (Idempotenz):** Dank `metadata.json` und `temp/` weiß das System nach einem Neustart genau, wo es fortfahren muss.

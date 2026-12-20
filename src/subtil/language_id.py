"""Langue d'une piste audio sans étiquette (ou à l'étiquette « und »), détectée par Whisper.

Trois passages de 20 s pris à 25, 50 et 75 % du film, loin du générique ; la langue n'est
retenue que si au moins deux passages concordent : une chanson ou une réplique étrangère
isolée ne suffit pas à tromper la détection.
"""

import json
import subprocess
from collections import Counter
from pathlib import Path

from subtil import languages
from subtil.media.audio import SAMPLE_RATE, dialogue_filter
from subtil.models import AudioTrack

POSITIONS = (0.25, 0.5, 0.75)
SAMPLE_SECONDS = 20.0


def majority(found: list[str | None]) -> str | None:
    votes = Counter(languages.normalize(f) for f in found if f)
    votes.pop(None, None)
    if not votes:
        return None
    language, count = votes.most_common(1)[0]
    return language if count >= 2 else None


def detect(video: Path, track: AudioTrack, duration: float, engine, work: Path) -> str | None:
    """Langue ISO 639-1 de la piste, ou None si les passages ne concordent pas. Résultat mis en cache."""
    cache = work / "langues.json"
    known = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    if str(track.index) in known:
        return known[str(track.index)]
    samples = []
    for k, position in enumerate(POSITIONS):
        sample = work / f"langue.a{track.index}.{k}.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{position * duration:.1f}", "-i", str(video),
                        "-map", f"0:a:{track.index}", "-t", str(SAMPLE_SECONDS), "-af", dialogue_filter(track),
                        "-ar", str(SAMPLE_RATE), str(sample)], check=True)
        samples.append(sample)
    result = majority(engine.detect_languages(samples))
    known[str(track.index)] = result
    cache.write_text(json.dumps(known), encoding="utf-8")
    return result

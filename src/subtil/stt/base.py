"""Interface commune des moteurs de transcription, locaux ou cloud."""

from pathlib import Path
from typing import Protocol

from subtil.models import Transcript

SpeechZones = list[tuple[float, float]]  # (début, fin) détectés par le VAD


class SttEngine(Protocol):
    name: str
    languages: frozenset[str]  # codes ISO 639-1 couverts avec horodatage des mots
    sends: frozenset[str]  # données envoyées hors de la machine ("audio"...), vide si local

    def transcribe(self, audio: Path, speech: SpeechZones, language: str) -> Transcript: ...


def pick_engine(engines: list[SttEngine], language: str) -> SttEngine:
    """Premier moteur de la liste configurée qui couvre la langue."""
    for engine in engines:
        if language in engine.languages:
            return engine
    names = ", ".join(e.name for e in engines) or "aucun"
    raise LookupError(f"Aucun moteur STT configuré ne couvre la langue « {language} » ({names}).")

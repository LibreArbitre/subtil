"""Moteur Faster-Whisper-XXL de Purfview, celui que Subtitle Edit propose par défaut sous Windows.

Sert surtout de point de comparaison : mêmes réglages que Subtitle Edit (modèle large-v3,
option --standard). XXL a son propre VAD : les zones de parole de Subtil sont ignorées.
"""

import json
import subprocess
from collections.abc import Callable
from pathlib import Path

from subtil.languages import LANGUAGES, NO_SPACE_LANGUAGES, WHISPER_CODES
from subtil.models import Cue, Transcript, Word


class FasterWhisperXxlEngine:
    name = "whisper-xxl"
    languages = frozenset(LANGUAGES)  # la table de Subtil suit celle de Whisper large-v3
    sends: frozenset[str] = frozenset()

    def __init__(self, executable: str, model: str = "large-v3", arguments: str = "--standard",
                 log: Callable[[str], None] = print, **_):
        self.executable = executable
        self.model = model
        self.arguments = arguments.split()
        self.log = log

    def detect_languages(self, audios: list[Path]) -> list[str | None]:
        """Langue parlée dans chaque fichier (code Whisper), en un seul chargement du modèle."""
        out_dir = audios[0].parent / "langues.xxl"
        out_dir.mkdir(exist_ok=True)
        cmd = [self.executable, *map(str, audios), "--model", self.model, *self.arguments,
               "--output_format", "json", "--output_dir", str(out_dir)]
        subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        found = []
        for audio in audios:
            produced = out_dir / f"{audio.stem}.json"
            data = json.loads(produced.read_text(encoding="utf-8")) if produced.exists() else {}
            # Un passage sans parole donne une langue au hasard : on ne la compte pas.
            found.append(data.get("language") if data.get("text", "").strip() else None)
        return found

    def transcribe(self, audio: Path, speech: list, language: str) -> Transcript:
        out_dir = audio.parent / f"{audio.stem}.xxl"
        out_dir.mkdir(exist_ok=True)
        cmd = [self.executable, str(audio), "--model", self.model, "--language", WHISPER_CODES.get(language, language),
               *self.arguments, "--output_format", "json", "--output_dir", str(out_dir)]
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        produced = out_dir / f"{audio.stem}.json"
        if result.returncode != 0 or not produced.exists():
            raise RuntimeError(f"Faster-Whisper-XXL a échoué ({result.returncode}) : {result.stderr[-500:]}")
        return self.read(produced, language)

    def read(self, produced: Path, language: str) -> Transcript:
        """Transcription depuis le JSON de XXL, avec la probabilité de chaque mot (filtre des hallucinations)."""
        transcript = Transcript(language=language, engine=self.name)
        # Langue sans espaces entre les mots : Whisper rend des morceaux de mots, et l'espace qui
        # sépare deux groupes (thaï) reste en tête du morceau suivant, on la garde.
        glued = language in NO_SPACE_LANGUAGES
        for segment in json.loads(produced.read_text(encoding="utf-8")).get("segments", []):
            words = [Word(w["start"], w["end"], (" " if glued and w["word"][:1].isspace() else "") + w["word"].strip(),
                          w.get("probability"))
                     for w in segment.get("words") or [] if w["word"].strip()]
            if words:
                sep = "" if glued else " "
                text = sep.join(w.text for w in words).strip()
                transcript.cues.append(Cue(words[0].start, words[-1].end, text, words))
        return transcript

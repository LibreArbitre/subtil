"""Moteur local Qwen3-ASR + Qwen3-ForcedAligner (paquet qwen-asr)."""

import unicodedata
from collections.abc import Callable
from pathlib import Path

from subtil.languages import NO_SPACE_LANGUAGES, english_name
from subtil.models import Cue, Transcript, Word
from subtil.retime import repair_timestamps
from subtil.vad import SpeechZones, chunk_timeline

# Langues de l'aligneur : l'ASR en couvre 30, mais sans aligneur pas d'horodatage des mots.
ALIGNER_LANGUAGES = frozenset({"zh", "en", "yue", "fr", "de", "it", "ja", "ko", "pt", "ru", "es"})

# Morceaux courts, coupés dans les silences : quand l'aligneur perd pied dans une scène
# bruyante, l'erreur reste confinée à quelques répliques.
MAX_CHUNK_SECONDS = 30.0


def _kept(ch: str) -> bool:
    # Même règle que l'aligneur : seuls lettres, chiffres et apostrophes sont horodatés.
    return ch == "'" or unicodedata.category(ch)[0] in "LN"


def attach_punctuation(text: str, tokens: list[str]) -> list[str]:
    """Rend à chaque mot aligné la ponctuation qui l'entoure dans le texte d'origine."""
    pieces = []
    pos = 0
    for token in tokens:
        start = pos
        try:
            for ch in token:
                pos = text.index(ch, pos) + 1
        except ValueError:
            pieces.append(token)
            pos = start
            continue
        pos = _trailing_punctuation_end(text, pos)
        pieces.append(text[start:pos].strip())
    return pieces


# Ponctuation qui ouvre : elle va avec le mot suivant (« Ciao, - Boh).
OPENING = set("«“‘([{¿¡-")


def _trailing_punctuation_end(text: str, pos: int) -> int:
    while True:
        end = pos
        while end < len(text) and not _kept(text[end]) and not text[end].isspace():
            end += 1
        if end > pos:
            pos = end
            continue
        # Après une espace, un groupe de ponctuation pure qui ferme (« Marco ! ») reste au mot.
        nxt = pos
        while nxt < len(text) and text[nxt].isspace():
            nxt += 1
        end = nxt
        while end < len(text) and not _kept(text[end]) and not text[end].isspace():
            end += 1
        closes = end > nxt and text[nxt] not in OPENING and (end == len(text) or text[end].isspace())
        if not closes:
            return pos
        pos = end


class Qwen3AsrEngine:
    name = "qwen3-asr"
    languages = ALIGNER_LANGUAGES
    sends: frozenset[str] = frozenset()

    def __init__(self, model: str = "Qwen/Qwen3-ASR-1.7B", aligner: str = "Qwen/Qwen3-ForcedAligner-0.6B",
                 device: str = "cuda", batch_size: int = 8, log: Callable[[str], None] = print):
        self.model_name = model
        self.aligner_name = aligner
        self.device = "cuda:0" if device == "cuda" else device
        self.batch_size = batch_size
        self.log = log
        self._model = None

    def _load(self):
        if self._model is None:
            import torch
            from qwen_asr import Qwen3ASRModel

            self.log(f"Chargement de {self.model_name} et {self.aligner_name}...")
            self._model = Qwen3ASRModel.from_pretrained(
                self.model_name, dtype=torch.bfloat16, device_map=self.device,
                max_inference_batch_size=self.batch_size, max_new_tokens=1024,
                forced_aligner=self.aligner_name,
                forced_aligner_kwargs=dict(dtype=torch.bfloat16, device_map=self.device),
            )
        return self._model

    def transcribe(self, audio: Path, speech: SpeechZones, language: str) -> Transcript:
        import soundfile as sf

        samples, sr = sf.read(audio, dtype="float32")
        chunks = chunk_timeline(speech, len(samples) / sr, MAX_CHUNK_SECONDS)
        model = self._load()
        transcript = Transcript(language=language, engine=self.name)

        for first in range(0, len(chunks), self.batch_size):
            batch = chunks[first:first + self.batch_size]
            inputs = [(samples[int(c.start * sr):int(c.end * sr)], sr) for c in batch]
            results = model.transcribe(audio=inputs, language=english_name(language), return_time_stamps=True)

            for chunk, result in zip(batch, results):
                items = list(result.time_stamps or [])
                texts = attach_punctuation(result.text, [it.text for it in items])
                words = [Word(chunk.start + it.start_time, chunk.start + it.end_time, t)
                         for it, t in zip(items, texts)]
                words = repair_timestamps(words, chunk.zones, chunk.start, chunk.end)
                if words:
                    sep = "" if language in NO_SPACE_LANGUAGES else " "
                    transcript.cues.append(Cue(words[0].start, words[-1].end, sep.join(w.text for w in words), words))
            self.log(f"  {min(first + self.batch_size, len(chunks))}/{len(chunks)} morceaux transcrits")
        return transcript

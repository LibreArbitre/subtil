"""Détection des zones de parole (Silero VAD) et regroupement en morceaux pour le STT."""

from dataclasses import dataclass
from pathlib import Path

SpeechZones = list[tuple[float, float]]


@dataclass
class Chunk:
    start: float
    end: float
    zones: SpeechZones  # zones de parole du morceau, en temps absolus


def _load_silero():
    import io
    from importlib import resources

    import torch

    # load_silero_vad() passe le chemin à torch.jit.load, qui échoue sous Windows dès que
    # le chemin contient un caractère non ASCII (C:\Users\Hélène...) : on charge les octets.
    data = resources.files("silero_vad.data").joinpath("silero_vad.jit").read_bytes()
    model = torch.jit.load(io.BytesIO(data), map_location="cpu")
    model.eval()
    return model


def detect_speech(wav: Path, threshold: float = 0.5, pad_ms: int = 200) -> SpeechZones:
    import soundfile as sf
    import torch
    from silero_vad import get_speech_timestamps

    samples, sr = sf.read(wav, dtype="float32")
    stamps = get_speech_timestamps(
        torch.from_numpy(samples), _load_silero(), sampling_rate=sr, threshold=threshold,
        speech_pad_ms=pad_ms, min_silence_duration_ms=300, return_seconds=True,
    )
    return [(s["start"], s["end"]) for s in stamps]


def chunk_timeline(zones: SpeechZones, duration: float, max_duration: float) -> list[Chunk]:
    """Découpe toute la durée en morceaux d'au plus max_duration secondes.

    Rien n'est écarté : le VAD rate les répliques criées sous la musique ou les effets
    (bagarres, poursuites), donc il ne sert qu'à placer les coupes au milieu des silences,
    pour ne jamais couper un mot.
    """
    cuts = [(end + nxt) / 2 for (_, end), (nxt, _) in zip(zones, zones[1:])]
    chunks: list[Chunk] = []
    start = 0.0
    while duration - start > max_duration:
        limit = start + max_duration
        candidates = [c for c in cuts if start + max_duration / 3 < c <= limit]
        cut = candidates[-1] if candidates else limit
        chunks.append(Chunk(start, cut, [z for z in zones if start <= z[0] < cut]))
        start = cut
    chunks.append(Chunk(start, duration, [z for z in zones if z[0] >= start]))
    return chunks

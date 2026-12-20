"""Locuteurs : qui parle quand (diarisation), puis quel locuteur pour chaque mot.

Sert au découpage : ne pas fusionner deux répliques de personnages différents par erreur,
et mettre un tiret devant chaque réplique quand deux personnages partagent un sous-titre.
"""

import re
import subprocess
from dataclasses import replace
from pathlib import Path

from subtil.models import Word

Turns = list[tuple[float, float, str]]  # (début, fin, locuteur)

DUMP_LINE = re.compile(r"\[\s*(\d+):(\d+):([\d.]+)\s*-->\s*(\d+):(\d+):([\d.]+)\]\s+\S+\s+(\S+)")


def parse_dump(text: str) -> Turns:
    """Tours de parole du fichier écrit par Faster-Whisper-XXL (--diarize_dump)."""
    turns = []
    for m in DUMP_LINE.finditer(text):
        h1, m1, s1, h2, m2, s2, speaker = m.groups()
        start = round(int(h1) * 3600 + int(m1) * 60 + float(s1), 3)
        end = round(int(h2) * 3600 + int(m2) * 60 + float(s2), 3)
        turns.append((start, end, speaker))
    return turns


def diarize(wav: Path, executable: str, model: str = "pyannote_v3.1", device: str = "cuda") -> Turns:
    """Diarisation seule par Faster-Whisper-XXL ; résultat lu dans le fichier qu'il écrit à côté du WAV."""
    dump = wav.with_name(f"{wav.name}_diarize_{model}_dump.txt")
    if not dump.exists():
        result = subprocess.run([executable, str(wav), "--diarize", model, "--diarize_only", "--diarize_device", device],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
        if not dump.exists():
            raise RuntimeError(f"Diarisation en échec ({result.returncode}) : {result.stderr[-300:]}")
    return parse_dump(dump.read_text(encoding="utf-8"))


MIN_TURN = 0.25  # tours plus brefs : le plus souvent des artefacts du modèle


def assign(words: list[Word], turns: Turns) -> list[Word]:
    """Locuteur de chaque mot (dans Word.speaker) : celui qui le recouvre le plus longtemps,
    sinon le plus proche à moins d'une demi-seconde, sinon inconnu."""
    turns = [t for t in turns if t[1] - t[0] >= MIN_TURN]
    out = []
    for w in words:
        overlaps: dict[str, float] = {}
        for start, end, speaker in turns:
            o = min(w.end, end) - max(w.start, start)
            if o > 0:
                overlaps[speaker] = overlaps.get(speaker, 0.0) + o
        if overlaps:
            speaker = max(overlaps, key=overlaps.get)
        else:
            mid = (w.start + w.end) / 2
            near = min(turns, key=lambda t: min(abs(mid - t[0]), abs(mid - t[1])), default=None)
            speaker = near[2] if near and min(abs(mid - near[0]), abs(mid - near[1])) < 0.5 else None
        out.append(replace(w, speaker=speaker))
    return out

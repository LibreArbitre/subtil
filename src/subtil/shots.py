"""Détection des changements de plan (filtre scdet de FFmpeg, décodage GPU si possible)."""

import re
import subprocess
from pathlib import Path

SCORE = re.compile(r"lavfi\.scd\.score: ([0-9.]+), lavfi\.scd\.time: ([0-9.]+)")


def detect(video: Path, threshold: float = 10.0, start: float | None = None,
           duration: float | None = None) -> list[float]:
    """Instants des changements de plan, en secondes depuis le début (ou depuis start)."""
    seek = (["-ss", f"{start:.3f}"] if start is not None else []) + (["-t", f"{duration:.3f}"] if duration else [])
    # Une image réduite suffit à voir un changement de plan et divise le travail du filtre.
    tail = [*seek, "-i", str(video), "-map", "0:v:0", "-an", "-sn",
            "-vf", f"scale=-2:270,scdet=threshold={threshold}", "-f", "null", "-"]
    for accel in (["-hwaccel", "cuda"], []):  # repli sur le processeur sans décodeur NVIDIA
        result = subprocess.run(["ffmpeg", "-hide_banner", "-v", "info", *accel, *tail],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
        if result.returncode == 0:
            return [float(t) for _, t in SCORE.findall(result.stderr)]
    raise RuntimeError(f"Détection des plans en échec : {result.stderr[-300:]}")

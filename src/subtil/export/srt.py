"""Export SRT UTF-8 nommé pour Kodi : Film.fr.srt à côté de Film.mkv."""

from pathlib import Path

from subtil.models import Cue


def format_timestamp(seconds: float) -> str:
    ms = max(0, round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def render(cues: list[Cue]) -> str:
    blocks = [
        f"{i}\n{format_timestamp(cue.start)} --> {format_timestamp(cue.end)}\n{cue.text}\n"
        for i, cue in enumerate([c for c in cues if c.text.strip()], start=1)  # un bloc vide casse le fichier
    ]
    return "\n".join(blocks)


def parse_timestamp(text: str) -> float:
    h, m, rest = text.strip().replace(".", ",").split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def parse(text: str) -> list[Cue]:
    cues = []
    for block in text.replace("\r\n", "\n").replace("﻿", "").strip().split("\n\n"):
        lines = [line for line in block.split("\n") if line.strip()]
        timing = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if timing is None:
            continue
        start, end = lines[timing].split("-->")
        cues.append(Cue(parse_timestamp(start), parse_timestamp(end.split()[0]), "\n".join(lines[timing + 1:])))
    return cues


def srt_path(video: Path, language: str) -> Path:
    return video.with_name(f"{video.stem}.{language}.srt")


def write(cues: list[Cue], video: Path, language: str) -> Path:
    path = srt_path(video, language)
    path.write_text(render(cues), encoding="utf-8", newline="\r\n")
    return path

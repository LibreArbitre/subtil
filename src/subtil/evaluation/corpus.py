"""Corpus d'évaluation : choix des pistes et découpe des tranches de référence."""

import json
import re
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path

from subtil import languages

TEXT_SUBTITLES = {"subrip", "ass", "ssa", "mov_text", "webvtt", "text"}
FORCED = re.compile(r"forc", re.IGNORECASE)
HEARING_IMPAIRED = re.compile(r"sdh|\bhi\b|\bcc\b|malentend|hearing", re.IGNORECASE)
NOT_DIALOGUE = re.compile(r"comment|descri|\bad\b", re.IGNORECASE)


@dataclass
class Film:
    file: str
    language: str
    audio: int | None = None  # rang parmi les pistes audio
    subtitle: int | None = None  # rang parmi les pistes de sous-titres


def load(path: Path) -> list[Film]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return [Film(**entry) for entry in data.get("film", [])]


def _streams(video: Path, kind: str) -> list[dict]:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,channels:stream_tags=language,title",
                          "-select_streams", kind, "-of", "json", str(video)],
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return json.loads(out).get("streams", [])


def duration(video: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def pick_streams(video: Path, film: Film) -> tuple[int, int]:
    """Piste audio dans la langue évaluée et sous-titres texte complets de la même langue."""
    def lang(s: dict) -> str | None:
        return languages.normalize(s.get("tags", {}).get("language"))

    def title(s: dict) -> str:
        return s.get("tags", {}).get("title", "")

    audio = film.audio
    if audio is None:
        tracks = _streams(video, "a")
        audio = next((i for i, s in enumerate(tracks) if lang(s) == film.language and not NOT_DIALOGUE.search(title(s))), None)
    subtitle = film.subtitle
    if subtitle is None:
        subs = [(i, s) for i, s in enumerate(_streams(video, "s"))
                if lang(s) == film.language and s.get("codec_name") in TEXT_SUBTITLES and not FORCED.search(title(s))]
        # Sous-titres « complets » de préférence : ceux pour malentendants ajoutent des annotations.
        subs.sort(key=lambda item: bool(HEARING_IMPAIRED.search(title(item[1]))))
        subtitle = subs[0][0] if subs else None
    if audio is None or subtitle is None:
        raise LookupError(f"{film.file} : pas de piste audio ou de sous-titres texte en « {film.language} ».")
    return audio, subtitle


def extract_window(video: Path, audio: int, subtitle: int, start: float, length: float,
                   out_audio: Path, out_reference: Path) -> None:
    """Tranche audio (recherche précise) et sous-titres de référence, sur la même horloge.

    PCM et non FLAC : après un saut dans le fichier, certains décodeurs (TrueHD Atmos)
    rendent un premier bloc de quelques échantillons que l'encodeur FLAC refuse.
    """
    tmp_audio = out_audio.with_suffix(".tmp.mkv")
    tmp_ref = out_reference.with_suffix(".tmp.srt")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-i", str(video),
                    "-map", f"0:a:{audio}", "-t", f"{length:.3f}", "-c:a", "pcm_s16le", str(tmp_audio),
                    "-map", f"0:s:{subtitle}", "-t", f"{length:.3f}", "-c:s", "srt", str(tmp_ref)], check=True)
    tmp_audio.replace(out_audio)
    tmp_ref.replace(out_reference)

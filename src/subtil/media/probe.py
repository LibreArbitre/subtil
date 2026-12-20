"""Lecture des pistes d'un MKV avec ffprobe."""

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from subtil.models import AudioTrack


@dataclass
class MediaInfo:
    duration: float
    start_time: float  # début du conteneur, référence des temps affichés par le lecteur
    fps: float | None
    audio_tracks: list[AudioTrack]


def _float(value: str | None, default: float = 0.0) -> float:
    try:
        return float(value) if value is not None else default
    except ValueError:
        return default


def _fps(rate: str | None) -> float | None:
    if not rate or "/" not in rate:
        return None
    num, den = rate.split("/")
    return float(num) / float(den) if float(den) else None


def probe(video: Path) -> MediaInfo:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(video)],
        capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout
    data = json.loads(out)
    streams = data.get("streams", [])
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)

    tracks = []
    for rank, s in enumerate(s for s in streams if s.get("codec_type") == "audio"):
        tags = s.get("tags", {})
        tracks.append(AudioTrack(
            index=rank,
            stream_index=s["index"],
            codec=s.get("codec_name", "?"),
            channels=s.get("channels", 0),
            channel_layout=s.get("channel_layout"),
            language=tags.get("language"),
            title=tags.get("title"),
            default=bool(s.get("disposition", {}).get("default")),
            start_time=_float(s.get("start_time")),
            original=bool(s.get("disposition", {}).get("original")),
        ))
    fmt = data.get("format", {})
    return MediaInfo(
        duration=_float(fmt.get("duration")),
        start_time=_float(fmt.get("start_time")),
        fps=_fps(video_stream.get("r_frame_rate")) if video_stream else None,
        audio_tracks=tracks,
    )

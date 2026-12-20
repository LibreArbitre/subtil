"""Extraction de la piste de dialogues, avec séparation des voix en option."""

import subprocess
from pathlib import Path

from subtil.models import AudioTrack

SAMPLE_RATE = 16_000
SEPARATION_RATE = 44_100

# Dispositions FFmpeg qui ont un canal central (FC), où se trouvent les dialogues.
CENTER_LAYOUTS = ("3.0", "4.0", "5.0", "5.1", "6.0", "6.1", "7.0", "7.1")


def has_center(track: AudioTrack) -> bool:
    return (track.channel_layout or "").startswith(CENTER_LAYOUTS)


def dialogue_filter(track: AudioTrack) -> str:
    if has_center(track):
        return "pan=mono|c0=FC"
    return "pan=mono|c0=0.5*c0+0.5*c1" if track.channels == 2 else "aformat=channel_layouts=mono"


def _ffmpeg(args: list[str], out: Path) -> None:
    tmp = out.with_suffix(".tmp.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-c:a", "pcm_s16le", str(tmp)], check=True)
    tmp.replace(out)


def extract_dialogue(video: Path, track: AudioTrack, out: Path) -> None:
    """WAV mono 16 kHz. Il commence au premier échantillon de la piste : son décalage est track.start_time."""
    _ffmpeg(["-i", str(video), "-map", f"0:a:{track.index}", "-af", dialogue_filter(track),
             "-ar", str(SAMPLE_RATE)], out)


def extract_for_separation(video: Path, track: AudioTrack, out: Path) -> None:
    """WAV stéréo 44,1 kHz, le format attendu par les modèles de séparation (canal central si 5.1)."""
    af = ["-af", "pan=stereo|c0=FC|c1=FC"] if has_center(track) else ["-ac", "2"]
    _ffmpeg(["-i", str(video), "-map", f"0:a:{track.index}", *af, "-ar", str(SEPARATION_RATE)], out)


def separate_vocals(source: Path, out: Path, model: str, model_dir: Path) -> None:
    """Isole les voix de la musique et des effets (audio-separator, modèles RoFormer)."""
    import logging

    from audio_separator.separator import Separator

    separator = Separator(log_level=logging.WARNING, model_file_dir=str(model_dir),
                          output_dir=str(out.parent), output_single_stem="Vocals")
    separator.load_model(model_filename=model)
    separator.separate(str(source), custom_output_names={"Vocals": out.stem + ".tmp"})
    out.with_name(out.stem + ".tmp.wav").replace(out)


def to_mono_16k(source: Path, out: Path) -> None:
    _ffmpeg(["-i", str(source), "-ac", "1", "-ar", str(SAMPLE_RATE)], out)

"""Sous-titres bilingues : la VO en haut de l'image, la traduction en bas (Film.fr.bilingue.ass).

Format ASS, lu par Kodi, VLC et mpv : deux styles placés indépendamment, chaque langue avec
ses propres horaires (la traduction a pu être prolongée pour la vitesse de lecture).
"""

import re
from pathlib import Path

from subtil.models import Cue

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Traduction,Arial,62,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,3,1,2,90,90,55,1
Style: VO,Arial,50,&H0094E6F2,&H0094E6F2,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2.5,1,8,90,90,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def timestamp(seconds: float) -> str:
    cs = max(0, round(seconds * 100))
    h, cs = divmod(cs, 360_000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def text(cue: Cue) -> str:
    """Retours à la ligne et italique des chansons dans la syntaxe ASS."""
    escaped = cue.text.replace("{", "(").replace("}", ")")
    return re.sub(r"<(/?)i>", lambda m: "{\\i0}" if m.group(1) else "{\\i1}", escaped).replace("\n", "\\N")


def render(original: list[Cue], translated: list[Cue]) -> str:
    events = [f"Dialogue: 0,{timestamp(c.start)},{timestamp(c.end)},{style},,0,0,0,,{text(c)}"
              for style, cues in (("VO", original), ("Traduction", translated)) for c in cues if c.text.strip()]
    return HEADER + "\n".join(events) + "\n"


def write(original: list[Cue], translated: list[Cue], video: Path, language: str) -> Path:
    path = video.with_name(f"{video.stem}.{language}.bilingue.ass")
    path.write_text(render(original, translated), encoding="utf-8-sig", newline="\r\n")
    return path

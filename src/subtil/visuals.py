"""Images clés : décrire ce que montre chaque scène pour nourrir la traduction.

Le traducteur ne voit pas l'image : un « it » qui désigne un objet à l'écran, un panneau,
une lettre, un geste, l'ambiance d'un lieu. Quelques images par scène de la fiche du film, réduites,
sont décrites par un modèle de vision (cloud, avec l'accord explicite de l'utilisateur :
ce sont des images du film qui sortent de la machine).
"""

import base64
import subprocess
from collections.abc import Callable
from pathlib import Path

from subtil.llm import ChatModel
from subtil.models import Cue

FRAMES_PER_SCENE = 3
WIDTH = 512

PROMPT = """These are {count} frames from one scene of a film, in order. The scene, from its dialogue: {summary}
For a subtitle translator who cannot see the film, describe in 3 to 5 short sentences what the image adds: setting and time of day, who is on screen (appearance, age, clothing, to help tell characters apart), what they do, objects that the dialogue may refer to, any visible text (signs, letters, screens) with its exact wording, and the mood. Do not repeat the dialogue. Plain text, in English."""


def frame(video: Path, at: float, out: Path) -> Path:
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.3f}", "-i", str(video), "-frames:v", "1",
                        "-vf", f"scale={WIDTH}:-2", "-q:v", "4", str(out)], check=True)
    return out


def times(start: float, end: float, count: int = FRAMES_PER_SCENE) -> list[float]:
    """Instants répartis dans la scène, loin des bords (souvent un plan de transition)."""
    return [start + (end - start) * (k + 1) / (count + 1) for k in range(count)]


def describe_scenes(brief: dict, cues: list[Cue], video: Path, model: ChatModel, images_dir: Path,
                    log: Callable[[str], None] = print) -> dict:
    """Ajoute à chaque scène de la fiche du film une description visuelle (« visual »), sauf si déjà faite."""
    scenes = [s for s in brief.get("scenes", []) if not s.get("visual")]
    for n, scene in enumerate(scenes, 1):
        first, last = max(1, int(scene["first"])), min(len(cues), int(scene["last"]))
        if first > last:
            continue
        shots = [frame(video, t, images_dir / f"{t:09.2f}.jpg")
                 for t in times(cues[first - 1].start, cues[last - 1].end)]
        content = [{"type": "text", "text": PROMPT.format(count=len(shots), summary=scene.get("summary", ""))}]
        content += [{"type": "image_url", "image_url": {
            "url": "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode()}} for p in shots]
        scene["visual"] = model.complete([{"role": "user", "content": content}]).strip()
        log(f"  scène {n}/{len(scenes)} décrite")
    return brief

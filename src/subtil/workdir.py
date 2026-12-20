"""Dossier de travail d'un film, rangé dans le dossier central."""

import hashlib
from pathlib import Path


def film_workdir(root: Path, video: Path) -> Path:
    # L'empreinte du chemin évite les collisions entre deux films de même nom.
    digest = hashlib.sha1(str(video.resolve()).encode("utf-8")).hexdigest()[:8]
    return root / f"{video.stem}-{digest}"

"""Chargement de la configuration TOML et des secrets (.env)."""

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

CONFIG_NAME = "subtil.toml"
DEFAULT_WORK_DIR = Path.home() / "subtil" / "travail"


DEFAULT_SEPARATION_MODEL = "vocals_mel_band_roformer.ckpt"


@dataclass(frozen=True)
class Config:
    work_dir: Path
    hf_home: Path | None
    separation_models: Path  # modèles de séparation des voix, hors cache Hugging Face
    data: dict[str, Any]
    source: Path | None  # fichier lu, None si valeurs par défaut

    @property
    def separation_model(self) -> str | None:
        """Modèle de séparation des voix, ou None si l'étape est désactivée."""
        section = self.data.get("separation", {})
        return section.get("model", DEFAULT_SEPARATION_MODEL) if section.get("enabled", True) else None


def env_path(source: Path | None) -> Path:
    """Le .env d'une configuration : à côté du TOML lu, à défaut dans le dossier courant."""
    return (source.parent if source else Path.cwd()) / ".env"


def load(path: Path | None = None) -> Config:
    if path is not None and not path.is_file():
        raise FileNotFoundError(f"Configuration introuvable : {path}")
    source = path or Path(CONFIG_NAME)
    if not source.is_file():
        source = None
    # utf-8-sig : le Bloc-notes et PowerShell 5 ajoutent une marque BOM en tête des fichiers.
    # D'abord le .env où save_env écrit, puis celui de l'application pour ce qui manque encore
    # (une variable déjà définie n'est jamais remplacée).
    load_dotenv(env_path(source), encoding="utf-8-sig")
    load_dotenv(encoding="utf-8-sig")
    data = tomllib.loads(source.read_text(encoding="utf-8-sig")) if source else {}

    paths = data.get("paths", {})
    hf_home = Path(paths["hf_home"]) if "hf_home" in paths else None
    if hf_home:
        # Doit être posé avant l'import des bibliothèques Hugging Face.
        os.environ.setdefault("HF_HOME", str(hf_home))
    work_dir = Path(paths.get("work_dir", DEFAULT_WORK_DIR))
    return Config(
        work_dir=work_dir,
        hf_home=hf_home,
        separation_models=Path(paths.get("separation_models", work_dir.parent / "modeles-separation")),
        data=data,
        source=source,
    )


def save_env(cfg: Config, name: str, value: str) -> Path:
    """Écrit (ou remplace) une variable dans le .env de l'application et la rend active tout de suite."""
    env = env_path(cfg.source)
    lines = [line for line in (env.read_text(encoding="utf-8-sig").splitlines() if env.exists() else [])
             if not line.startswith(f"{name}=")]
    env.write_text("\n".join(lines + [f"{name}={value}"]) + "\n", encoding="utf-8")
    os.environ[name] = value
    return env

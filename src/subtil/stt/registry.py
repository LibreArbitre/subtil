"""Construction des moteurs STT déclarés dans la configuration."""

from collections.abc import Callable

from subtil.config import Config
from subtil.stt.base import SttEngine


def build_engines(cfg: Config, log: Callable[[str], None] = print, names: list[str] | None = None) -> list[SttEngine]:
    """Moteurs de [stt] engines, ou ceux de names (pour comparer des moteurs dans `subtil eval`)."""
    stt = cfg.data.get("stt", {})
    engines: list[SttEngine] = []
    for name in names or stt.get("engines", ["qwen3-asr"]):
        options = stt.get(name, {})
        if name == "qwen3-asr":
            from subtil.stt.qwen3 import Qwen3AsrEngine

            engines.append(Qwen3AsrEngine(device=stt.get("device", "cuda"), log=log, **options))
        elif name == "whisper-xxl":
            from subtil.stt.xxl import FasterWhisperXxlEngine

            if "executable" not in options:
                raise ValueError("Moteur whisper-xxl : préciser [stt.whisper-xxl] executable dans la configuration.")
            engines.append(FasterWhisperXxlEngine(log=log, **options))
        else:
            raise ValueError(f"Moteur STT inconnu : {name}")
    return engines

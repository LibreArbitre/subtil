"""Durée et coût d'un film avant de le lancer, affinés par les films déjà traités sur la machine.

Vitesses de référence mesurées sur un film de 1 h 56 (RTX 5070 Ti, Claude Haiku 5.5), par seconde de
film. Chaque film traité ajoute ses durées et son coût réels à <travail>/mesures.jsonl, et
l'estimation suit la médiane des derniers films : sur une autre carte graphique, elle se cale
dès le premier film.
"""

import json
import statistics
from dataclasses import asdict, dataclass
from pathlib import Path

REFERENCE = {
    "gpu": 0.224,  # séparation, parole, transcription, plans, découpage : 26 min pour 116
    "brief": 0.023,  # fiche du film
    "translate": 0.093,  # une langue, condensation comprise
    "cost": 1.6e-5,  # dollars par seconde de film et par langue (la fiche compte pour un quart de langue)
}
BRIEF_SHARE = 0.25
HISTORY = 10


@dataclass
class Estimate:
    gpu: float  # secondes, 0 si la transcription est déjà faite
    brief: float
    translate: float  # par langue
    cost: float  # dollars par langue, part de la fiche comprise
    calibrated: int  # films mesurés sur cette machine (0 : vitesses de référence)

    def total(self, languages: int) -> tuple[float, float]:
        """Durée (secondes) et coût (dollars) pour ce nombre de langues traduites."""
        if not languages:
            return self.gpu, 0.0
        return self.gpu + self.brief + languages * self.translate, self.cost * (languages + BRIEF_SHARE)


def _rates(log: Path) -> tuple[dict[str, float], int]:
    rows = []
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines()[-HISTORY:]:
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    rates = dict(REFERENCE)
    for key in REFERENCE:
        seen = [r[key] for r in rows if r.get(key) is not None]
        if seen:
            rates[key] = statistics.median(seen)
    return rates, len(rows)


def transcribed(work: Path, track: int | None = None) -> bool:
    """La transcription de cette piste (de n'importe quelle piste si None) est-elle déjà faite ?"""
    return any(not p.name.endswith(".speech.json")
               for p in work.glob(f"dialogue.a{'*' if track is None else track}.*.json"))


def estimate(work_root: Path, duration: float, transcribed: bool = False) -> Estimate:
    rates, n = _rates(work_root / "mesures.jsonl")
    return Estimate(0.0 if transcribed else rates["gpu"] * duration, rates["brief"] * duration,
                    rates["translate"] * duration, rates["cost"] * duration, n)


def record(work_root: Path, duration: float, gpu: float | None, brief: float | None,
           translate: list[float], cost: float | None) -> None:
    """Note les vitesses réelles d'un film (None : étape reprise du cache ou coût inconnu)."""
    if duration <= 0:
        return
    row = {"gpu": gpu / duration if gpu is not None else None,
           "brief": brief / duration if brief is not None else None,
           "translate": statistics.mean(translate) / duration if translate else None,
           "cost": cost / duration / (len(translate) + BRIEF_SHARE) if cost is not None and translate else None}
    if any(v is not None for v in row.values()):
        work_root.mkdir(parents=True, exist_ok=True)
        with (work_root / "mesures.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")


def clock(minutes: int) -> str:
    """Une durée comme on la dit en France : « 45 min », « 1 h 05 », jamais « 105 min »."""
    return f"{minutes} min" if minutes < 60 else f"{minutes // 60} h {minutes % 60:02d}"


def describe(e: Estimate, languages: int) -> str:
    """« 25 à 35 min de calcul, environ 0,20 à 0,30 $ » : une fourchette, pas une promesse."""
    seconds, cost = e.total(languages)
    lo, hi = max(1, round(seconds * 0.8 / 60)), max(1, round(seconds * 1.25 / 60))
    text = f"{clock(lo)} à {clock(hi)}" if lo != hi else f"environ {clock(lo)}"
    if languages:
        text += f", environ {cost * 0.8:.2f} à {cost * 1.25:.2f} $ de traduction".replace(".", ",")
    if not e.calibrated:
        text += " (vitesses de référence : l'estimation se cale sur cette machine après le premier film)"
    return text


def as_dict(e: Estimate) -> dict:
    return asdict(e)

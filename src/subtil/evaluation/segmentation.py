"""Qualité du découpage en sous-titres, comparé au découpage professionnel de la référence."""

from dataclasses import dataclass

from subtil.models import Cue

MIN_DURATION = 0.833
MAX_CPS = 20.0
TOLERANCE = 0.3  # deux débuts de sous-titres « coïncident » à 0,3 s près


@dataclass
class SegmentationScore:
    cues: int = 0
    ref_cues: int = 0
    short: int = 0  # plus brefs que la durée minimale
    fast: int = 0  # plus rapides que la vitesse de lecture maximale
    starts_found: int = 0  # nos débuts qui tombent sur un début de la référence
    ref_starts_found: int = 0  # débuts de la référence retrouvés chez nous

    @property
    def f1(self) -> float:
        """Concordance des débuts : 1 = mêmes points de coupe que les professionnels."""
        p = self.starts_found / self.cues if self.cues else 0.0
        r = self.ref_starts_found / self.ref_cues if self.ref_cues else 0.0
        return 2 * p * r / (p + r) if p + r else 0.0

    def __add__(self, other: "SegmentationScore") -> "SegmentationScore":
        return SegmentationScore(*(a + b for a, b in zip(vars(self).values(), vars(other).values())))


def score_segmentation(cues: list[Cue], reference: list[Cue], offset: float = 0.0) -> SegmentationScore:
    """offset : décalage propre à la référence de cette tranche, retiré avant de comparer les débuts."""
    ours = [c.start - offset for c in cues]
    theirs = [c.start for c in reference]

    def found(points: list[float], targets: list[float]) -> int:
        return sum(1 for p in points if any(abs(p - t) <= TOLERANCE for t in targets))

    def cps(c: Cue) -> float:
        d = c.end - c.start
        return len(c.text.replace("\n", " ")) / d if d > 0 else float("inf")

    return SegmentationScore(
        cues=len(cues), ref_cues=len(reference),
        short=sum(1 for c in cues if c.end - c.start < MIN_DURATION - 0.001),
        fast=sum(1 for c in cues if cps(c) > MAX_CPS),
        starts_found=found(ours, theirs), ref_starts_found=found(theirs, ours),
    )

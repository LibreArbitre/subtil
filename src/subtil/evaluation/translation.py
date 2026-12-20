"""Mesures de traduction : ressemblance avec une traduction professionnelle et lisibilité."""

from collections import Counter
from dataclasses import dataclass

from subtil.evaluation.metrics import clean_reference
from subtil.models import Cue
from subtil.translate import Readability, cps


def chrf(hypothesis: str, reference: str, order: int = 6, beta: float = 2.0) -> float:
    """chrF (Popović 2015) : F-mesure sur les n-grammes de caractères, espaces ignorés, sur 100."""
    hyp, ref = "".join(hypothesis.split()), "".join(reference.split())
    precisions, recalls = [], []
    for n in range(1, order + 1):
        h = Counter(hyp[i:i + n] for i in range(len(hyp) - n + 1))
        r = Counter(ref[i:i + n] for i in range(len(ref) - n + 1))
        if not h or not r:
            continue
        common = sum((h & r).values())
        precisions.append(common / sum(h.values()))
        recalls.append(common / sum(r.values()))
    if not precisions:
        return 0.0
    p, r = sum(precisions) / len(precisions), sum(recalls) / len(recalls)
    return 100 * (1 + beta**2) * p * r / (beta**2 * p + r) if p + r else 0.0


@dataclass
class TranslationScore:
    chrf: float
    cues: int
    chars: int
    too_fast: int  # sous-titres au-dessus de la vitesse de lecture maximale
    too_long: int  # lignes au-dessus de la longueur maximale ou plus de lignes que permis
    reference_chars: int = 0
    reference_too_fast: int = 0


def score_translation(cues: list[Cue], reference: list[Cue], rules: Readability) -> TranslationScore:
    def text(items: list[Cue]) -> str:
        return " ".join(clean_reference(c.text).replace("\n", " ") for c in items)

    def fast(items: list[Cue]) -> int:
        return sum(1 for c in items if cps(c) > rules.max_cps + 0.05)

    long_lines = sum(1 for c in cues if len(c.text.split("\n")) > rules.max_lines
                     or any(len(line) > rules.max_chars_per_line for line in c.text.split("\n")))
    ours = text(cues)
    theirs = text(reference)
    return TranslationScore(chrf(ours, theirs), len(cues), len(ours), fast(cues), long_lines,
                            len(theirs), fast(reference))

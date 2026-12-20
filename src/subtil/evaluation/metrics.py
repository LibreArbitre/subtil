"""Comparaison d'une transcription horodatée à des sous-titres de référence.

Trois mesures :
- texte : taux d'erreur sur les mots (WER), après nettoyage des mentions pour
  malentendants ([music], JOHN:...) et de la ponctuation ;
- manqués : part des répliques de référence dont aucun mot n'est retrouvé ;
- calage : pour chaque réplique de référence dont le premier mot est retrouvé,
  écart entre l'instant où nous plaçons ce mot et le début de la réplique.

Les mots sont appariés un à un par un alignement d'édition (Levenshtein), jamais
« au plus proche » dans le temps.
"""

import re
import statistics
from dataclasses import dataclass, field, replace

from subtil.models import Cue, Word

SDH = [
    re.compile(r"<[^>]*>"),  # balises HTML (<i>)
    re.compile(r"\{[^}]*\}"),  # balises ASS
    re.compile(r"\[[^\]]*\]"),  # [music], [door slams]
    re.compile(r"\([^)]*\)"),  # (laughs)
    re.compile(r"^[^\w\n]*[A-Z][A-Z0-9 .'&-]*[A-Z0-9]\s*:", re.MULTILINE),  # JOHN: / MAN 2:
]
MUSIC = re.compile(r"^.*[♪♫#].*$", re.MULTILINE)  # paroles de chansons
NON_WORD = re.compile(r"[^\w']+")


def clean_reference(text: str) -> str:
    text = MUSIC.sub(" ", text)
    for pattern in SDH:
        text = pattern.sub(" ", text)
    return text


def normalize(text: str) -> list[str]:
    text = text.lower().replace("’", "'").replace("‘", "'")
    return [w.strip("'") for w in NON_WORD.split(text) if w.strip("'")]


@dataclass
class Alignment:
    pairs: list[tuple[int | None, int | None]]  # (indice référence, indice hypothèse), None = absent

    def matches(self, ref: list[str], hyp: list[str]) -> list[tuple[int, int]]:
        return [(r, h) for r, h in self.pairs if r is not None and h is not None and ref[r] == hyp[h]]


def align(ref: list[str], hyp: list[str]) -> Alignment:
    n, m = len(ref), len(hyp)
    cost = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        cost[i][0] = i
    for j in range(m + 1):
        cost[0][j] = j
    for i in range(1, n + 1):
        row, prev = cost[i], cost[i - 1]
        for j in range(1, m + 1):
            row[j] = min(prev[j] + 1, row[j - 1] + 1, prev[j - 1] + (ref[i - 1] != hyp[j - 1]))
    pairs: list[tuple[int | None, int | None]] = []
    i, j = n, m
    while i or j:
        if i and j and cost[i][j] == cost[i - 1][j - 1] + (ref[i - 1] != hyp[j - 1]):
            pairs.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif i and cost[i][j] == cost[i - 1][j] + 1:
            pairs.append((i - 1, None))
            i -= 1
        else:
            pairs.append((None, j - 1))
            j -= 1
    pairs.reverse()
    return Alignment(pairs)


@dataclass
class Score:
    ref_words: int = 0
    errors: int = 0  # substitutions + suppressions + insertions
    matched_words: int = 0
    ref_cues: int = 0
    missed_cues: int = 0
    offsets: list[float] = field(default_factory=list)  # nous - référence, en secondes

    @property
    def wer(self) -> float:
        return self.errors / self.ref_words if self.ref_words else 0.0

    @property
    def missed(self) -> float:
        return self.missed_cues / self.ref_cues if self.ref_cues else 0.0

    def within(self, seconds: float) -> float:
        return sum(abs(o) <= seconds for o in self.offsets) / len(self.offsets) if self.offsets else 0.0

    @property
    def median_offset(self) -> float:
        return statistics.median(self.offsets) if self.offsets else 0.0

    def centered(self) -> "Score":
        """Écarts ramenés autour du décalage médian : la précision de notre calage, indépendamment
        d'un fichier dont les sous-titres de référence sont décalés en bloc (+0,55 s sur un film de test)."""
        bias = self.median_offset
        return replace(self, offsets=[o - bias for o in self.offsets])

    def __add__(self, other: "Score") -> "Score":
        return Score(self.ref_words + other.ref_words, self.errors + other.errors,
                     self.matched_words + other.matched_words, self.ref_cues + other.ref_cues,
                     self.missed_cues + other.missed_cues, self.offsets + other.offsets)


def score(reference: list[Cue], words: list[Word]) -> Score:
    ref_words: list[str] = []
    ref_cue: list[int] = []  # réplique de chaque mot de référence
    kept: list[Cue] = []
    first_word: list[int] = []  # indice du premier mot de chaque réplique gardée
    for cue in reference:
        tokens = normalize(clean_reference(cue.text))
        if tokens:
            first_word.append(len(ref_words))
            kept.append(cue)
            ref_cue += [len(kept) - 1] * len(tokens)
            ref_words += tokens

    hyp_words: list[str] = []
    hyp_time: list[float] = []
    for w in words:
        for token in normalize(w.text):
            hyp_words.append(token)
            hyp_time.append(w.start)

    alignment = align(ref_words, hyp_words)
    errors = sum(1 for r, h in alignment.pairs if r is None or h is None or ref_words[r] != hyp_words[h])
    matches = dict(alignment.matches(ref_words, hyp_words))

    found = {ref_cue[r] for r in matches}
    # Écart compté seulement si les deux premiers mots de la réplique sont retrouvés à la suite :
    # un mot courant isolé (« you », « the ») peut être apparié à une autre occurrence.
    offsets = [hyp_time[matches[first]] - cue.start for first, cue in zip(first_word, kept)
               if first in matches and matches.get(first + 1) == matches[first] + 1
               and ref_cue[first + 1] == ref_cue[first]]
    return Score(len(ref_words), errors, len(matches), len(kept), len(kept) - len(found), offsets)

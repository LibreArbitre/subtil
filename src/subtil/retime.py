"""Garde-fou sur les horaires de l'aligneur.

Dans les scènes bruyantes (cris, bagarres, musique forte), l'aligneur rend parfois des
mots collés au même instant ou étirés sur plusieurs secondes, alors que le texte est
juste. On garde les mots bien placés comme points d'appui et on répartit les autres
sur la parole détectée par le VAD entre ces points.
"""

from dataclasses import replace

from subtil.models import Word
from subtil.vad import SpeechZones

MIN_WORD = 0.02  # en dessous, le mot est « collé »


def max_word_duration(word: Word) -> float:
    return 1.0 + 0.07 * len(word.text)


TOLERANCE = 0.05


def repair_timestamps(words: list[Word], zones: SpeechZones, lo: float, hi: float) -> list[Word]:
    words = [replace(w) for w in words]

    # Mot étiré : son début est en général juste, on rabat sa fin.
    for w in words:
        if w.end - w.start > max_word_duration(w):
            zone_end = next((e for s, e in zones if s <= w.start < e), w.end)
            w.end = max(w.start + MIN_WORD, min(w.end, w.start + max_word_duration(w), zone_end))

    suspect = [not good for good in _anchors(words, lo, hi)]

    # Suites de mots mal placés : réparties entre les mots bien placés qui les encadrent.
    i = 0
    while i < len(words):
        if not suspect[i]:
            i += 1
            continue
        j = i
        while j < len(words) and suspect[j]:
            j += 1
        left = words[i - 1].end if i > 0 else lo
        # Sans place entre les deux points d'appui, les mots restent serrés mais dans l'ordre.
        right = max(words[j].start if j < len(words) else hi, left)
        _spread(words[i:j], _speech_between(zones, left, right) or [(left, right)])
        i = j
    return words


def _anchors(words: list[Word], lo: float, hi: float) -> list[bool]:
    """Mots bien placés : la plus longue suite de mots plausibles dont les horaires avancent.

    L'aligneur rend parfois des mots collés à un même instant, hors du morceau, ou qui
    reculent dans le temps ; un seul mot aberrant ne doit pas en disqualifier d'autres.
    """
    candidates = [i for i, w in enumerate(words)
                  if w.end - w.start >= MIN_WORD and w.start >= lo - TOLERANCE and w.end <= hi + TOLERANCE]
    length = {i: 1 for i in candidates}
    previous: dict[int, int | None] = {i: None for i in candidates}
    for a, i in enumerate(candidates):
        for k in candidates[:a]:
            if words[k].end - TOLERANCE <= words[i].start and length[k] + 1 > length[i]:
                length[i], previous[i] = length[k] + 1, k
    good = [False] * len(words)
    i = max(candidates, key=lambda c: length[c], default=None)
    while i is not None:
        good[i] = True
        i = previous[i]
    return good


def _speech_between(zones: SpeechZones, left: float, right: float) -> SpeechZones:
    return [(max(s, left), min(e, right)) for s, e in zones if min(e, right) - max(s, left) > 0.05]


def _spread(run: list[Word], intervals: SpeechZones) -> None:
    """Répartit les mots sur les intervalles, au prorata de leur longueur."""
    total = sum(e - s for s, e in intervals)
    weights = [len(w.text) + 1 for w in run]
    scale = total / sum(weights)

    def at(x: float) -> float:
        for s, e in intervals:
            if x <= e - s:
                return s + x
            x -= e - s
        return intervals[-1][1]

    pos = 0.0
    for w, weight in zip(run, weights):
        w.start = at(pos * scale)
        pos += weight
        w.end = at(pos * scale)

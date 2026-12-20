"""Boucle de lisibilité : ce que Subtitle Edit signale, Subtil le corrige.

Pour chaque sous-titre traduit plus rapide que la vitesse de lecture cible :
1. le prolonger dans le silence qui suit (gratuit, sans appel au modèle) ;
2. sinon, le faire réécrire plus court par le modèle, phrase d'origine et fiche du film sous
   les yeux, en quelques passes au plus. Un sous-titre que le modèle ne parvient pas à
   raccourcir garde sa meilleure version : on ne sacrifie pas le sens à la norme.
"""

from collections.abc import Callable
from dataclasses import replace

from subtil.languages import english_name
from subtil.llm import ChatModel
from subtil.models import Cue
from subtil.translate import Readability, budget, cps, fit, parse_json_array, shown

MAX_EXTENSION = 1.0  # secondes ajoutées au plus après la fin prévue
MIN_GAP = 0.083
BATCH = 40

PROMPT = """You are a professional film subtitler. These {target} subtitles are too long to be read in the time they stay on screen.
Rewrite each one so that it fits its character budget (spaces and punctuation included), the way a professional would condense: keep the meaning, the tone and the register, drop what the viewer can do without (repetitions, fillers, redundancies, details the image or context already gives), prefer shorter words and simpler syntax. Never add information. Keep the "- line one / - line two" form of dialogues between two characters.
{notes}
Answer with a JSON array only: [{{"id": <number>, "text": "<shorter subtitle>"}}]."""


def too_fast(cue: Cue, rules: Readability) -> bool:
    return cps(cue) > rules.max_cps + 0.05


def extend(cues: list[Cue], rules: Readability, min_gap: float = MIN_GAP) -> list[Cue]:
    """Prolonge les sous-titres trop rapides dans le silence qui suit, sans toucher au suivant."""
    out = list(cues)
    for i, cue in enumerate(out):
        if not too_fast(cue, rules):
            continue
        limit = out[i + 1].start - min_gap if i + 1 < len(out) else cue.end + MAX_EXTENSION
        needed = cue.start + len(cue.text.replace("\n", " ")) / rules.max_cps
        end = min(max(cue.end, needed), cue.end + MAX_EXTENSION, limit, cue.start + 7.0)
        out[i] = replace(cue, end=max(cue.end, end))
    return out


def condense(cues: list[Cue], source: list[Cue], source_language: str, target: str, model: ChatModel,
             rules: Readability, brief: dict | None = None, rounds: int = 2,
             log: Callable[[str], None] = print) -> list[Cue]:
    """cues et source : mêmes sous-titres (même nombre, mêmes horaires), traduits et d'origine."""
    from subtil import brief as film_brief

    out = extend(cues, rules)
    for round_ in range(1, rounds + 1):
        todo = [i for i, c in enumerate(out) if too_fast(c, rules)]
        log(f"  condensation {round_}/{rounds} : {len(todo)} sous-titres trop rapides en {target}")
        if not todo:
            break
        for first in range(0, len(todo), BATCH):
            ids = todo[first:first + BATCH]
            notes = film_brief.render(brief, ids[0] + 1, ids[-1] + 1) if brief else ""
            items = "\n".join(
                f"{i + 1} [max {budget(out[i], rules)} chars, now {len(out[i].text.replace(chr(10), ' '))}] "
                f"original {english_name(source_language)}: {shown(source[i])} | "
                f"current {english_name(target)}: {shown(out[i])}" for i in ids)
            messages = [{"role": "system", "content": PROMPT.format(target=english_name(target), notes=notes)},
                        {"role": "user", "content": items}]
            for i, text in _parse(model.complete(messages)).items():
                k = i - 1
                if k in ids:
                    shorter = fit(text, rules, target)
                    if len(shorter.replace("\n", " ")) < len(out[k].text.replace("\n", " ")):
                        out[k] = replace(out[k], text=shorter)
    left = sum(1 for c in out if too_fast(c, rules))
    log(f"  {left} sous-titres encore au-dessus de {rules.max_cps:g} car./s en {target}")
    return out


def _parse(answer: str) -> dict[int, str]:
    try:
        return {int(item["id"]): str(item["text"]) for item in parse_json_array(answer)}
    except (ValueError, KeyError, TypeError):
        return {}  # réponse inexploitable : les sous-titres gardent leur version actuelle

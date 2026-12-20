"""Traduction des sous-titres, toujours depuis la VO, avec tout le film en contexte.

Chaque requête contient l'intégralité des répliques de la VO (numérotées), les dernières
répliques déjà traduites (cohérence des noms, du tutoiement) et le lot à traduire. Chaque
réplique a un budget de caractères tiré de sa durée et de la vitesse de lecture cible :
le modèle adapte et condense comme un sous-titreur, au lieu de traduire mot à mot.
"""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, replace

from subtil import doubts
from subtil.languages import english_name
from subtil.llm import ChatModel
from subtil.models import Cue


@dataclass(frozen=True)
class Readability:
    max_chars_per_line: int = 42
    max_lines: int = 2
    max_cps: float = 17.0


READABILITY = {"fr": Readability(max_cps=17.0), "en": Readability(max_cps=20.0)}

BATCH = 60
HISTORY = 40


def budget(cue: Cue, rules: Readability) -> int:
    """Caractères affichables : vitesse de lecture × durée, plafonnés par 2 lignes de 42."""
    return max(8, min(rules.max_chars_per_line * rules.max_lines, int(rules.max_cps * (cue.end - cue.start))))


def cps(cue: Cue) -> float:
    duration = cue.end - cue.start
    text = re.sub(r"</?[ibu]>", "", cue.text)  # balises d'italique des chansons : non lues
    return len(text.replace("\n", " ")) / duration if duration > 0 else float("inf")


SYSTEM = """You are an award-winning professional film subtitler translating {source} dialogue into {target} for a theatrical release.
Translate meaning, tone, register and subtext, never word for word. Keep character names, recurring terms and forms of address (tu/vous) consistent across the whole film.
Each subtitle has a character budget (spaces and punctuation included) derived from its on-screen duration: stay within it. When the line is too long, condense like a professional: drop redundancies, hesitations, repetitions and fillers, simplify syntax, but keep what the viewer needs.
The source is an automatic transcription and may contain recognition errors: use the whole film's context to infer what was really said.
Subtitles marked "unclear" were partly misheard: some of their words may be gibberish. Translate only what clearly makes sense and never invent words or meaning to fill the gaps: a shorter, partial subtitle is better than a plausible but false one. If nothing in it makes sense, answer with an empty text.
A subtitle shown as "- line one / - line two" is a dialogue between two characters: keep exactly that form, one line per character, each starting with "- ", separated by " / ".
Answer with a JSON array only, one object per requested subtitle: [{{"id": <number>, "text": "<translation>"}}]. Never merge, split, skip or reorder subtitles."""


NEIGHBOURS = 40  # répliques de la VO avant et après le lot, avec la fiche du film


def translate(cues: list[Cue], source: str, target: str, model: ChatModel, context: str = "",
              brief: dict | None = None, log: Callable[[str], None] = print) -> list[Cue]:
    """Avec la fiche du film : fiche + notes des scènes du lot + répliques voisines. Sans : le film entier
    à chaque lot (plus cher, gardé pour comparer)."""
    from subtil import brief as film_brief

    rules = READABILITY.get(target, Readability())

    def lines(first: int, last: int) -> str:
        return "\n".join(f"{i}: {cues[i - 1].text.replace(chr(10), ' ')}" for i in range(first, last + 1))

    system = SYSTEM.format(source=english_name(source), target=english_name(target))
    out: list[Cue] = []
    for first in range(0, len(cues), BATCH):
        batch = list(enumerate(cues[first:first + BATCH], first + 1))
        lo, hi = batch[0][0], batch[-1][0]
        done = "\n".join(f"{i}: {c.text.replace(chr(10), ' ')}"
                         for i, c in enumerate(out[-HISTORY:], len(out) - min(HISTORY, len(out)) + 1))
        todo = "\n".join(f"{i} [max {budget(c, rules)} chars, {c.end - c.start:.1f}s"
                         f"{', unclear' if doubts.unclear(c, source) else ''}]: {shown(c)}" for i, c in batch)
        if brief is not None:
            background = (f"{film_brief.render(brief, lo, hi)}\n\n"
                          f"Surrounding {english_name(source)} dialogue:\n"
                          f"{lines(max(1, lo - NEIGHBOURS), min(len(cues), hi + NEIGHBOURS))}")
        else:
            background = (f"{('About the film: ' + context.strip() + chr(10) + chr(10)) if context.strip() else ''}"
                          f"Full {english_name(source)} transcript of the film, for context:\n{lines(1, len(cues))}")
        user = (f"{background}\n\n"
                f"Already translated (keep consistent):\n{done or '(none yet)'}\n\n"
                f"Translate subtitles {lo} to {hi} into {english_name(target)}:\n{todo}")
        texts = _ask(model, system, user, [i for i, _ in batch])
        out += [replace(c, text=fit(texts[i], rules, target), words=[]) for i, c in batch]
        log(f"  {len(out)}/{len(cues)} sous-titres traduits en {target}")
    return out


def _ask(model: ChatModel, system: str, user: str, ids: list[int], attempts: int = 3) -> dict[int, str]:
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    for _ in range(attempts):
        answer = model.complete(messages)
        try:
            items = parse_json_array(answer)
            texts = {int(item["id"]): str(item["text"]) for item in items}
        except (ValueError, KeyError, TypeError):
            texts = {}
        missing = [i for i in ids if i not in texts]
        if not missing:
            return texts
        messages += [{"role": "assistant", "content": answer},
                     {"role": "user", "content": f"Invalid or incomplete answer, missing ids {missing}. "
                                                 "Answer again with the complete JSON array only."}]
    raise RuntimeError(f"Traduction incomplète après {attempts} essais (répliques {ids[0]} à {ids[-1]}).")


def parse_json_array(answer: str) -> list:
    """Tableau JSON d'une réponse, en tolérant les virgules finales (« "text": "...", } ») que
    laissent les petits modèles locaux : la traduction est bonne, seule la syntaxe cloche."""
    text = answer[answer.index("["):answer.rindex("]") + 1]
    try:
        return json.loads(text)
    except ValueError:
        return json.loads(re.sub(r",\s*([}\]])", r"\1", text))


def shown(cue: Cue) -> str:
    """Texte d'un sous-titre tel qu'envoyé au modèle : lignes de dialogue séparées par « / »."""
    return " / ".join(cue.text.split("\n")) if is_dialogue(cue.text) else cue.text.replace("\n", " ")


def is_dialogue(text: str) -> bool:
    lines = [line.strip() for line in re.split(r"\n|\\n| / ", text) if line.strip()]
    return len(lines) == 2 and all(line.startswith("-") for line in lines)


def fit(text: str, rules: Readability, language: str) -> str:
    """Typographie de la langue, puis au plus max_lines lignes équilibrées (dialogue : une ligne par
    personnage, tiret compris)."""
    if is_dialogue(text):
        lines = [line.strip().lstrip("-").strip() for line in re.split(r"\n|\\n| / ", text) if line.strip()]
        if language == "fr":
            lines = [french_typography(line) for line in lines]
        return "\n".join(f"- {line}" for line in lines)
    text = re.sub(r"\s+", " ", text.replace("\\n", " ").replace("\n", " ")).strip()
    if language == "fr":
        text = french_typography(text)
    return wrap_text(text, rules)


def french_typography(text: str) -> str:
    text = text.replace(" ", " ")
    text = re.sub(r'"([^"]*)"', "« \\1 »", text)
    text = re.sub(r"\s*([;:!?»])", " \\1", text)  # espace insécable avant ; : ! ? »
    text = re.sub(r"(\d) :(\d)", r"\1:\2", text)  # pas dans les heures (10:30)
    text = re.sub(r"«\s*", "« ", text)
    text = re.sub(r" +", " ", text)
    return re.sub(r"([;:!?]) (?=[;:!?])", r"\1", text)  # « ?! » et non « ? ! »


def wrap_text(text: str, rules: Readability) -> str:
    if len(text) <= rules.max_chars_per_line:
        return text
    words = text.split(" ")
    best, best_score = text, None
    for i in range(1, len(words)):
        top, bottom = " ".join(words[:i]), " ".join(words[i:])
        over = max(0, len(top) - rules.max_chars_per_line) + max(0, len(bottom) - rules.max_chars_per_line)
        score = over * 100 + abs(len(top) - len(bottom)) - (20 if top.endswith((",", ".", "?", "!", ":", ";")) else 0)
        if best_score is None or score < best_score:
            best, best_score = f"{top}\n{bottom}", score
    return best

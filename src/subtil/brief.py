"""Fiche du film : ce que se prépare un sous-titreur avant de traduire.

Produite en une requête à partir de la transcription complète, enregistrée en JSON
(relisible et corrigible avant la traduction), puis envoyée avec chaque lot à la place
du film entier : courte, explicite, donc mieux appliquée qu'un contexte de 25 000 jetons.
"""

import json
from dataclasses import replace
from pathlib import Path

from subtil.languages import english_name
from subtil.llm import ChatModel
from subtil.models import Cue

PROMPT = """You are a senior film subtitler preparing a translator's brief ("bible") before subtitling this film from {source} into {targets}.
Below is the automatic transcription of the film's original dialogue, one numbered subtitle per line. It may contain speech recognition errors, especially on names.
{context}
Write the brief as a single JSON object with these keys:
- "synopsis": what happens, setting, era, tone (a few sentences).
- "characters": list of {{"name", "aliases" (nicknames, misheard spellings), "description" (role, age, social background), "speech" (register, slang, accent, verbal tics)}}.
- "address": for French, list of {{"speaker", "listener", "form": "tu" or "vous", "note" (when and why it changes, if it does)}}.
- "glossary": list of {{"term", "note"}}: names, places, technical or period terms, and how to render them.
- "corrections": list of {{"heard", "likely", "reason"}}: probable recognition errors in the transcript and what was really said.
- "callbacks": recurring jokes, lines echoing each other, wordplay worth preserving.
- "scenes": list of {{"first", "last" (subtitle numbers), "summary" (who is there, what happens, the stakes, the mood)}}, covering every subtitle in order.
- "songs": list of {{"first", "last"}}: subtitles that are sung (song lyrics, chanted verses), not spoken. Empty list if there are none.
Be specific and concise. Answer with the JSON object only."""

SONG_STYLES = ("italic", "drop", "keep")  # italique (usage professionnel), retirées, telles quelles


def build(cues: list[Cue], source: str, targets: list[str], model: ChatModel, context: str = "") -> dict:
    transcript = "\n".join(f"{i}: {c.text.replace(chr(10), ' ')}" for i, c in enumerate(cues, 1))
    prompt = PROMPT.format(source=english_name(source), targets=" and ".join(english_name(t) for t in targets),
                           context=f"About the film: {context.strip()}\n" if context.strip() else "")
    messages = [{"role": "user", "content": f"{prompt}\n\nTranscript:\n{transcript}"}]
    for _ in range(3):
        answer = model.complete(messages)
        try:
            return json.loads(answer[answer.index("{"):answer.rindex("}") + 1])
        except ValueError:
            messages += [{"role": "assistant", "content": answer},
                         {"role": "user", "content": "Invalid JSON. Answer again with the JSON object only."}]
    raise RuntimeError("Fiche du film : réponse JSON invalide après 3 essais.")


def load_or_build(path: Path, cues: list[Cue], source: str, targets: list[str], model: ChatModel,
                  context: str = "") -> dict:
    legacy = path.with_name(path.name.replace("fiche", "bible"))  # nom des fiches faites avant le 2026-11-03
    if not path.exists() and legacy.exists():
        legacy.replace(path)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    brief = build(cues, source, targets, model, context)
    path.write_text(json.dumps(brief, ensure_ascii=False, indent=1), encoding="utf-8")
    return brief


def style_songs(cues: list[Cue], brief: dict | None, style: str = "italic") -> list[Cue]:
    """Paroles chantées repérées par la fiche : en italique, retirées, ou laissées telles quelles.

    cues : les sous-titres numérotés comme dans la fiche (la VO ou une traduction, même découpage).
    """
    sung = {n for s in (brief or {}).get("songs", []) if isinstance(s, dict)
            for n in range(int(s.get("first", 0)), int(s.get("last", -1)) + 1)}
    if style == "keep" or not sung:
        return cues
    if style == "drop":
        return [c for i, c in enumerate(cues, 1) if i not in sung]
    return [replace(c, text="\n".join(f"<i>{line}</i>" for line in c.text.split("\n"))) if i in sung else c
            for i, c in enumerate(cues, 1)]


def render(brief: dict, first: int, last: int) -> str:
    """Fiche générale, plus les notes des scènes qui recouvrent les sous-titres first à last."""
    general = {k: v for k, v in brief.items() if k != "scenes"}
    scenes = [s for s in brief.get("scenes", []) if s.get("first", 0) <= last and s.get("last", 0) >= first]
    return (f"Translator's brief for this film:\n{json.dumps(general, ensure_ascii=False, indent=1)}\n\n"
            f"Scenes covering this batch:\n{json.dumps(scenes, ensure_ascii=False, indent=1)}")

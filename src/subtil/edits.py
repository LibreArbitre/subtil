"""Corrections faites à la main dans la relecture, avec retour en arrière.

Écrites tout de suite dans le .srt, et gardées à part (corrections.<langue>.json, dans le
dossier de travail du film) :
- le texte d'origine de chaque sous-titre corrigé, pour le rétablir sans chercher un .srt neuf ;
- l'historique des modifications (une correction, ou un « remplacer partout » entier), pour
  les annuler une à une ;
- un nouveau passage de la traduction réapplique les corrections au lieu de les écraser.
Une correction vide retire le sous-titre.
"""

import json
import re
from pathlib import Path

from subtil.export import srt
from subtil.models import Cue

SAME_CUE = 0.05  # secondes : un sous-titre est retrouvé par son début


def _file(work: Path, language: str) -> Path:
    return work / f"corrections.{language}.json"


def _read(work: Path, language: str) -> dict:
    path = _file(work, language)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"cues": {}, "history": []}


def _write(work: Path, language: str, data: dict) -> None:
    work.mkdir(parents=True, exist_ok=True)
    _file(work, language).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def _key(start: float) -> str:
    return f"{start:.3f}"


def load(work: Path, language: str) -> dict[float, str]:
    """Texte corrigé de chaque sous-titre, par début."""
    return {float(k): v["text"] for k, v in entries(work, language).items()}


def entries(work: Path, language: str) -> dict[float, dict]:
    """Par début : {"original", "end", "text"} de chaque sous-titre corrigé (text vide : retiré)."""
    return {float(k): v for k, v in _read(work, language)["cues"].items()}


def apply(cues: list[Cue], corrections: dict[float, str]) -> list[Cue]:
    out = []
    for cue in cues:
        text = next((t for s, t in corrections.items() if abs(s - cue.start) < SAME_CUE), None)
        out.append(cue if text is None else Cue(cue.start, cue.end, text, cue.words))
    return out


def replace_all(cues: list[Cue], find: str, replacement: str) -> dict[float, str]:
    """Nouveau texte des sous-titres qui contiennent find (mot entier : « Clay » pas dans « Clayton »)."""
    regex = re.compile(rf"(?<!\w){re.escape(find)}(?!\w)")
    return {c.start: regex.sub(replacement, c.text) for c in cues if find and regex.search(c.text)}


def _rewrite(path: Path, changes: dict[float, str], ends: dict[float, float] | None = None) -> list[Cue]:
    """Le .srt avec les changements ; un sous-titre retiré puis rétabli est réinséré (ends : sa fin).
    Renvoie les sous-titres d'avant."""
    cues = srt.parse(path.read_text(encoding="utf-8-sig"))
    end = lambda s: next((e for k, e in (ends or {}).items() if abs(k - s) < SAME_CUE), s + 2.0)  # noqa: E731
    missing = [Cue(s, end(s), t) for s, t in changes.items()
               if t and not any(abs(c.start - s) < SAME_CUE for c in cues)]
    after = sorted(apply(cues, changes) + missing, key=lambda c: c.start)
    path.write_text(srt.render(after), encoding="utf-8", newline="\r\n")
    return cues


def _set(data: dict, start: float, end: float, text: str, original: str) -> None:
    key = next((k for k in data["cues"] if abs(float(k) - start) < SAME_CUE), _key(start))
    entry = data["cues"].setdefault(key, {"original": original, "end": round(end, 3)})
    if text == entry["original"]:
        del data["cues"][key]  # revenu au texte de la machine : plus une correction
    else:
        entry["text"] = text


def save(path: Path, work: Path, language: str, changes: dict[float, str]) -> None:
    """Applique les changements au .srt, garde le texte d'origine et l'historique."""
    data = _read(work, language)
    known = {float(k): v for k, v in data["cues"].items()}
    removed = {s: v["end"] for s, v in known.items()}  # horaires d'un sous-titre retiré à rétablir
    before = _rewrite(path, changes, removed)
    step = []
    for start, text in changes.items():
        cue = next((c for c in before if abs(c.start - start) < SAME_CUE), None)
        entry = next((v for s, v in known.items() if abs(s - start) < SAME_CUE), None)
        old = cue.text if cue else ""
        end = cue.end if cue else entry["end"] if entry else start + 2.0
        origin = entry["original"] if entry else old
        step.append({"start": round(start, 3), "end": round(end, 3), "before": old, "after": text, "original": origin})
        _set(data, start, end, text, origin)
    data["history"].append(step)
    _write(work, language, data)


def original(work: Path, language: str, start: float) -> str | None:
    entry = next((v for k, v in _read(work, language)["cues"].items() if abs(float(k) - start) < SAME_CUE), None)
    return entry["original"] if entry else None


def restore(path: Path, work: Path, language: str, start: float) -> bool:
    """Remet la traduction de la machine pour ce sous-titre (une étape annulable comme les autres)."""
    text = original(work, language, start)
    if text is None:
        return False
    save(path, work, language, {start: text})
    return True


def undo(path: Path, work: Path, language: str) -> int:
    """Défait la dernière modification ; renvoie le nombre de sous-titres rétablis."""
    data = _read(work, language)
    if not data["history"]:
        return 0
    step = data["history"].pop()
    _rewrite(path, {c["start"]: c["before"] for c in step}, {c["start"]: c["end"] for c in step})
    for c in step:
        _set(data, c["start"], c["end"], c["before"], c["original"])
    _write(work, language, data)
    return len(step)


def can_undo(work: Path, language: str) -> int:
    return len(_read(work, language)["history"])

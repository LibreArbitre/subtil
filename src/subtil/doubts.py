"""Ce qui mérite d'être relu : les sous-titres que la transcription elle-même donne pour incertains.

Enregistré à côté du travail du film (doutes.<langue>.json) au moment d'écrire la VO, puis
montré dans l'onglet Relecture : le relecteur ne relit que ces quelques pour cent, au lieu
du film entier. Seulement quand le moteur donne la probabilité de ses mots (Whisper).
"""

import json
import re
import unicodedata
from pathlib import Path

from subtil.models import Cue
from subtil.segment import mean_log_prob

UNSURE_CUE = -1.0  # moyenne géométrique des probabilités sous 37 % : environ 5 % des sous-titres d'un film de test
UNSURE_WORD = 0.1

# Lettres accentuées de chaque langue à alphabet latin. Une autre lettre latine dans la VO
# (« tromanısk », avec le « ı » turc, dans un film danois) trahit une transcription inventée.
LETTERS = {
    "da": "æøåé", "no": "æøåéèêóòô", "sv": "åäöé", "fi": "åäöš", "is": "áðéíóúýþæö", "de": "äöüß",
    "nl": "éèëïöüáó", "en": "éèïçñ", "fr": "àâæçéèêëîïôœùûüÿ", "it": "àèéìíîòóù", "es": "áéíóúüñ",
    "pt": "áâãàçéêíóôõú", "ca": "àçéèíïòóúü", "pl": "ąćęłńóśźż", "cs": "áčďéěíňóřšťúůýž",
    "tr": "çğıöşüâîûéi̇", "az": "çəğıöşüéi̇", "uz": "éʻ", "vi": "àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ",
    "id": "é", "ms": "é", "fil": "ñé", "sw": "é", "ro": "ăâîșțşţé", "hu": "áéíóöőúüű", "hr": "čćđšžé",
    "bs": "čćđšžé", "sr": "čćđšžé", "sl": "čćđšžé", "sk": "áäčďéíĺľňóôŕšťúýž", "lt": "ąčęėįšųūžé",
    "lv": "āčēģīķļņšūžé", "et": "äöõüšžé", "sq": "çëé", "cy": "âêîôûŵŷäëïöüÿáéíóúàèìòù",
    "eu": "ñé", "gl": "áéíóúñü", "mt": "ċġħżàèìòùé", "af": "êëéèîïôöûüŉ", "la": "āēīōūé", "lb": "äëéè",
}
# Les autres langues s'écrivent dans un autre alphabet : les mots en écriture étrangère y sont
# déjà retirés au découpage (segment.drop_foreign_scripts), et le latin y reste admis (noms, anglais).


def foreign_letters(text: str, language: str | None) -> bool:
    allowed = LETTERS.get(language or "")
    if allowed is None:
        return False  # langue sans table (ou écrite autrement qu'en latin) : pas de vérification
    return any(c.isalpha() and not c.isascii() and c.lower() not in allowed
               and unicodedata.name(c, "").startswith("LATIN") for c in text)


def unclear(cue: Cue, language: str | None = None) -> bool:
    """Transcription incertaine : le moteur doute de ses mots, ou ils contiennent des lettres étrangères."""
    score = mean_log_prob(cue.words)
    return (score is not None and score < UNSURE_CUE) or foreign_letters(cue.text, language)


def collect(cues: list[Cue], language: str | None = None) -> list[dict]:
    out = []
    for cue in cues:
        words = [w.text for w in cue.words if w.confidence is not None and w.confidence < UNSURE_WORD]
        unsure = unclear(cue, language)
        if unsure or words:
            out.append({"start": round(cue.start, 3), "unsure": unsure, "words": words})
    return out


def save(path: Path, cues: list[Cue], language: str | None = None) -> None:
    path.write_text(json.dumps(collect(cues, language), ensure_ascii=False, indent=1), encoding="utf-8")


def load(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def misheard(text: str, brief: dict | None) -> list[str]:
    """Corrections de la fiche du film qui concernent ce sous-titre (« Clay » sans doute « Claus »)."""
    notes = []
    for c in (brief or {}).get("corrections", []):
        heard = str(c.get("heard", "")).strip()
        if heard.lower() == str(c.get("likely", "")).strip().lower():
            continue  # la fiche confirme le mot : rien à revoir
        # Mots entiers (« I » ne doit pas tout signaler), sauf pour les langues écrites sans espaces.
        pattern = rf"(?<!\w){re.escape(heard)}(?!\w)" if " " in text else re.escape(heard)
        if heard and re.search(pattern, text, re.IGNORECASE):
            notes.append(f"« {heard} » : sans doute « {c.get('likely', '?')} »")
    return notes

"""Découpage des mots horodatés en sous-titres (au plus 2 lignes de 42 caractères).

1. Coupe en fin de phrase, sur les silences, et à défaut sur la meilleure ponctuation.
2. Fusionne les sous-titres trop brefs ou trop rapides avec leur voisin le plus proche,
   comme le ferait un sous-titreur (« What? » / « It's Xavier. » sur deux lignes).
3. Calage d'affichage : maintien après la parole, durée minimale, enchaînement des
   sous-titres séparés par un court silence. L'accroche aux plans viendra avec la vidéo.
"""

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, replace

from subtil.models import Cue, Word

# Vocalisations sans contenu (cris, rires, hésitations) : un sous-titre qui n'est fait que de
# ça n'apprend rien au spectateur, un professionnel ne l'écrirait pas.
# Voyelles des langues à alphabet latin (« øhm » danois, « ähm » allemand, « hæhæ »). Sans
# « i » ni « y » : un mot seul et pas une hésitation (« I », « y » espagnol).
LATIN_INTERJECTION = re.compile(
    r"^([aeouæøåäöüœ]+h*|[euæøäöœ]+h*m+|a+w+|h+m+|m+h*m*|h+u+h+|(h[aeiouæøåäöü])+h?|"
    r"wa+h*|wo+w+|o+w+|ugh+|a*rgh+|aa+rgh*|ou+f+|o+of|ya+h*|u+g+h+|shh+|ts+k?|pff+|bah)$")
KANA_INTERJECTION = re.compile(r"^([あいうえおわんっーぁぃぅぇぉゃアイウエオワンッーァィゥェォ]+|(ふ|は|へ|ひ|ほ|く|す|フ|ハ|ヘ|ヒ|ホ)+)$")
# Autres écritures : un seul son répété (« 음음 », « 嗯 », « хм », « आह »), jamais un mot qui
# s'écrit pareil (« а » russe, « हम » hindi, « 오후 » coréen restent).
OTHER_INTERJECTION = re.compile(
    r"^(음+|어+|아+|오+|으+|에+|흠+|헉+|헐|하{2,}|히{2,}|호{2,}|허{2,}|크{2,}"  # coréen
    r"|嗯+|呃+|啊+|哦+|噢+|唉+|哎+|哈+|呵+|嘿+|嘻+|呀+|哇+|喔+|欸+"  # chinois
    r"|э+м*|а{2,}|о{2,}|у{2,}|м{2,}|х+м+|ах+|ох+|ух+|эх+|ой+|ай+|(ха){2,}|(хе){2,}|(хи){2,}"  # cyrillique
    r"|آ+ه+|ا+ه+|ه{2,}|م{2,}|ا+م+|اوه+"  # arabe, persan, ourdou
    r"|אה+|א+מ+|ה+מ+|אוי+"  # hébreu
    r"|हम्म+|उम्म+|ओह+|आह+|(हा){2,}|अं"  # hindi, marathi, népali
    r"|อื+ม+|เอ่อ+|อ่า+|อ้า+|โอ้+|อุ๊ย|(ฮ่า){2,}|เฮ้อ)$")  # thaï
# Ce qui sépare deux vocalisations dans un sous-titre (espaces et ponctuation de toutes les écritures).
SEPARATORS = re.compile(r"[\s,.;:!?¿¡…、。，！？；：«»“”\"'()\-~]+")


def is_interjection(word: str) -> bool:
    # Lettres et signes diacritiques (voyelles thaïes, virama hindi), sans la ponctuation.
    token = "".join(c for c in word.lower() if c.isalnum() or unicodedata.category(c).startswith("M"))
    return not token or any(r.match(token) for r in (LATIN_INTERJECTION, KANA_INTERJECTION, OTHER_INTERJECTION))


def only_interjections(words: list[Word], sep: str = " ") -> bool:
    # Sur le texte rendu : sans espaces, le moteur coupe les mots en morceaux (« อื », « ม »).
    return all(is_interjection(t) for t in SEPARATORS.split(join(words, sep)))


# Hallucinations de Whisper sur la musique, le générique ou le bruit : des mots que le modèle
# lui-même ne croit pas. Seuils mesurés sur un film entier : ils écartent les paroles
# inventées et les mots isolés (« Og », « Vi ») pour quelques vraies répliques murmurées.
MIN_MEAN_LOG_PROB = -3.0  # moyenne géométrique des probabilités des mots sous 5 %
MIN_LONE_WORD_LOG_PROB = -2.0  # un mot seul doit être un peu plus sûr (13,5 %)
MIN_FRAGMENT_LOG_PROB = -1.0  # ... et plus encore s'il n'est pas une phrase (« Og », « Er »)


def mean_log_prob(words: list[Word]) -> float | None:
    probs = [w.confidence for w in words if w.confidence is not None]
    return sum(math.log(max(p, 1e-6)) for p in probs) / len(probs) if probs else None


def unreliable(words: list[Word]) -> bool:
    """Sous-titre que le moteur a probablement inventé (seulement si le moteur donne ses probabilités)."""
    score = mean_log_prob(words)
    if score is None:
        return False
    if len(words) > 1:
        return score < MIN_MEAN_LOG_PROB
    return score < (MIN_LONE_WORD_LOG_PROB if ends_sentence(words[0].text) else MIN_FRAGMENT_LOG_PROB)


# Signes communs à plusieurs écritures, qui ne disent rien de la langue (« ʼ » ukrainien).
NEUTRAL_SCRIPTS = {"MODIFIER", "COMBINING"}


def script_of(char: str) -> str | None:
    """Écriture d'une lettre : LATIN, CYRILLIC, HANGUL, CJK, KANA... ou None pour un signe commun."""
    parts = unicodedata.name(char, "?").split()
    name = parts[1] if parts[0] in ("FULLWIDTH", "HALFWIDTH") and len(parts) > 1 else parts[0]
    if name in ("HIRAGANA", "KATAKANA", "KATAKANA-HIRAGANA"):
        return "KANA"  # le japonais mêle les deux : peu de katakanas ne doivent pas les faire écarter
    if name == "IDEOGRAPHIC":
        return "CJK"  # « 々 » de « 人々 »
    return None if name in NEUTRAL_SCRIPTS else name


def drop_foreign_scripts(words: list[Word], share: float = 0.05) -> list[Word]:
    """Retire les mots écrits dans un alphabet étranger au film (« привет » au milieu du danois).

    Les écritures du film sont celles qui font au moins share de ses lettres, plus le latin,
    toujours admis (noms propres, mots anglais) : rien à déclarer par langue, et le japonais
    garde ses kanjis, hiraganas et katakanas.
    """
    counts = Counter(script_of(ch) for w in words for ch in w.text if ch.isalpha())
    total = sum(counts.values())
    allowed = {s for s, n in counts.items() if n >= share * total} | {"LATIN", None}
    return [w for w in words if all(script_of(ch) in allowed for ch in w.text if ch.isalpha())]

SENTENCE_END = (".", "?", "!", "…", "。", "？", "！")
CLAUSE_END = (",", ";", ":", "、", "，")
# Abréviations courantes qui ne ferment pas la phrase (anglais, français, italien...).
ABBREVIATIONS = {"mr.", "mrs.", "ms.", "dr.", "st.", "jr.", "sr.", "vs.", "m.", "mme.", "mlle.", "sig.", "dott.", "prof."}


def ends_sentence(text: str) -> bool:
    return text.endswith(SENTENCE_END) and text.lower().lstrip("-«“\"'( ") not in ABBREVIATIONS


@dataclass(frozen=True)
class Rules:
    max_chars_per_line: int = 42
    max_lines: int = 2
    max_duration: float = 7.0
    min_duration: float = 0.833
    min_gap: float = 0.083
    pause: float = 1.0  # un silence plus long ferme le sous-titre après une ponctuation
    long_pause: float = 2.5  # ... et même au milieu d'une phrase
    linger: float = 0.3  # le sous-titre reste affiché un peu après la fin de la parole
    max_cps: float = 20.0  # vitesse de lecture au-delà de laquelle on cherche à fusionner
    merge_gap: float = 1.0  # silence maximal entre deux sous-titres fusionnés
    chain_gap: float = 0.5  # en dessous, le sous-titre reste affiché jusqu'au suivant
    snap_early: float = 0.5  # un début avancé jusqu'à un changement de plan aussi proche...
    snap_late: float = 0.25  # ... ou retardé jusqu'à un plan à peine plus tard que la parole
    snap_end: float = 0.5  # une fin à moins de ça d'un changement de plan est calée dessus


def width(text: str) -> int:
    """Longueur affichée d'une ligne : les signes diacritiques (voyelles thaïes, hindi) ne prennent pas de place."""
    return sum(1 for c in text if not unicodedata.combining(c))


def join(words: list[Word], sep: str = " ") -> str:
    if sep:
        return sep.join(w.text for w in words)
    # Langue écrite sans espaces (japonais, thaï) : on garde celles que le moteur a écrites, et
    # les passages en alphabet latin en gardent
    # (« I'm the answer » dans une chanson, pas « I'mtheanswer »). Entre deux lettres seulement :
    # le moteur découpe aussi les nombres (« 8 », « 0 », « 0 ») et les élisions (« I' », « m »).
    text = ""
    for w in words:
        if text and w.text and text[-1].isascii() and (text[-1].isalpha() or text[-1] in ".,!?")\
                and w.text[0].isascii() and w.text[0].isalpha():
            text += " "
        text += w.text
    return text.strip()


def wrap(words: list[Word], rules: Rules, sep: str = " ") -> str | None:
    """Texte réparti sur au plus max_lines lignes, ou None si ça ne tient pas."""
    text = join(words, sep)
    if width(text) <= rules.max_chars_per_line:
        return text
    if rules.max_lines < 2:
        return None
    best, best_score = None, None
    for i in range(1, len(words)):
        top, bottom = join(words[:i], sep), join(words[i:], sep)
        if width(top) > rules.max_chars_per_line or width(bottom) > rules.max_chars_per_line:
            continue
        # Lignes équilibrées, mais une coupure après une ponctuation l'emporte sur un léger déséquilibre.
        score = abs(width(top) - width(bottom)) - (25 if top.endswith(SENTENCE_END + CLAUSE_END) else 0)
        if best_score is None or score < best_score:
            best, best_score = f"{top}\n{bottom}", score
    return best


def speakers_of(words: list[Word]) -> list[str]:
    seen: list[str] = []
    for w in words:
        if w.speaker and w.speaker not in seen:
            seen.append(w.speaker)
    return seen


def dialogue(a: list[Word], b: list[Word], rules: Rules, sep: str = " ") -> str | None:
    """Deux personnages dans un même sous-titre : une ligne chacun, précédée d'un tiret."""
    top, bottom = f"- {join(a, sep)}", f"- {join(b, sep)}"
    if rules.max_lines < 2 or max(width(top), width(bottom)) > rules.max_chars_per_line:
        return None
    return f"{top}\n{bottom}"


def merged_text(a: list[Word], b: list[Word], rules: Rules, sep: str = " ") -> str | None:
    """Texte de la fusion de deux sous-titres voisins, ou None si elle n'est pas permise."""
    sa, sb = speakers_of(a), speakers_of(b)
    if sa and sb and set(sa) != set(sb):
        # Deux personnages : seulement deux répliques d'un seul locuteur chacune, en dialogue.
        return dialogue(a, b, rules, sep) if len(sa) == 1 and len(sb) == 1 else None
    if len(set(sa) | set(sb)) > 1:
        return None
    return wrap(a + b, rules, sep)


def _split_point(words: list[Word]) -> int | None:
    """Meilleur endroit où couper une suite de mots trop longue (indice du dernier mot gardé)."""
    best, best_score = None, 0.0
    for i in range(len(words) // 3, len(words) - 1):
        gap = words[i + 1].start - words[i].end
        score = gap + (1.0 if ends_sentence(words[i].text) else 0.5 if words[i].text.endswith(CLAUSE_END) else 0)
        if score > best_score:
            best, best_score = i, score
    return best


def segment(words: list[Word], rules: Rules = Rules(), sep: str = " ", shots: list[float] | None = None) -> list[Cue]:
    groups: list[list[Word]] = []
    current: list[Word] = []
    for word in drop_foreign_scripts(words):
        if current:
            gap, prev = word.start - current[-1].end, current[-1].text
            # Une hésitation au milieu d'une phrase (« I'm... not kidding ») ne la coupe pas.
            paused = gap > rules.long_pause or (gap > rules.pause and prev.endswith(SENTENCE_END + CLAUSE_END))
            # Un autre personnage prend la parole : nouveau sous-titre. Un changement en pleine
            # phrase, sans silence, est presque toujours une erreur de la diarisation : ignoré.
            turn = (word.speaker and current[-1].speaker and word.speaker != current[-1].speaker
                    and (prev.endswith(SENTENCE_END + CLAUSE_END) or gap > 0.3))
            if paused or ends_sentence(prev) or turn:
                groups.append(current)
                current = [word]
                continue
            if wrap(current + [word], rules, sep) is None or word.end - current[0].start > rules.max_duration:
                cut = _split_point(current)
                if cut is None:
                    groups.append(current)
                    current = [word]
                else:
                    groups.append(current[:cut + 1])
                    current = current[cut + 1:] + [word]
                continue
        current.append(word)
    if current:
        groups.append(current)
    groups = drop_credits([g for g in groups if not only_interjections(g, sep) and not unreliable(g)], sep)

    cues = [Cue(g[0].start, end, wrap(g, rules, sep) or join(g, sep), g) for g, end in collapse_repeats(groups, rules)]
    return fix_timing(merge_short(cues, rules, sep, shots), rules, shots)


# Génériques de sous-titrage que Whisper invente sur la musique ou le silence : il a appris sur des
# sous-titres de télévision qui finissaient ainsi (« Tekstet av Nicolai Winther »). Le moteur y croit,
# le filtre de confiance ne les voit donc pas.
CREDITS = re.compile(
    r"tekstet av|teksting|undertekst(er)? (av|af|:)|tekster af|danske tekster|svensk text|text(ning)? av|"
    r"sous-titr(es|age|é|és)\b.{0,20}(par|:|réalis|st')|sous-titrage st|"
    r"subtitle[ds]? by|captions? by|transcri(pt|bed) by|amara\.org|thanks? (you )?for watching|"
    r"untertitel (im auftrag|von|der|:)|sottotitoli (creati|a cura|di|:)|subt[ií]tulos (realizados|por|de|:)|"
    r"napisy (stworzone|wykonane|przygotowane|by|:)|"
    r"ご視聴ありがとうございました|チャンネル登録|字幕(制作|提供|by)|请不吝点赞|字幕由|字幕组|明镜与点点|"
    r"(谢谢|感谢)(大家)?(观看|收看)|(謝謝|感謝)(大家)?(觀看|收看)|"
    r"시청해\s?주셔서\s?감사합니다|구독(과|하고|\s|,)*좋아요|구독\s?(부탁|해\s?주세요)|자막\s?(제공|제작|:)|"
    r"субтитр\w*\s+(сделал|создавал|подготовил|by|от|:)|редактор субтитров|корректор\s+[а-яё]\.|"
    r"спасибо за просмотр|подписывайтесь на|дякую за перегляд|підписуйтесь|"
    r"اشترك(وا)? في القناة|شكرا\S* (لل|على ال)مشاهدة|نانسي قنقر|زیرنویس|"
    r"תודה שצפיתם|כתוביות (על ידי|:)|תורגם (על ידי|ע\"י)|"
    r"देखने के लिए धन्यवाद|सब्सक्राइब|ขอบคุณที่รับชม|กดติดตาม|ซับไทย|"
    r"altyaz[ıi]|izlediğiniz için teşekkür|abone olmayı unutmayın|"
    r"cảm ơn (các bạn )?đã (theo dõi|xem)|hãy (đăng ký|subscribe)|đăng ký kênh|phụ đề (bởi|:|được)|"
    r"terima kasih (telah|sudah|karena) menonton|(subtitle|diterjemahkan) oleh|jangan lupa (like|subscribe)",
    re.IGNORECASE)
CREDIT_TAIL = 20.0  # secondes : les noms qui suivent (« Nicolai », « Winther ») arrivent en fragments


def drop_credits(groups: list[list[Word]], sep: str = " ") -> list[list[Word]]:
    """Sans les génériques inventés, ni les fragments de noms qui les suivent (deux mots au plus)."""
    out, tail_until = [], -1.0
    for g in groups:
        if CREDITS.search(join(g, sep)):
            tail_until = g[-1].end + CREDIT_TAIL
        elif g[0].start <= tail_until and len(g) <= 2:
            tail_until = g[-1].end + CREDIT_TAIL
        else:
            tail_until = -1.0
            out.append(g)
    return out


def _said(words: list[Word]) -> str:
    return re.sub(r"[\W_]+", " ", " ".join(w.text for w in words)).strip().lower()


def collapse_repeats(groups: list[list[Word]], rules: Rules) -> list[tuple[list[Word], float]]:
    """Une même réplique dite plusieurs fois d'affilée (« Jeg kommer! » ×3, ou une boucle de Whisper)
    devient un seul sous-titre, affiché le temps de toutes les répétitions. Renvoie (mots, fin)."""
    out: list[tuple[list[Word], float]] = []
    for g in groups:
        if out:
            first, end = out[-1]
            if (_said(g) == _said(first) and g[0].start - end <= rules.long_pause
                    and g[-1].end - first[0].start <= rules.max_duration):
                out[-1] = (first, g[-1].end)
                continue
        out.append((g, g[-1].end))
    return out


def _cps(cue: Cue) -> float:
    duration = cue.end - cue.start
    return len(cue.text.replace("\n", " ")) / duration if duration > 0 else float("inf")


def merge_short(cues: list[Cue], rules: Rules, sep: str = " ", shots: list[float] | None = None) -> list[Cue]:
    """Fusionne, tant qu'il en reste, un sous-titre trop bref ou trop rapide à l'affichage
    avec le voisin dont le sépare le plus court silence, si le tout tient sur l'écran."""
    cues = list(cues)
    while True:
        shown = fix_timing([replace(c) for c in cues], rules, shots)
        for i, cue in enumerate(shown):
            if cue.end - cue.start >= rules.min_duration - 0.001 and _cps(cue) <= rules.max_cps:
                continue
            options = []
            for j in (i - 1, i + 1):
                if not 0 <= j < len(cues):
                    continue
                a, b = (cues[j], cues[i]) if j < i else (cues[i], cues[j])
                words = a.words + b.words
                text = merged_text(a.words, b.words, rules, sep)
                if b.start - a.end <= rules.merge_gap and b.end - a.start <= rules.max_duration and text:
                    options.append((b.start - a.end, min(i, j), Cue(a.start, b.end, text, words)))
            if options:
                _, k, merged = min(options, key=lambda o: o[0])
                cues[k:k + 2] = [merged]
                break
        else:
            return cues


def fix_timing(cues: list[Cue], rules: Rules, shots: list[float] | None = None) -> list[Cue]:
    """Calage d'affichage. cue.end entre en fin de parole et ressort en fin d'affichage."""
    shots = sorted(shots or [])

    def nearest(t: float, before: float, after: float) -> float | None:
        close = [s for s in shots if t - before <= s <= t + after]
        return min(close, key=lambda s: abs(s - t)) if close else None

    previous_end = float("-inf")
    for i, cue in enumerate(cues):
        speech_end = cue.end
        # Début calé sur un changement de plan tout proche, sans chevaucher le précédent.
        cut = nearest(cue.start, rules.snap_early, rules.snap_late)
        if cut is not None and cut >= previous_end + rules.min_gap and cut < speech_end:
            cue.start = cut
        next_start = cues[i + 1].start if i + 1 < len(cues) else float("inf")
        if shots and i + 1 < len(cues):
            # Le suivant sera peut-être avancé jusqu'à un plan : on lui laisse la place.
            next_cut = nearest(next_start, rules.snap_early, rules.snap_late)
            if next_cut is not None and next_cut > speech_end:
                next_start = min(next_start, next_cut)
        limit = next_start - rules.min_gap
        end = max(speech_end + rules.linger, cue.start + rules.min_duration)
        if limit - end < rules.chain_gap - rules.min_gap:
            end = limit  # silence trop court pour un écran vide : on enchaîne
        # Fin : pas de débordement de quelques images sur le plan suivant.
        cut = nearest(end, rules.snap_end, rules.snap_end)
        if cut is not None:
            if cut > end:
                end = cut - rules.min_gap
            elif cut - rules.min_gap >= speech_end and cut - rules.min_gap - cue.start >= rules.min_duration:
                end = cut - rules.min_gap
        cue.end = max(cue.start, min(end, limit, cue.start + rules.max_duration))
        previous_end = cue.end
    return cues

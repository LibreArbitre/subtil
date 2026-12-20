"""Codes de langue : ISO 639-1 en interne, ISO 639-2 dans les MKV, noms anglais pour les modèles.

La table couvre les langues de Whisper large-v3. Chaque moteur déclare celles qu'il traite
vraiment (Qwen3-ASR : 11 avec horodatage des mots) ; les autres vont au moteur suivant.
"""

# code ISO 639-1 -> (nom anglais, codes ISO 639-2 B et T et variantes rencontrées dans les MKV)
LANGUAGES: dict[str, tuple[str, frozenset[str]]] = {
    "af": ("Afrikaans", frozenset({"afr"})),
    "am": ("Amharic", frozenset({"amh"})),
    "ar": ("Arabic", frozenset({"ara"})),
    "az": ("Azerbaijani", frozenset({"aze"})),
    "be": ("Belarusian", frozenset({"bel"})),
    "bg": ("Bulgarian", frozenset({"bul"})),
    "bn": ("Bengali", frozenset({"ben"})),
    "bs": ("Bosnian", frozenset({"bos"})),
    "ca": ("Catalan", frozenset({"cat"})),
    "cs": ("Czech", frozenset({"cze", "ces"})),
    "cy": ("Welsh", frozenset({"wel", "cym"})),
    "da": ("Danish", frozenset({"dan"})),
    "de": ("German", frozenset({"ger", "deu"})),
    "el": ("Greek", frozenset({"gre", "ell"})),
    "en": ("English", frozenset({"eng"})),
    "es": ("Spanish", frozenset({"spa"})),
    "et": ("Estonian", frozenset({"est"})),
    "eu": ("Basque", frozenset({"baq", "eus"})),
    "fa": ("Persian", frozenset({"per", "fas"})),
    "fi": ("Finnish", frozenset({"fin"})),
    "fil": ("Filipino", frozenset({"fil", "tgl", "tl"})),
    "fr": ("French", frozenset({"fre", "fra"})),
    "gl": ("Galician", frozenset({"glg"})),
    "gu": ("Gujarati", frozenset({"guj"})),
    "he": ("Hebrew", frozenset({"heb", "iw"})),
    "hi": ("Hindi", frozenset({"hin"})),
    "hr": ("Croatian", frozenset({"hrv"})),
    "hu": ("Hungarian", frozenset({"hun"})),
    "hy": ("Armenian", frozenset({"arm", "hye"})),
    "id": ("Indonesian", frozenset({"ind"})),
    "is": ("Icelandic", frozenset({"ice", "isl"})),
    "it": ("Italian", frozenset({"ita"})),
    "ja": ("Japanese", frozenset({"jpn"})),
    "ka": ("Georgian", frozenset({"geo", "kat"})),
    "kk": ("Kazakh", frozenset({"kaz"})),
    "km": ("Khmer", frozenset({"khm"})),
    "kn": ("Kannada", frozenset({"kan"})),
    "ko": ("Korean", frozenset({"kor"})),
    "la": ("Latin", frozenset({"lat"})),
    "lb": ("Luxembourgish", frozenset({"ltz"})),
    "lo": ("Lao", frozenset({"lao"})),
    "lt": ("Lithuanian", frozenset({"lit"})),
    "lv": ("Latvian", frozenset({"lav"})),
    "mk": ("Macedonian", frozenset({"mac", "mkd"})),
    "ml": ("Malayalam", frozenset({"mal"})),
    "mn": ("Mongolian", frozenset({"mon"})),
    "mr": ("Marathi", frozenset({"mar"})),
    "ms": ("Malay", frozenset({"may", "msa"})),
    "mt": ("Maltese", frozenset({"mlt"})),
    "my": ("Burmese", frozenset({"bur", "mya"})),
    "ne": ("Nepali", frozenset({"nep"})),
    "nl": ("Dutch", frozenset({"dut", "nld"})),
    "no": ("Norwegian", frozenset({"nor", "nob", "nno", "nb", "nn"})),
    "pa": ("Punjabi", frozenset({"pan"})),
    "pl": ("Polish", frozenset({"pol"})),
    "ps": ("Pashto", frozenset({"pus"})),
    "pt": ("Portuguese", frozenset({"por"})),
    "ro": ("Romanian", frozenset({"rum", "ron"})),
    "ru": ("Russian", frozenset({"rus"})),
    "si": ("Sinhala", frozenset({"sin"})),
    "sk": ("Slovak", frozenset({"slo", "slk"})),
    "sl": ("Slovenian", frozenset({"slv"})),
    "sq": ("Albanian", frozenset({"alb", "sqi"})),
    "sr": ("Serbian", frozenset({"srp"})),
    "sv": ("Swedish", frozenset({"swe"})),
    "sw": ("Swahili", frozenset({"swa"})),
    "ta": ("Tamil", frozenset({"tam"})),
    "te": ("Telugu", frozenset({"tel"})),
    "th": ("Thai", frozenset({"tha"})),
    "tr": ("Turkish", frozenset({"tur"})),
    "uk": ("Ukrainian", frozenset({"ukr"})),
    "ur": ("Urdu", frozenset({"urd"})),
    "uz": ("Uzbek", frozenset({"uzb"})),
    "vi": ("Vietnamese", frozenset({"vie"})),
    "yi": ("Yiddish", frozenset({"yid"})),
    "yue": ("Cantonese", frozenset({"yue"})),
    "zh": ("Chinese", frozenset({"chi", "zho"})),
}

# Langues écrites sans espaces entre les mots : le découpage ne doit pas en ajouter.
# Le thaï, le lao, le birman et le khmer n'en mettent qu'entre les groupes de mots, que
# Whisper garde en tête du mot qui suit.
NO_SPACE_LANGUAGES = frozenset({"zh", "ja", "yue", "th", "lo", "my", "km"})

# Codes que Whisper attend quand ils diffèrent du code interne.
WHISPER_CODES = {"fil": "tl"}


def normalize(code: str | None) -> str | None:
    """ISO 639-1 à partir d'un code 639-1, 639-2 ou d'un nom anglais ; None si inconnu."""
    if not code:
        return None
    code = code.strip().lower()
    for iso1, (name, iso2) in LANGUAGES.items():
        if code == iso1 or code in iso2 or code == name.lower():
            return iso1
    return None


def english_name(iso1: str) -> str:
    return LANGUAGES[iso1][0]

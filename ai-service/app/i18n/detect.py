"""Multilingual detection across the seven supported languages.

Two stages, in order:

1. **Script.** Bengali and Tamil have their own Unicode blocks, so a query in
   either is settled immediately. Latin text is English unless romanised
   Indic markers say otherwise.
2. **Markers.** Hindi, Bhojpuri, Maithili and Marathi all use Devanagari, so
   script cannot separate them. Diagnostic function words decide — "बा" is
   Bhojpuri, "अछि" is Maithili, "आहे" is Marathi, and none appears in standard
   Hindi. Hindi is the default when nothing is diagnostic, since it is both the
   most common input and the safest fallback for the Devanagari group.

`langdetect` is consulted last and only for Latin text; the target queries are
short code-switched fragments, which is exactly what it handles worst.
"""

from __future__ import annotations

import re

from .registry import DEVANAGARI_LANGUAGES, LANGUAGES, SCRIPT_RANGES

_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_BENGALI = re.compile(r"[ঀ-৿]")
_TAMIL = re.compile(r"[஀-௿]")
_LATIN = re.compile(r"[A-Za-z]")

# Romanised Indic that carries no native script but is clearly not English.
# Weights: 2 for words no English query contains (bhav, daam), 1 for ordinary
# Hindi function words, 0.5 for words Indian English uses too ("mandi").
ROMANISED_MARKERS: dict[str, dict[str, float]] = {
    "hi": {
        **dict.fromkeys((
            "kya", "kitna", "kitne", "kaun", "kharid", "kharidne", "bech", "bechu", "bechne",
            "chahiye", "hai", "hain", "mera", "mere", "meri",
            # Postpositions and common nouns. Without these, "Bhagalpur mein onion
            # ka rate" and "phool gobhi ka daam" were both classified as English.
            "mein", "me", "ka", "ki", "ke", "se", "ko", "par", "pe", "kisan", "aaj", "kal",
            "phool", "gobhi", "ya", "aur", "kab", "kyu", "kyun", "kaise", "kahan", "kaha",
            "abhi", "sahi", "koi", "bhai", "batao", "bataye", "bataiye", "wala", "wale",
            "wali", "ruku", "rukun", "karu", "karun", "tak", "raha", "rahi", "rahe", "hoga",
            "hogi", "milega", "agle", "pichle", "hafte", "mahine", "saal", "rupaye", "kilo",
            # Pronouns, light verbs and the words of a support-price question;
            # without them "tum kaun ho" and "claim kaise kare" read as English.
            "tum", "ho", "hum", "kare", "karen", "karein", "karna", "kitni", "kaisa", "kaisi",
            "kyon", "nahi", "nahin", "hota", "hoti", "hote", "lagta", "lagti", "milta", "milti",
            "samarthan", "mulya", "sarkar", "sarkari", "accha",
        ), 1.0),
        **dict.fromkeys(("bhav", "bhaw", "bhaav", "bhao", "daam", "kimat", "keemat"), 2.0),
        "mandi": 0.5,
    },
    "bho": dict.fromkeys(("ba", "bate", "ketna", "kawan", "raua", "hamni", "hamar"), 1.0),
    "mai": dict.fromkeys(("achi", "achhi", "katek", "ahaan", "hamar", "chhathi"), 1.0),
    "mr": {
        **dict.fromkeys(("aahe", "ahe", "kiti", "kasa", "mala", "pahije", "kanda",
                         "cha bhav", "sanga", "kay", "kandyala", "kandyacha", "kuthe",
                         "vikayla", "thambu", "viku", "adharbhut", "hamibhav", "kadhi",
                         "kashi", "kase", "karaychi", "karayche"), 1.0),
        **dict.fromkeys(("la", "cha", "chi", "che"), 0.5),
    },
    "bn": {
        **dict.fromkeys(("dam", "ache", "amar", "kinche", "aloor", "kobe", "kemon"), 1.0),
        # "koto" (how much) has no Hindi reading; "dam" folds onto Hindi "daam".
        "koto": 2.0,
    },
    "ta": dict.fromkeys(("evvalavu", "vilai", "enna", "yaar", "thakkali", "vengayam",
                         "urulai", "inru", "indru"), 1.0),
}

# Hindi crop names typed in Latin are evidence of Hindi too; the ones Indian
# English also uses ("bajra", "jowar", "paddy") count for less.
_DUAL_USE_CROPS = frozenset({
    "bajra", "jowar", "ragi", "arhar", "tur", "moong", "urad", "chana", "jeera", "dhania",
    "methi", "palak", "bhindi", "supari", "copra", "khopra", "kambu", "mung", "urd",
})


# English function words. A question with none of them and one Indic marker
# is not English.
_ENGLISH_WORDS = frozenset({
    "what", "is", "are", "was", "were", "the", "a", "an", "of", "in", "on", "for", "to",
    "from", "how", "much", "many", "should", "would", "could", "i", "my", "me", "we", "our",
    "you", "your", "will", "can", "do", "does", "did", "which", "where", "when", "why",
    "who", "there", "this", "that", "these", "those", "it", "and", "or", "but", "with",
    "at", "by", "today", "now", "near", "tell",
})

# A Latin word ending in the Marathi genitive, on a stem long enough not to be
# chance: Hindi "socha", "bache" and "pucha" are too short to match. Matched on
# folded text, where "chi" is "ci"; a bare "-ace" is left out, because English
# "replace" and "marketplace" end that way.
_MARATHI_GENITIVE = re.compile(
    r"(?<= )[a-z]{3,}(?:a(?:ci|ca)|ya(?:ci|ca|ce)|o(?:ci|ca|ce))(?= )"
)


def _romanised_weights() -> dict[str, dict[str, float]]:
    """Marker weights folded with the matcher's spelling rules, built once."""
    global _ROMANISED_FOLDED
    if _ROMANISED_FOLDED is None:
        from ..nlp.crops import romanised_forms
        from ..nlp.textnorm import normalise

        folded: dict[str, dict[str, float]] = {}
        for code, markers in ROMANISED_MARKERS.items():
            folded[code] = {normalise(marker): weight for marker, weight in markers.items()}
        claimed = {m for code, markers in folded.items() if code != "hi" for m in markers}
        for form in romanised_forms():
            key = normalise(form)
            if " " in form or key in claimed:
                continue  # "aloor" is Bengali, "kanda" Marathi
            weight = 0.5 if form in _DUAL_USE_CROPS else 1.0
            if key not in folded["hi"]:
                folded["hi"][key] = weight
                _CROP_MARKERS.add(key)
        _ROMANISED_FOLDED = folded
    return _ROMANISED_FOLDED


_ROMANISED_FOLDED: dict[str, dict[str, float]] | None = None
_NAMES: frozenset[str] | None = None


def _known_names() -> frozenset[str]:
    """Every crop and place name, folded, one word each.

    A word that is itself a name is never an inflection: "Pollachi" and
    "tapioca" end like a Marathi genitive, and इलायची (cardamom) like the
    Marathi "-ायची", but they are a town and two crops.
    """
    global _NAMES
    if _NAMES is None:
        from ..nlp.crops import CROPS
        from ..nlp.textnorm import normalise
        from ..nlp.vocab import place_pairs

        surfaces = [form for crop in CROPS for form in crop.surface_forms()]
        surfaces += [form for form, _ in place_pairs()]
        _NAMES = frozenset(
            word for form in surfaces if form for word in normalise(form).split()
        )
    return _NAMES


# The Hindi markers that are only crop names. Indian English says "masoor dal"
# and "bhindi" too, so these never decide a question on their own.
_CROP_MARKERS: set[str] = set()


def script_of(text: str) -> str:
    """Dominant script in the text."""
    counts = {
        "devanagari": len(_DEVANAGARI.findall(text)),
        "bengali": len(_BENGALI.findall(text)),
        "tamil": len(_TAMIL.findall(text)),
        "latin": len(_LATIN.findall(text)),
    }
    best = max(counts, key=lambda key: counts[key])
    return best if counts[best] > 0 else "unknown"


def script_ratio(text: str, script: str) -> float:
    pattern = {
        "devanagari": _DEVANAGARI, "bengali": _BENGALI,
        "tamil": _TAMIL, "latin": _LATIN,
    }.get(script)
    if pattern is None:
        return 0.0
    total = sum(
        len(p.findall(text)) for p in (_DEVANAGARI, _BENGALI, _TAMIL, _LATIN)
    )
    return len(pattern.findall(text)) / total if total else 0.0


def _folded_markers(code: str) -> tuple[tuple[str, int], ...]:
    """A language's markers, lightly folded, with the score each earns.

    Only case, punctuation and digits are folded. The spelling folding the
    entity matchers use would erase exactly what tells the languages apart:
    Hindi बेचूँ and Maithili बेचू differ only in the nasal sign.
    """
    cached = _FOLDED_MARKERS.get(code)
    if cached is None:
        from ..nlp.textnorm import light_normalise

        cached = tuple(
            (light_normalise(marker), 2 if len(marker) > 3 else 1)
            for marker in LANGUAGES[code].markers
        )
        _FOLDED_MARKERS[code] = cached
    return cached


_FOLDED_MARKERS: dict[str, tuple[tuple[str, int], ...]] = {}


def _maithili_genitives(tokens: list[str]) -> int:
    """Maithili marks the genitive by fusing -क onto the noun: आलूक, धानक.

    Counted only when what precedes the -क is a crop or place the lexicon
    knows, which is what keeps ordinary Hindi words ending in क out.
    """
    from ..nlp.vocab import crop_matcher, place_matcher

    hits = 0
    for token in tokens:
        if len(token) >= 3 and token.endswith("क"):
            stem = token[:-1]
            for matcher in (crop_matcher(), place_matcher()):
                if any(m.start == 0 and m.end == len(stem) for m in matcher.find(stem, folded=True)):
                    hits += 1
                    break
    return hits


def _marathi_place_cases(tokens: list[str]) -> int:
    """Marathi fuses -ला ("to/at") onto a place name: अहमदनगरला, नाशिकला.

    Hindi writes it apart (नासिक को), so a place the gazetteer knows with -ला
    fused to it is Marathi. Counted only when the stem is that place exactly.
    """
    from ..nlp.vocab import place_matcher

    hits = 0
    for token in tokens:
        if len(token) >= 5 and token.endswith("ला"):
            stem = token[:-2]
            if any(m.start == 0 and m.end == len(stem) and not m.fuzzy
                   for m in place_matcher().find(stem, folded=True)):
                hits += 1
    return hits


def _marker_scores(text: str, codes: tuple[str, ...]) -> dict[str, int]:
    """Count diagnostic markers per candidate language.

    Markers are matched as whole words, on spelling-folded text: "मला" (Marathi
    "to me") inside "शिमला" is not Marathi, and "हमार" inside "हमारा" is not
    Bhojpuri.
    """
    from ..nlp.textnorm import light_normalise, normalise

    padded = f" {light_normalise(text)} "
    tokens = normalise(text).split()
    scores: dict[str, int] = {}
    for code in codes:
        spec = LANGUAGES[code]
        hits = 0
        for marker, score in _folded_markers(code):
            if marker and f" {marker} " in padded:
                hits += score

        # Morphological signals count as strongly as a diagnostic word: an
        # inflection is at least as reliable an indicator as a lexical item.
        for pattern in spec.marker_patterns:
            if any(
                normalise(match.group(0)) not in _known_names()
                for match in re.finditer(pattern, text)
            ):
                hits += 2

        if code == "mai":
            hits += 2 * _maithili_genitives(tokens)
        if code == "mr":
            hits += 2 * _marathi_place_cases(tokens)

        scores[code] = hits
    return scores


def detect_language(text: str) -> str:
    """Return the language code for a query."""
    if not text or not text.strip():
        return "en"

    # Presence of an Indic script decides the language, even when Latin
    # characters outnumber it. Romanised place names and English loanwords are
    # long ("Patna", "tomato", "rate"), so a raw character count makes a
    # genuinely Hindi query look English — and answering it in English is
    # exactly the exclusion this system exists to remove.
    for candidate, code in (("bengali", "bn"), ("tamil", "ta")):
        if script_ratio(text, candidate) >= 0.15:
            return code

    script = "devanagari" if script_ratio(text, "devanagari") >= 0.15 else script_of(text)

    if script == "bengali":
        return "bn"
    if script == "tamil":
        return "ta"

    if script == "devanagari":
        scores = _marker_scores(text, DEVANAGARI_LANGUAGES)
        # Hindi is the fallback, so a non-Hindi language must actually out-score
        # it to win; ties go to Hindi.
        best = max(scores, key=lambda code: (scores[code], code != "hi"))
        if scores[best] > scores.get("hi", 0):
            return best
        return "hi"

    # Latin script from here.
    from ..nlp.textnorm import normalise

    padded = f" {normalise(text)} "
    romanised = {
        code: sum(weight for marker, weight in markers.items() if f" {marker} " in padded)
        for code, markers in _romanised_weights().items()
    }
    # The fused Marathi genitive: "mungachi" (of moong), "kandyacha".
    genitives = [w for w in _MARATHI_GENITIVE.findall(padded) if w not in _known_names()]
    romanised["mr"] += 2 * len(genitives)
    best_romanised = max(romanised, key=lambda code: romanised[code])
    if romanised[best_romanised] >= 2:
        return best_romanised
    # One marker is enough when nothing else in the question is English:
    # "rate batao" is Hindi, however short. A crop name is not such a marker.
    words = set(padded.split())
    if not _ENGLISH_WORDS & words:
        core = {
            code: sum(w for m, w in markers.items() if m in words and m not in _CROP_MARKERS)
            for code, markers in _romanised_weights().items()
        }
        core["mr"] += 2 * len(genitives)
        best_core = max(core, key=lambda code: core[code])
        if core[best_core] >= 1:
            return best_core
        # A Hindi crop name alongside another Hindi-leaning word, with nothing
        # English around them ("jalandhar aloo mandi rate", "mehsana mandi
        # isabgol rate"), is a farmer typing Hindi in Latin letters. A crop
        # name alone ("aloo price") still is not enough.
        if best_romanised == "hi" and romanised["hi"] >= 1.5:
            return "hi"

    try:  # pragma: no cover - optional dependency
        from langdetect import DetectorFactory, detect

        DetectorFactory.seed = 0
        code = detect(text)
        if code in LANGUAGES:
            return code
    except Exception:
        pass

    return "en"


def is_code_switched(text: str) -> bool:
    """True when the query mixes an Indic script with Latin.

    Code-switching is the norm in semi-urban speech, and the report specifies
    that such queries are answered in the Indic language rather than English.
    """
    if not text:
        return False
    latin = script_ratio(text, "latin")
    indic = max(
        script_ratio(text, "devanagari"),
        script_ratio(text, "bengali"),
        script_ratio(text, "tamil"),
    )
    return latin > 0.1 and indic > 0.1


def response_language(detected: str, text: str = "") -> str:
    """Language the primary answer is written in.

    A code-switched query is answered in its Indic language, never in English —
    the farmer reached for their own language for the part that mattered.
    """
    if detected in LANGUAGES and detected != "en":
        return detected
    if text and is_code_switched(text):
        script = script_of(text)
        return {"bengali": "bn", "tamil": "ta", "devanagari": "hi"}.get(script, "hi")
    return "en"


__all__ = [
    "detect_language",
    "response_language",
    "is_code_switched",
    "script_of",
    "script_ratio",
    "SCRIPT_RANGES",
]

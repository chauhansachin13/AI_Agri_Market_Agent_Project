"""Agricultural lexicon backing the NLP pipeline (Section 4.1).

Everything here is deterministic data. Intent trigger words are listed here;
crops come from `crops` and places from `gazetteer`, and the lookups other
modules have always imported from this module (STATE_DISTRICTS,
DISTRICT_CENTROIDS, PLACE_NAMES …) are derived from those two tables.
"""

from __future__ import annotations

from . import crops as _crops
from . import gazetteer as _gaz

# --- Section 4.1.2: intent trigger vocabulary -------------------------------
# Weight 4 marks a decisive phrase: a first-person decision ("should I sell",
# बेचूं, थांबू) or a direct request for a buyer ("who will buy", कौन लेगा).
# Weights 2-3 are ordinary evidence, 1 is supporting context.
#
# Phrases are matched spelling-insensitively at a word start, and a longer
# phrase consumes the shorter ones inside it — "where can I sell" counts as a
# buyer question, not also as the sell trigger "sell".
INTENT_TRIGGERS: dict[str, dict[str, int]] = {
    "price_query": {
        "price": 2, "prices": 2, "rate": 2, "rates": 2, "cost": 2, "value": 1,
        # "selling for" is a price idiom, not a sell question.
        "selling for": 4, "how much": 2, "how much does": 3, "what is the price": 3,
        "msp": 2, "minimum support price": 3, "best price": 3, "best mandi": 3,
        "highest price": 3, "wholesale": 1, "mandi rate": 2,
        "bhav": 2, "bhaw": 2, "bhao": 2, "daam": 2, "kimat": 2, "keemat": 2,
        "kitne ka": 2, "kitna": 1, "kitne": 1,
        "भाव": 2, "रेट": 2, "कीमत": 2, "दाम": 2, "मूल्य": 2, "कितना": 1, "कितने": 1,
        "सबसे ज्यादा भाव": 4, "सबसे अच्छा भाव": 4, "सबसे महंगा": 4, "सबसे अधिक": 3,
        "किस भाव": 3, "समर्थन मूल्य": 3,
        # "क्या" is deliberately absent: it opens sell and trend questions just
        # as often as price ones, and crediting it here produced ties.
        "दर": 2, "किंमत": 2, "किती": 1, "দাম": 2, "দর": 2, "কত": 1, "মূল্য": 2,
        "விலை": 2, "ரேட்": 2, "எவ்வளவு": 1, "केतना": 1, "कतेक": 1,
    },
    "buyer_search": {
        "buyer": 3, "buyers": 3, "buying": 2, "purchase": 2, "purchaser": 3, "trader": 3,
        "traders": 3, "who buys": 4, "who will buy": 4, "who is buying": 4, "contact": 2,
        "apmc": 2, "mandi contact": 3, "where can i sell": 4, "where to sell": 4,
        "where should i sell": 4, "need buyer": 4, "need a buyer": 4,
        "procurement centre": 4, "procurement center": 4, "commission agent": 3,
        "arhtiya": 3, "arhatiya": 3, "nearby": 1,
        "kharid": 3, "kaun lega": 4, "kaun kharidega": 4, "vyapari": 3, "byapari": 3,
        "kahan bechu": 4, "kaha bechu": 4, "kahan beche": 4, "grahak": 2,
        "खरीद": 3, "खरीदार": 3, "खरीददार": 3, "व्यापारी": 3, "कौन लेगा": 4,
        "कौन खरीदेगा": 4, "कौन खरीद": 4, "कौन लेता": 4, "संपर्क": 2, "खरीद केंद्र": 4,
        "कहां बेचूं": 4, "कहां बेचें": 4, "कहां बेचे": 4, "आढ़ती": 3, "ग्राहक": 2,
        "कहां बिकाई": 4, "कहां बिकेगा": 4, "कहां बिकी": 4, "kahan bikega": 4,
        "कौन": 1, "आसपास": 1,
        # "I have to sell" states the farmer's position; the question that
        # follows is nearly always who will take it.
        "बेचना है": 2, "bechna hai": 2,
        # Bhojpuri / Maithili future forms of "to buy": केओ किनत, के कीनी.
        "कीनत": 3, "किनत": 3, "किनैत": 3, "कीनी": 2, "बेपारी": 3, "कौन खरीदी": 4,
        "के खरीदी": 3,
        "खरेदी": 3, "खरेदीदार": 3, "कोण घेतो": 4, "कोण घेत": 4, "कोण खरेदी": 4,
        "कुठे विकू": 4, "विकायचा आहे": 2, "विकायचे आहे": 2, "व्यापारी कोण": 4,
        "ক্রেতা": 3, "কে কিনবে": 4, "কিনবে": 3, "কেনার": 2, "কিনছে": 3, "ব্যবসায়ী": 3,
        "কোথায় বিক্রি": 4,
        "வாங்குபவர்": 3, "வாங்கும்": 3, "வியாபாரி": 3, "யார் வாங்குவார்": 4,
        "வாங்குகிறார்": 3,
    },
    "sell_advice": {
        "should i sell": 4, "sell now": 3, "sell or wait": 4, "sell or hold": 4, "or wait": 3,
        "or hold": 3, "should i wait": 4, "should i hold": 4, "should i store": 4,
        "store or sell": 4, "or sell": 3, "hold for": 3, "right time to sell": 4,
        "good time to sell": 4, "advice": 2, "wait": 2, "hold": 2, "sell": 1, "profit": 1,
        "bechu": 4, "bech du": 4, "bech de": 3, "bech dena": 3, "ruku": 4, "rukun": 4,
        "wait karu": 4, "wait karun": 4, "ruk jau": 4, "sahi time": 3, "sahi samay": 3,
        "salah": 2, "bech": 2,
        # An explicit first-person sell verb is a strong signal, and has to beat
        # the price noun that almost always appears alongside it.
        "बेचूं": 4, "बेच दूं": 4, "बेच दें": 4, "बेच दे": 3, "बेच देना": 3, "बेचना ठीक": 4,
        "बेचने का सही": 4, "सही समय": 3, "रुकूं": 4, "रुक जाऊं": 4, "रुकें": 3,
        "रोक के": 3, "रोककर": 3, "रखूं": 3, "इंतजार": 3, "सलाह": 2, "बेच": 2, "बेचना": 1,
        "चाहिए": 1,
        "बेचीं": 4, "रुकीं": 4, "बेच दीं": 4, "बेचब": 4, "रुकब": 4,
        "विकू": 4, "थांबू": 4, "साठवून": 3, "साठवू": 4, "ठेवू": 3, "सल्ला": 2, "विक्री": 2,
        "विकावा": 4, "विकावे": 4, "थांबावे": 4, "थांबावा": 4,
        "bechna sahi": 4, "बेचना सही": 4,
        "বিক্রি করব": 4, "বেচব": 4, "অপেক্ষা": 3, "রাখব": 3, "পরামর্শ": 2, "বিক্রি": 2,
        "রেখে দেব": 4,
        "விற்கலாமா": 4, "விற்க சரியான": 4, "விற்க": 3, "விற்பனை": 2, "காத்திரு": 3,
        "ஆலோசனை": 2,
    },
    "trend_analysis": {
        "trend": 3, "trends": 3, "forecast": 4, "prediction": 3, "predict": 3, "outlook": 3,
        "rising": 3, "falling": 3, "going up": 3, "going down": 3, "go up": 3, "go down": 3,
        "rise": 3, "fall": 3, "fallen": 3, "fell": 3, "increase": 3, "increased": 3,
        "decrease": 3, "decreased": 3, "up or down": 3, "last week": 3, "last month": 3,
        "last year": 3, "next week": 3, "next month": 3, "history": 2, "historical": 2,
        "compare": 2, "cheap": 2, "cheaper": 2, "expensive": 2, "costly": 2, "why": 1,
        "since": 1,
        "badh": 3, "badhega": 4, "badhenge": 4, "badh raha": 3, "ghat raha": 3,
        "ghatega": 4, "gir raha": 3, "girega": 4, "girenge": 4, "gira": 3, "giravat": 4,
        "teji": 3, "sasta": 2, "mehenga": 2, "mehnga": 2, "mahanga": 2, "kab tak": 2,
        "pichle": 2, "agle hafte": 3, "agle mahine": 3, "rujhan": 3, "kya rahega": 3,
        "kaisa rahega": 3, "kam hua": 3, "kam ho": 3, "kam kyu": 3, "kam kyun": 3,
        "itna kam": 3, "kyu": 1, "kyun": 1, "upar jayega": 4, "niche jayega": 4,
        "down": 3, "costlier": 3, "dearer": 3, "drop": 3,
        # Words that denote a *change* in price, as opposed to its level.
        "बढ़ा": 3, "बढ़ी": 3, "बढ़े": 3, "बढ़ेगा": 4, "बढ़ेंगे": 4, "बढ़ रहा": 3,
        "बढ़ रही": 3, "बढ़त": 3, "बढ़ल": 3, "बढ़ि": 3, "बढ़ने": 3, "घटा": 3, "घटी": 3,
        "घटे": 3, "घटेगा": 4, "घट रहा": 3, "घट रही": 3, "घटत": 3, "घटल": 3, "घटि": 3,
        "घटने": 3, "गिरा": 3, "गिरी": 3, "गिरे": 3, "गिरेगा": 4, "गिर रहा": 3,
        "गिर रही": 3, "गिरावट": 4, "गिरने": 3, "तेजी": 3, "मंदी": 3, "रुझान": 3,
        "सस्ता": 2, "सस्ती": 2, "महंगा": 2, "महंगी": 2, "सुधरेगा": 3, "कब तक": 2,
        "पिछले": 2, "पिछला": 2, "पछिला": 2, "हफ्ते": 2, "सप्ताह": 2, "महीने": 2,
        "पिछले हफ्ते": 4, "पिछले महीने": 4, "पिछले साल": 4, "अगले हफ्ते": 4,
        "अगले महीने": 4, "कैसा रहा": 3, "कैसा रहेगा": 3, "क्या रहेगा": 3, "इसी समय": 2,
        "क्यों": 1, "ऊपर जाएगा": 4, "नीचे जाएगा": 4, "ऊपर": 2, "नीचे": 2, "कम हुआ": 3,
        "कम होगा": 4, "ज्यादा हुआ": 3, "दोगुना": 3, "दोगुने": 3,
        "वाढला": 3, "वाढेल": 4, "वाढले": 3, "वाढत": 3, "वाढणार": 4, "कमी झाले": 3,
        "कमी झाला": 3, "कमी होईल": 4, "घसरला": 3, "घसरले": 3, "घसरण": 3, "मागील": 2,
        "गेल्या": 2, "पडले": 3, "पडला": 3, "पडतील": 4, "वाढतील": 4,
        "বাড়বে": 4, "বাড়ছে": 3, "বেড়েছে": 3, "বাড়ল": 3, "কমবে": 4, "কমছে": 3,
        "কমেছে": 3, "কমল": 3, "গত সপ্তাহে": 4, "গত মাসে": 4, "প্রবণতা": 3, "সস্তা": 2,
        "কেন": 1, "এত কম": 3, "কম কেন": 3,
        "உயருமா": 4, "உயர்ந்த": 3, "உயர்வு": 3, "குறைந்த": 3, "குறையுமா": 4, "குறைவு": 2,
        "கடந்த வாரம்": 4, "கடந்த மாதம்": 4, "போக்கு": 3, "ஏறுமா": 4, "இறங்குமா": 4,
    },
}

DEFAULT_INTENT = "price_query"

# Words that cancel a sell trigger next to them: "मुझे टमाटर नहीं बेचना, बस भाव
# बताओ" is a price question. Bengali and Tamil negate after the verb.
NEGATORS: frozenset[str] = frozenset({
    "नहीं", "नही", "मत", "ना", "not", "dont", "don", "never", "nahi", "nahin", "mat",
})
# Negators that follow the verb. They negate only at the end of the clause:
# "আলু এখন বেচব না রেখে দেব?" is "sell or keep", not "won't sell".
POST_NEGATORS: frozenset[str] = frozenset({"না", "வேண்டாம்", "नको", "नाही"})

# --- Section 4.1.3: crop vocabulary -----------------------------------------
# Agmarknet commodity name -> every accepted surface form.
CROP_VOCABULARY: dict[str, list[str]] = {
    crop.commodity: crop.surface_forms() for crop in _crops.CROPS
}

# Canonical Devanagari label used when answering in Hindi.
CROP_HINDI_LABEL: dict[str, str] = _crops.labels_for("hi")

# --- Quantity units ---------------------------------------------------------
# Normalised unit -> surface forms.  Conversion factors are to quintals, the
# unit Agmarknet reports modal price in.
UNIT_SYNONYMS: dict[str, list[str]] = {
    "quintal": ["quintal", "quintals", "qtl", "क्विंटल", "कुंतल", "कुंटल", "কুইন্টাল",
                "குவிண்டால்"],
    "kg": ["kg", "kgs", "kilo", "kilos", "kilogram", "किलो", "किग्रा", "কেজি", "கிலோ"],
    "ton": ["ton", "tons", "tonne", "tonnes", "टन", "টন", "டன்"],
    "maund": ["maund", "man", "मन"],
}

UNIT_TO_QUINTAL: dict[str, float] = {
    "quintal": 1.0,
    "kg": 0.01,
    "ton": 10.0,
    "maund": 0.373,
}

# --- Gazetteer (derived from `gazetteer`) -----------------------------------
# state -> districts, largest markets first.
STATE_DISTRICTS: dict[str, list[str]] = {
    state: [row[0] for row in rows] for state, rows in _gaz.DISTRICTS.items()
}

DISTRICT_CENTROIDS: dict[tuple[str, str], tuple[float, float]] = {
    (state, row[0]): (row[1], row[2])
    for state, rows in _gaz.DISTRICTS.items()
    for row in rows
}

# Canonical name -> its citation form in each script the system reads. A place
# without a known Bengali or Tamil form is shown in English in those languages
# rather than in a guessed transliteration.
PLACE_NAMES: dict[str, dict[str, str]] = {}
for _state, _forms in _gaz.STATES.items():
    PLACE_NAMES[_state] = {"deva": _forms[0], "beng": _forms[1], "taml": _forms[2]}
for _state, _rows in _gaz.DISTRICTS.items():
    for _row in _rows:
        _name = _row[0]
        _entry = PLACE_NAMES.setdefault(_name, {})
        _entry.setdefault("deva", _row[3])
        if _name in _gaz.BENGALI:
            _entry.setdefault("beng", _gaz.BENGALI[_name])
        if _name in _gaz.TAMIL:
            _entry.setdefault("taml", _gaz.TAMIL[_name])

# Every further form (spellings, old names, market towns) -> canonical name.
PLACE_SHORT_FORMS: dict[str, str] = {}
for _state, _forms in _gaz.STATES.items():
    for _form in _forms[3:]:
        PLACE_SHORT_FORMS.setdefault(_form, _state)
for _state, _rows in _gaz.DISTRICTS.items():
    for _row in _rows:
        for _form in _row[4:]:
            PLACE_SHORT_FORMS.setdefault(_form, _row[0])

# alias -> canonical, across every script. A place's own citation forms win
# over another place's alias, so "औरंगाबाद" stays Bihar's Aurangabad even though
# it is also the old name of Chhatrapati Sambhajinagar.
PLACE_ALIASES: dict[str, str] = {}
for _canonical, _scripts in PLACE_NAMES.items():
    for _form in _scripts.values():
        PLACE_ALIASES.setdefault(_form, _canonical)
for _form, _canonical in PLACE_SHORT_FORMS.items():
    PLACE_ALIASES.setdefault(_form, _canonical)

del _state, _forms, _rows, _row, _name, _entry, _form, _canonical, _scripts

# Language code -> the script key its place names are written in.
LANGUAGE_SCRIPT: dict[str, str] = {
    "hi": "deva", "bho": "deva", "mai": "deva", "mr": "deva",
    "bn": "beng", "ta": "taml", "en": "latin",
}


def _pincode_place(prefix: str) -> tuple[str, str] | None:
    district = _gaz.PINCODE_DISTRICTS.get(prefix)
    state = _gaz.PINCODE_STATE_OVERRIDES.get(prefix) or _gaz.PINCODE_STATES.get(prefix[:2])
    if district and state and district in STATE_DISTRICTS.get(state, ()):
        return state, district
    return None


# --- Pincode prefix -> (state, district) ------------------------------------
# First three digits are enough to place a pincode inside a postal region.
PINCODE_PREFIXES: dict[str, tuple[str, str]] = {
    prefix: place
    for prefix in _gaz.PINCODE_DISTRICTS
    if (place := _pincode_place(prefix)) is not None
}


def pincode_state(code: str) -> str | None:
    """The state a pincode belongs to, when its district is not known."""
    return _gaz.PINCODE_STATE_OVERRIDES.get(code[:3]) or _gaz.PINCODE_STATES.get(code[:2])


def localise_place(name: str | None, language: str = "hi") -> str | None:
    """Render a state or district in the script of the given language.

    Falls back to the canonical English spelling when no form is known, which
    is also what English itself gets. Mandi names are deliberately *not* passed
    through here: a farmer looks for the name painted on the yard gate, not a
    transliteration of it.
    """
    if not name:
        return name
    script = LANGUAGE_SCRIPT.get(language, "deva")
    if script == "latin":
        return name
    return PLACE_NAMES.get(name, {}).get(script, name)


def to_devanagari_place(name: str | None) -> str | None:
    """Devanagari form of a place. Retained for callers that assume Hindi."""
    return localise_place(name, "hi")


def all_districts() -> list[tuple[str, str]]:
    """Every (state, district) pair known to the gazetteer."""
    return [(state, d) for state, districts in STATE_DISTRICTS.items() for d in districts]


def crop_from_surface_form(token: str) -> str | None:
    """Resolve a single surface form to its Agmarknet commodity name."""
    from .entities import extract_crop

    return extract_crop(token)[0]

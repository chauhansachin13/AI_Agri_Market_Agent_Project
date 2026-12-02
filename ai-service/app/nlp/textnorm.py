"""Spelling-tolerant matching shared by crop and place extraction.

Farmers do not spell consistently, and nothing in the pipeline should depend
on them doing so. The same wheat is written गेहूं, गेहूँ, गेंहू and गेहू; the
same onion is pyaz, pyaaz and piyaj; the same district is Muzaffarpur,
Mujaffarpur and Muzzafarpur. Matching raw strings treats every one of those as
a different word, which is how a parser ends up "not knowing" a crop it has in
its vocabulary.

Both sides — the vocabulary and the query — are therefore folded to one
spelling-insensitive key before they are compared:

* **Devanagari** drops the nukta, anusvara and chandrabindu, merges long and
  short i/u, and folds श/ष into स and ळ into ल (so Marathi जळगाव meets Hindi
  जलगांव).
* **Bengali** gets the same treatment for its own signs.
* **Latin** collapses doubled letters, merges aa/ee/oo spellings and drops the
  aspirate h (so "bhav", "gobi"/"gobhi", "Nasik"/"Nashik" coincide).

Indic case endings are fused to the word (नाशिकमध्ये, কলকাতায়, சேலத்தில்), so a
vocabulary form may be followed by more letters of its own script; a form too
short to be distinctive must stand alone or take a listed ending. Latin typos
are recovered by an edit-distance pass that only ever runs against the
vocabulary, never against arbitrary words.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

# --------------------------------------------------------------------------- #
# Folding
# --------------------------------------------------------------------------- #
_DIGITS = str.maketrans(
    "०१२३४५६७८९" "০১২৩৪৫৬৭৮৯" "௦௧௨௩௪௫௬௭௮௯",
    "0123456789" * 3,
)

_INDIC_FOLD = str.maketrans({
    # Devanagari
    "़": None,      # nukta: ज़ -> ज, ड़ -> ड
    "ँ": None,      # chandrabindu
    "ं": None,      # anusvara: गेहूं / गेहूँ / गेंहू all lose it
    "ः": None,      # visarga
    "ऱ": "र",  # ऱ -> र  (Marathi साताऱ्यात)
    "ऩ": "न",  # ऩ -> न
    "ऴ": "ळ",  # ऴ -> ळ
    "ळ": "ल",  # ळ -> ल  (जळगाव meets जलगांव)
    "ी": "ि",  # ी -> ि
    "ू": "ु",  # ू -> ु
    "ई": "इ",  # ई -> इ
    "ऊ": "उ",  # ऊ -> उ
    "ॅ": "े",  # ॅ -> े  (टोमॅटो)
    "ॉ": "ो",  # ॉ -> ो
    "ऑ": "ओ",  # ऑ -> ओ
    "श": "स",  # श -> स  (नाशिक meets नासिक)
    "ष": "स",  # ष -> स
    # Bengali
    "়": None,      # nukta: য় -> য, ড় -> ড
    "ঁ": None,      # chandrabindu: পেঁয়াজ meets পেয়াজ
    "ং": None,      # anusvara
    "ঃ": None,      # visarga
    "ী": "ি",  # ী -> ি
    "ূ": "ু",  # ূ -> ু
    "ঈ": "ই",  # ঈ -> ই
    "ঊ": "উ",  # ঊ -> উ
    "শ": "স",  # শ -> স
    "ষ": "স",  # ষ -> স
    "ৎ": "ত",  # ৎ -> ত
    # Joiners carry no meaning for matching.
    "‌": None,
    "‍": None,
})

_ASPIRATE = re.compile(r"([bcdgjkptr])h+")
_DOUBLE = re.compile(r"([a-z])\1+")
_SPACES = re.compile(r"\s+")


def _words_only(text: str) -> str:
    # Letters, digits and combining marks survive; everything else separates
    # words. A regex \w is not enough: it treats Indic vowel signs (ा, ी) as
    # punctuation and would turn सरसों into "सरस".
    return "".join(
        ch if unicodedata.category(ch)[0] in "LMN" else " " for ch in text
    )


def _fold_latin_word(word: str) -> str:
    word = word.replace("ee", "i").replace("oo", "u")
    word = word.replace("ph", "f").replace("sh", "s")
    word = _ASPIRATE.sub(r"\1", word)
    word = word.replace("w", "v").replace("z", "j").replace("q", "k")
    return _DOUBLE.sub(r"\1", word)


def _strip_accents(text: str) -> str:
    # Only Latin letters carry accents worth removing; decomposing Indic text
    # would split its precomposed letters, so it is left to NFC.
    out = []
    for ch in text:
        if ch.isascii() or not ch.isalpha() or not ("À" <= ch <= "ɏ"):
            out.append(ch)
        else:
            out.append(unicodedata.normalize("NFKD", ch)[0])
    return "".join(out)


def normalise(text: str) -> str:
    """Fold a query (or a vocabulary form) to its spelling-insensitive key.

    The result is lowercase, single-spaced, punctuation-free, with digits in
    ASCII whatever script they were typed in.
    """
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text).translate(_DIGITS)
    text = _strip_accents(text).lower().translate(_INDIC_FOLD)
    text = _words_only(text)
    words = [_fold_latin_word(w) if w.isascii() else w for w in _SPACES.split(text) if w]
    return " ".join(words)


def light_normalise(text: str) -> str:
    """Case, punctuation and digits folded; spelling left as written."""
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text).translate(_DIGITS).lower()
    return " ".join(_words_only(text).split())


def _raw_words(text: str) -> dict[int, str]:
    """Each word of ``normalise(text)`` keyed by its offset, as typed.

    Folding works word by word, so the n-th folded word is the n-th typed one;
    the fuzzy pass compares typed words because folding can shorten a typo
    below what edit distance can recover ("wheet" folds to "vhit").
    """
    typed = light_normalise(_strip_accents(text)).split(" ")
    words: dict[int, str] = {}
    position = 0
    for typed_word in typed:
        folded = _fold_latin_word(typed_word.translate(_INDIC_FOLD)) if typed_word.isascii() \
            else typed_word.translate(_INDIC_FOLD)
        words[position] = typed_word
        position += len(folded) + 1
    return words


# --------------------------------------------------------------------------- #
# Scripts
# --------------------------------------------------------------------------- #
def script_of_char(ch: str) -> str:
    code = ord(ch)
    if 0x0900 <= code <= 0x097F:
        return "deva"
    if 0x0980 <= code <= 0x09FF:
        return "beng"
    if 0x0B80 <= code <= 0x0BFF:
        return "taml"
    if ch.isascii() and ch.isalpha():
        return "latin"
    return "other"


def script_of_form(form: str) -> str:
    for ch in form:
        script = script_of_char(ch)
        if script != "other":
            return script
    return "other"


# Final vowel signs, which Indic case endings replace rather than follow.
_FINAL_SIGNS = {
    "deva": "ािुृेैोौ्",
    "beng": "ািুৃেৈোৌ্",
    "taml": "ாிீுூெேைொோௌ்",
}

# Endings a short Indic form may take and still be read as that word, already
# folded. Longer forms accept any continuation; three letters are not enough to
# tell तूर (pigeon pea) from the start of तुरंत (immediately).
_SHORT_SUFFIXES = {
    "deva": ("क", "के", "का", "कि", "को", "से", "मे", "म", "ने", "ला", "चा", "चि", "चे",
             "च्या", "ात", "ाचा", "ाचि", "ाचे", "ाला", "ाना", "िचा", "िचि", "िचे", "िला",
             "मध्ये", "मधे", "मधिल", "हुन", "कडे", "े", "ो"),
    # After a vowel the endings take a glide: লাউ -> লাউয়ের, লাউয়ে.
    "beng": ("র", "ের", "এর", "ে", "তে", "কে", "য", "টা", "টি", "ও", "যের", "যে", "য়ের",
             "য়ে"),
    # Tamil inserts a glide after a final vowel: கயா -> கயாவில், மதுரை -> மதுரையில்.
    "taml": ("ை", "ின்", "ில்", "க்கு", "ுக்கு", "லை", "லின்", "லுக்கு", "ும்", "வில்",
             "வின்", "வுக்கு", "வை", "யில்", "யின்", "யை"),
}


# Folded spellings ("chi" folds to "ci"); "-ace" is left out because English
# words end that way.
_LATIN_GENITIVE = ("aci", "aca", "ci", "ca", "ce")


# Case endings in general, for preferring the reading that leaves a real one.
_ALL_SUFFIXES = {
    "deva": _SHORT_SUFFIXES["deva"] + ("मध्ये", "मधे", "ला", "त", "चा", "चि", "चे", "च्या",
                                      "ने", "हुन", "कडे", "क", "मे", "से", "के", "का", "कि"),
    "beng": _SHORT_SUFFIXES["beng"] + ("তে", "এ", "য", "র", "ের", "কে"),
    "taml": _SHORT_SUFFIXES["taml"],
}


# --------------------------------------------------------------------------- #
# Matching
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Entry:
    key: str             # folded form
    value: object        # what a match resolves to
    script: str
    continuation: bool   # the key is a stem: it must be followed by an ending
    surface: str         # the vocabulary form it came from, for explanations


@dataclass(frozen=True)
class Match:
    start: int
    end: int
    value: object
    entry: Entry
    fuzzy: bool = False

    @property
    def length(self) -> int:
        return self.end - self.start

    def fit(self, text: str) -> int:
        """0 if the form fills its word, 1 if the rest is a known case ending, else 2.

        Folding can make two readings of one word: वाशीमध्ये is Vashi + मध्ये
        ("in Vashi"), but its folded form also begins with Washim. The reading
        that leaves a real ending wins.
        """
        rest = text[self.start + len(self.entry.key):self.end]
        if not rest:
            return 0
        return 1 if rest in _ALL_SUFFIXES.get(self.entry.script, ()) else 2


def _indic_variants(key: str, script: str, hindi_oblique: bool) -> list[tuple[str, bool]]:
    """The citation form plus the oblique stems that inflection produces."""
    variants = [(key, False)]
    # Tamil keeps a final vowel before a case ending and adds a glide
    # (மதுரை -> மதுரையில், கயா -> கயாவில்); only a final -u is dropped
    # (பருப்பு -> பருப்பில்). Dropping -ai made நெல்லை (Tirunelveli) match
    # நெல்லுக்கு, "for paddy".
    elidable = "ு்" if script == "taml" else _FINAL_SIGNS.get(script, "")
    if len(key) >= 4 and key[-1] in elidable:
        stem = key[:-1]
        if stem[-1] not in _FINAL_SIGNS.get(script, "") and len(stem) >= 3:
            variants.append((stem, True))
    if script == "deva" and key.endswith("ा") and len(key) >= 3:
        # Marathi oblique -ा -> -्या (मका -> मक्याचा, सातारा -> साताऱ्यात).
        variants.append((key[:-1] + "्य", True))
        if hindi_oblique:
            # Hindi oblique -ा -> -े (चना -> चने, मक्का -> मक्के). Not applied to
            # place names, where it would turn गया (Gaya) into the verb गये.
            variants.append((key[:-1] + "े", False))
    if script == "taml":
        # Tamil doubles a final stop before a case ending: சேலம் -> சேலத்தில்,
        # ஈரோடு -> ஈரோட்டில்.
        if key.endswith("ம்"):
            variants.append((key[:-2] + "த்த", True))
        elif key.endswith("டு") or key.endswith("று"):
            stop = key[-2]
            variants.append((key[:-2] + stop + "்" + stop, True))
    return variants


class Matcher:
    """Finds vocabulary forms in folded text, with word boundaries enforced.

    Built once from ``(surface form, value)`` pairs; ``find`` returns every
    match and ``best`` resolves overlaps so the longest form wins ("पत्ता गोभी"
    over "गोभी", "Bihar Sharif" over "Bihar").
    """

    def __init__(
        self,
        pairs: Iterable[tuple[str, object]],
        fuzzy: bool = True,
        hindi_oblique: bool = True,
        fuzzy_min_length: int = 5,
    ):
        self._index: dict[str, list[Entry]] = defaultdict(list)
        self._latin_by_length: dict[int, list[Entry]] = defaultdict(list)
        self.fuzzy = fuzzy
        self.fuzzy_min_length = fuzzy_min_length
        seen: set[tuple[str, object, bool]] = set()
        for surface, value in pairs:
            key = normalise(surface)
            if not key:
                continue
            script = script_of_form(key)
            variants = (
                _indic_variants(key, script, hindi_oblique)
                if script in _FINAL_SIGNS else [(key, False)]
            )
            for variant, continuation in variants:
                marker = (variant, value, continuation)
                if marker in seen:
                    continue
                seen.add(marker)
                entry = Entry(variant, value, script, continuation, surface)
                self._index[variant[:2]].append(entry)
                if script == "latin" and " " not in surface and not continuation:
                    typed = surface.lower()
                    if len(typed) >= fuzzy_min_length and typed.isalpha():
                        self._latin_by_length[len(typed)].append(
                            Entry(typed, value, script, False, surface)
                        )

    # ------------------------------------------------------------------ #
    def _right_ok(self, text: str, end: int, entry: Entry) -> bool:
        if end >= len(text) or text[end] == " ":
            return not entry.continuation
        nxt = text[end]
        if entry.script == "latin":
            rest = text[end:].split(" ", 1)[0]
            # English plurals (onions, tomatoes) and, on a name long enough not
            # to be a coincidence, the romanised Marathi genitive: "mungachi"
            # (of moong), "kandyacha".
            return rest in ("s", "es") or (len(entry.key) >= 4 and rest in _LATIN_GENITIVE)
        if script_of_char(nxt) != entry.script and not nxt.isalpha():
            return not entry.continuation
        if entry.continuation or len(entry.key) >= 4:
            return True
        rest = text[end:].split(" ", 1)[0]
        return rest in _SHORT_SUFFIXES.get(entry.script, ())

    def find(self, text: str, folded: bool = False, raw: str | None = None) -> list[Match]:
        """Every vocabulary match in ``text`` (folded unless ``folded``).

        ``raw`` is the text as typed, when ``text`` is a folded (possibly
        masked) copy of it; the typo pass needs the typed words.
        """
        norm = text if folded else normalise(text)
        if raw is None and not folded:
            raw = text
        matches: list[Match] = []
        for start in range(len(norm)):
            if start and norm[start - 1] != " ":
                continue
            for entry in self._index.get(norm[start:start + 2], ()):
                if norm.startswith(entry.key, start) and self._right_ok(
                    norm, start + len(entry.key), entry
                ):
                    # The span covers the whole word, fused ending included, so
                    # a later mask removes "नाशिकमध्ये" and not just "नाशिक".
                    end = start + len(entry.key)
                    while end < len(norm) and norm[end] != " ":
                        end += 1
                    matches.append(Match(start, end, entry.value, entry))
        if self.fuzzy and raw is not None:
            matches.extend(self._fuzzy(norm, matches, _raw_words(raw)))
        return matches

    def _fuzzy(self, norm: str, exact: list[Match], typed: dict[int, str]) -> list[Match]:
        covered = [(m.start, m.end) for m in exact]
        found: list[Match] = []
        position = 0
        for folded_word in norm.split(" "):
            start, end = position, position + len(folded_word)
            position = end + 1
            word = typed.get(start, "")
            if not folded_word.strip() or len(word) < self.fuzzy_min_length:
                continue
            if not word.isascii() or not word.isalpha() or word in FUZZY_STOPWORDS:
                continue
            if any(s <= start < e or s < end <= e for s, e in covered):
                continue
            limit = 2 if len(word) >= 9 else 1
            best: tuple[int, Entry] | None = None
            for length in range(len(word) - limit, len(word) + limit + 1):
                for entry in self._latin_by_length.get(length, ()):
                    if entry.key[0] != word[0]:
                        continue
                    distance = edit_distance(word, entry.key, limit)
                    if distance <= limit and (best is None or distance < best[0]):
                        best = (distance, entry)
            if best is not None:
                found.append(Match(start, end, best[1].value, best[1], fuzzy=True))
        return found

    def best(self, text: str, folded: bool = False, raw: str | None = None) -> list[Match]:
        """Non-overlapping matches, longest first, returned in text order."""
        chosen: list[Match] = []
        # Exact before fuzzy, then the widest span; on equal spans the longer
        # vocabulary form wins, so a citation form beats a stem that happened
        # to reach the same word end.
        norm = text if folded else normalise(text)
        for match in sorted(self.find(norm, True, raw if raw is not None else text),
                            key=lambda m: _rank(m, norm)):
            if all(match.end <= c.start or match.start >= c.end for c in chosen):
                chosen.append(match)
        return sorted(chosen, key=lambda m: m.start)


def _rank(match: Match, text: str = "") -> tuple:
    return (match.fuzzy, -match.length, match.fit(text) if text else 0,
            -len(match.entry.key), match.entry.continuation, match.start)


def mask(norm: str, spans: Iterable[tuple[int, int]]) -> str:
    """Blank out spans (keeping offsets) so another matcher cannot reuse them."""
    chars = list(norm)
    for start, end in spans:
        for i in range(start, min(end, len(chars))):
            chars[i] = " "
    return "".join(chars)


def without_spans(text: str, spans: Iterable[tuple[int, int]]) -> str:
    """The words of ``text`` as typed, minus those inside spans of its folded form.

    Used to take the crop and place names out of a question once the parser
    has resolved them, leaving the words that say what is being asked.
    """
    spans = list(spans)
    words = sorted(_raw_words(text).items())
    kept: list[str] = []
    for position, (offset, word) in enumerate(words):
        # A folded word ends one character before the next one starts.
        end = words[position + 1][0] - 1 if position + 1 < len(words) else offset + len(word) + 64
        if any(offset < stop and end > start for start, stop in spans):
            continue
        kept.append(word)
    return " ".join(kept)


def edit_distance(a: str, b: str, limit: int = 2) -> int:
    """Optimal-string-alignment distance (transpositions count once), capped.

    Returns ``limit + 1`` as soon as the distance is known to exceed ``limit``,
    which keeps the fuzzy pass cheap.
    """
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    previous2: list[int] | None = None
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            current[j] = min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + cost)
            if (
                previous2 is not None and i > 1 and j > 1
                and ca == b[j - 2] and a[i - 2] == cb
            ):
                current[j] = min(current[j], previous2[j - 2] + 1)
        if min(current) > limit:
            return limit + 1
        previous2, previous = previous, current
    return previous[-1]


# Ordinary words of farmer queries that sit one typo away from a vocabulary
# entry. The fuzzy pass never "corrects" them.
FUZZY_STOPWORDS = frozenset(w.lower() for w in (
    "price", "prices", "rates", "today", "market", "mandi", "mandis", "where", "which",
    "should", "please", "about", "think", "there", "their", "these", "those", "would",
    "could", "after", "before", "since", "until", "since", "month", "week", "weeks",
    "selling", "buying", "buyer", "buyers", "trader", "traders", "seller", "sellers",
    "trend", "rising", "falling", "going", "store", "storage", "quintal", "quintals",
    "kilos", "tonne", "tonnes", "season", "harvest", "farmer", "farmers", "district",
    "state", "near", "nearby", "contact", "number", "hello", "thanks", "bataiye",
    "bataye", "batao", "kitna", "kitne", "kaise", "kahan", "abhi", "bhaiya", "sahab",
    "wholesale", "retail", "current", "latest", "rate", "cheap", "costly", "expensive",
    "increase", "decrease", "forecast", "advice", "profit", "loss", "salah", "chahiye",
    "milega", "milegi", "bechna", "bechne", "kharid", "kharidna", "kharidne", "vyapari",
    "sales", "sugar", "sell", "selling", "beech", "bhaiya", "rupee", "rupees", "rupaye",
    "paisa", "wheel", "grade", "quality", "local", "arrival", "arrivals", "demand",
    "supply", "export", "import", "mandiyo", "mandiyon", "dukaan", "godown",
    # Words of questions this service declines, one letter from a crop name:
    # "apply for a subsidy" is not a question about apples.
    "apply", "applied", "applies", "reply", "online", "subsidy", "scheme", "schemes",
    "insurance", "tractor", "solar", "credit", "pension",
))

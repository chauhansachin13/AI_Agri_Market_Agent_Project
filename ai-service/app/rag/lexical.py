"""Lexical retrieval: BM25 over passages written in several languages.

Dense vectors rank by overall resemblance, which is the wrong tool for a
short question whose meaning hangs on one word — "eNAM", "weevil", "आढ़त".
BM25 rewards exactly that: a rare word shared by the question and one passage
counts for a great deal, a word every passage has ("mandi", "price") for
almost nothing, and the weights come from the corpus rather than a list.

Each passage is indexed once per language it is written in, plus once for its
keywords, and each of those fields is scored against its own length. A Hindi
question therefore matches the Hindi wording of a card directly, and a card
written in seven languages is not penalised for being seven times as long as
a one-line price record. A passage scores as its best-matching wording plus
its keywords — not the sum over wordings, which would count one Hindi word
three times in a card that also has a Bhojpuri and a Maithili rendering.

Words are compared through the same spelling-insensitive fold the parser uses
(`textnorm.normalise`), so "प्याज़" finds "प्याज" and "pyaaz" finds "pyaz".
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable

from ..nlp.textnorm import normalise

# Function words that say nothing about what a question is about. Content
# words that happen to be common ("price", "mandi") are not listed: their
# document frequency already makes them weightless.
_STOPWORDS = frozenset(normalise(" ".join((
    "a an the is are was were be been am do does did has have had will would can could "
    "should shall may might must of in on at to for from by with about as into and or but "
    "if so than then that this these those it its i me my we our you your he she they them "
    "their what which who whom whose how when where why not no yes please tell give want "
    "need know there here also very much many some any all just now today",
    "है हैं था थे थी हो होता होती होते हूं का की के को से में पर और या कि तो ही भी यह वह ये वे इस उस "
    "इन उन मैं मुझे मेरा मेरी मेरे हम हमारा आप आपका क्या कौन कब कहां कहाँ कैसे क्यों कितना कितने कितनी "
    "एक कुछ सब बहुत अभी आज नहीं मत कर करें करना करूं रहा रही रहे गया गई गए लिए साथ बारे बताओ बताइए "
    "बताएं चाहिए सकता सकती सकते",
    "hai hain tha the thi ho hota hoti ka ki ke ko se me mein par aur ya kya kaun kab kahan "
    "kaise kyu kyun kitna kitne ek kuch sab bahut abhi aaj nahi mat kar kare karu raha rahi "
    "batao bataiye chahiye",
    "आहे आहेत होता होती होते चा ची चे च्या ला ना ने त मध्ये आणि किंवा की तर हा ही हे तो ती ते मी मला "
    "माझा माझी आम्ही तुम्ही काय कोण कधी कुठे कसे कसा कशी का किती एक काही सर्व खूप आता आज नाही नको "
    "करा करावे सांगा पाहिजे",
    "বা আছে ছিল হয় হবে এর এ তে কে থেকে এবং বা যে তো এই সেই আমি আমার আমরা আপনি কী কি কে কখন "
    "কোথায় কীভাবে কেন কত একটা কিছু সব খুব এখন আজ না নয় করুন বলুন চাই",
    "இது அது இந்த அந்த நான் என் நாம் நீங்கள் என்ன யார் எப்போது எங்கே எப்படி ஏன் எவ்வளவு ஒரு சில "
    "எல்லா மிகவும் இப்போது இன்று இல்லை வேண்டும் சொல்லுங்கள் மற்றும் அல்லது",
))).split())

_SUFFIXES = ("ations", "ation", "ings", "ing", "ies", "ed", "es", "s")

# A word found in more than this share of the indexed fields is too common to
# count as evidence that a passage answers a question.
COMMON_SHARE = 0.04


def _stem(word: str) -> str:
    """A light stem for Latin words: prices/pricing -> pric, stored/storage -> stor."""
    if len(word) < 5 or not word.isascii():
        return word
    for suffix in _SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)] + ("y" if suffix == "ies" else "")
            break
    if word.endswith("age") and len(word) >= 6:
        word = word[:-3]
    if word.endswith("e") and len(word) >= 5:
        word = word[:-1]
    return word


def tokenize(text: str) -> list[str]:
    """Content words of a passage or a question, folded and stemmed."""
    return [
        _stem(word) for word in normalise(text).split()
        if word not in _STOPWORDS and (len(word) > 1 or word.isdigit())
    ]


class LexicalIndex:
    """An incremental BM25 index over (document, field) units."""

    def __init__(self, k1: float = 1.2, b: float = 0.6):
        self.k1 = k1
        self.b = b
        self._postings: dict[str, dict[int, int]] = defaultdict(dict)  # term -> unit -> tf
        self._unit_length: list[int] = []
        self._unit_document: list[int] = []
        self._unit_is_keywords: list[bool] = []
        self._total_length = 0

    def add(self, document: int, wordings: Iterable[str], keywords: str = "") -> None:
        """Index one document: each wording of its text, and its keywords."""
        for field, is_keywords in [*((w, False) for w in wordings), (keywords, True)]:
            terms = tokenize(field)
            if not terms:
                continue
            unit = len(self._unit_length)
            self._unit_length.append(len(terms))
            self._unit_document.append(document)
            self._unit_is_keywords.append(is_keywords)
            self._total_length += len(terms)
            for term, count in Counter(terms).items():
                self._postings[term][unit] = count

    def __len__(self) -> int:
        return len(self._unit_length)

    def idf(self, term: str) -> float:
        frequency = len(self._postings.get(term, ()))
        return math.log(1.0 + (len(self) - frequency + 0.5) / (frequency + 0.5))

    def scores(self, query: str) -> dict[int, float]:
        """BM25 score per document: its best-matching wording, plus its keywords."""
        if not self._unit_length:
            return {}
        average = self._total_length / len(self._unit_length)
        units: dict[int, float] = defaultdict(float)
        for term in set(tokenize(query)):
            postings = self._postings.get(term)
            if not postings:
                continue
            idf = self.idf(term)
            for unit, tf in postings.items():
                norm = 1.0 - self.b + self.b * self._unit_length[unit] / average
                units[unit] += idf * tf * (self.k1 + 1.0) / (tf + self.k1 * norm)

        wording: dict[int, float] = defaultdict(float)
        keywords: dict[int, float] = defaultdict(float)
        for unit, score in units.items():
            document = self._unit_document[unit]
            if self._unit_is_keywords[unit]:
                keywords[document] += score
            else:
                wording[document] = max(wording[document], score)
        return {
            document: wording.get(document, 0.0) + keywords.get(document, 0.0)
            for document in {*wording, *keywords}
        }

    def knows(self, term: str) -> bool:
        return term in self._postings

    def informative(self, term: str) -> bool:
        """False for a word so common here that sharing it says nothing.

        "price" and "mandi" are in a large share of the passages; a question
        and a passage having them in common is not evidence that one answers
        the other.
        """
        return len(self._postings.get(term, ())) <= COMMON_SHARE * len(self)

    def coverage(self, query: str) -> dict[int, tuple[float, int]]:
        """document -> (share of the question's weight it accounts for, words matched).

        BM25 scores are unbounded and depend on the corpus, so they cannot be
        compared against a fixed bar. This can: 1.0 means every informative
        word of the question appears in the document, with rare words counting
        for more than common ones. A word the corpus has never seen counts
        against every document — the question is partly about something no
        passage covers.
        """
        terms = {term for term in tokenize(query) if self.informative(term)}
        weights = {term: self.idf(term) for term in terms}
        total = sum(weights.values())
        if not total:
            return {}
        matched: dict[int, set[str]] = defaultdict(set)
        for term in terms:
            for unit in self._postings.get(term, ()):
                matched[self._unit_document[unit]].add(term)
        return {
            document: (sum(weights[term] for term in found) / total, len(found))
            for document, found in matched.items()
        }

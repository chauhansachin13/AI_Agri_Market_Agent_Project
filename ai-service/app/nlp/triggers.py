"""Weighted trigger phrases, matched the same way wherever they are used.

Intent classification and topic detection both work from a vocabulary of
phrases with weights, across seven languages. The matching rules are the same
for both, so they live here once:

* phrases are compared spelling-insensitively (`textnorm.normalise`) and only
  at the start of a word;
* a short phrase must be a whole word — "msp" inside a longer word, or बढ़ि
  (Maithili "rising") at the start of बढ़िया ("fine"), is not a match;
* the longest phrase claims its span first, so the shorter phrases inside it
  are not counted again.
"""

from __future__ import annotations

from dataclasses import dataclass

from .textnorm import normalise


@dataclass(frozen=True)
class Trigger:
    key: str          # the phrase, folded
    label: str        # the intent or topic it is evidence for
    weight: int
    whole_word: bool


def compile_triggers(
    vocabulary: dict[str, dict[str, int]], latin_whole_word: bool = False
) -> tuple[Trigger, ...]:
    """Fold a ``{label: {phrase: weight}}`` vocabulary into matchable triggers.

    A phrase longer than three letters may be followed by more letters, which
    is what lets "badh" count in "badhega" and भंडारण in भंडारणासाठी. With
    ``latin_whole_word`` a Latin phrase must end at a word boundary instead:
    folding makes "ghun" (weevil) the first three letters of "Guntur".
    """
    combined: dict[tuple[str, str], tuple[int, str]] = {}
    for label, phrases in vocabulary.items():
        for phrase, weight in phrases.items():
            combined[(normalise(phrase), label)] = (weight, phrase)

    triggers = []
    for (key, label), (weight, phrase) in combined.items():
        if not key:
            continue
        # Latin phrases are judged as written, because folding shortens "badh"
        # to "bad" and "badha" must still count; Indic ones by their folded key.
        length = len(phrase) if phrase.isascii() else len(key)
        whole = length <= 3 or (latin_whole_word and phrase.isascii())
        triggers.append(Trigger(key, label, weight, whole_word=whole))
    # Longest first, so a phrase claims its span before the words inside it.
    return tuple(sorted(triggers, key=lambda t: -len(t.key)))


def match_triggers(text: str, triggers: tuple[Trigger, ...]) -> list[tuple[int, int, Trigger]]:
    """Every trigger found in ``text``, as (start, end, trigger) over " " + folded + " "."""
    padded = f" {normalise(text)} "
    taken: list[tuple[int, int]] = []
    found: list[tuple[int, int, Trigger]] = []
    for trigger in triggers:
        start = padded.find(" " + trigger.key)
        while start != -1:
            begin, end = start + 1, start + 1 + len(trigger.key)
            whole = padded[end] == " "
            if (whole or not trigger.whole_word) and all(
                end <= s or begin >= e for s, e in taken
            ):
                taken.append((begin, end))
                found.append((begin, end, trigger))
            start = padded.find(" " + trigger.key, start + 1)
    return found

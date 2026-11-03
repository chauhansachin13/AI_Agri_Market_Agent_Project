"""Matchers over the crop and place vocabularies, each built once on first use."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from . import crops, gazetteer
from .textnorm import Matcher


@dataclass(frozen=True)
class PlaceRef:
    """What a place form resolves to: a state, or a district within one."""

    state: str
    district: str | None = None


# Forms that would otherwise be matched for a place but must not be: "mandi"
# is the word for market in every language here, so Himachal's Mandi district
# is only recognised as "Mandi district" / "मंडी जिला".
_UNMATCHED_PLACE_FORMS = frozenset({"Mandi"})


@lru_cache(maxsize=1)
def crop_matcher() -> Matcher:
    pairs = [
        (form, crop.commodity) for crop in crops.CROPS for form in crop.surface_forms()
    ]
    return Matcher(pairs, fuzzy=True, hindi_oblique=True)


def place_pairs() -> list[tuple[str, PlaceRef]]:
    """Every place surface form with what it refers to, citation forms first."""
    pairs: list[tuple[str, PlaceRef]] = []
    for state, forms in gazetteer.STATES.items():
        ref = PlaceRef(state)
        pairs.extend((form, ref) for form in (state, *forms))
    for state, rows in gazetteer.DISTRICTS.items():
        for row in rows:
            name = row[0]
            ref = PlaceRef(state, name)
            forms = [name, row[3], gazetteer.BENGALI.get(name), gazetteer.TAMIL.get(name),
                     *row[4:]]
            pairs.extend(
                (form, ref) for form in forms if form and form not in _UNMATCHED_PLACE_FORMS
            )
    return pairs


@lru_cache(maxsize=1)
def place_matcher() -> Matcher:
    # Place names are not declined like nouns in Hindi (no गया -> गये), and
    # their typo pass needs longer words: "sagar" is one letter from "sugar".
    return Matcher(place_pairs(), fuzzy=True, hindi_oblique=False, fuzzy_min_length=6)

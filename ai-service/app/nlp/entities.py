"""Stage 3: crop, quantity and variety extraction (§4.1.3).

Crops are matched against the commodity table (`crops`) with spelling-tolerant
keys (`textnorm`). Place names are found first and blanked out, so a crop word
that happens to begin a place name — পাট (jute) in পাটনা (Patna), நெல் (paddy)
in நெல்லை (Tirunelveli) — is never read as a crop.
"""

from __future__ import annotations

import re

from .lexicon import CROP_HINDI_LABEL, UNIT_SYNONYMS, UNIT_TO_QUINTAL
from .textnorm import Match, mask, normalise
from .vocab import crop_matcher

# Units are written in every supported script, so the pattern must accept
# Devanagari, Bengali and Tamil letters as well as Latin.
_QUANTITY_PATTERN = re.compile(
    r"(?P<value>\d+(?:[.,]\d+)?)\s*(?P<unit>[A-Za-zऀ-ॿঀ-৿஀-௿]+)",
    re.UNICODE,
)

_UNIT_FORMS: dict[str, str] = {
    form: unit for unit, forms in UNIT_SYNONYMS.items() for form in forms
}


def crop_matches(text: str) -> list[Match]:
    """Every crop mention, in order of appearance, place names excluded."""
    from .location import place_spans  # deferred: location also reads crops

    norm = normalise(text)
    return crop_matcher().best(mask(norm, place_spans(norm, raw=text)), folded=True, raw=text)


def extract_crop(text: str) -> tuple[str | None, str | None]:
    """Return ``(agmarknet_commodity, hindi_label)`` for the first crop named."""
    matches = crop_matches(text)
    if not matches:
        return None, None
    commodity = str(matches[0].value)
    return commodity, CROP_HINDI_LABEL.get(commodity)


def extract_all_crops(text: str) -> list[str]:
    """Every distinct crop mentioned, in order of appearance."""
    found: list[str] = []
    for match in crop_matches(text):
        if match.value not in found:
            found.append(str(match.value))
    return found


def extract_quantity(text: str) -> tuple[float | None, str | None]:
    """Extract a numeric quantity with a normalised agricultural unit."""
    for match in _QUANTITY_PATTERN.finditer(text.lower()):
        unit_token = match.group("unit")
        unit = _UNIT_FORMS.get(unit_token)
        if unit is None:
            continue
        raw = match.group("value").replace(",", ".")
        try:
            value = float(raw)
        except ValueError:
            continue
        return value, unit
    return None, None


def to_quintals(value: float, unit: str) -> float:
    """Convert a quantity to quintals, the unit Agmarknet prices are quoted in."""
    return round(value * UNIT_TO_QUINTAL.get(unit, 1.0), 4)

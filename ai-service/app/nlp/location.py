"""Stage 4: location normalisation (§4.3).

The resolution hierarchy from the report is applied strictly in order:

    explicit text extraction -> pincode mapping -> IP geolocation -> GPS

Each strategy reports the confidence it earned, so downstream agents can tell
a district named outright by the farmer from one inferred off an IP block.

Text extraction reads the all-India gazetteer (`gazetteer`) in every script,
with spelling-tolerant keys, inflected forms (नाशिकमध्ये, কলকাতায়, சேலத்தில்),
renamed places and market towns. Names that are also ordinary words — गया is
the district and the past tense of "go" — only count when a place context
supports them, so "टमाटर सस्ता क्यों हो गया" is not a question about Gaya.
"""

from __future__ import annotations

import ipaddress
import math
import re
from dataclasses import dataclass
from functools import lru_cache

from ..config import get_settings
from ..schemas import GeoPoint, LocationContext
from . import gazetteer
from .lexicon import (
    DISTRICT_CENTROIDS,
    PINCODE_EXACT,
    PINCODE_PREFIXES,
    STATE_DISTRICTS,
    pincode_state,
)
from .textnorm import Match, mask, normalise
from .vocab import PlaceRef, crop_matcher, place_matcher

_PINCODE_PATTERN = re.compile(r"(?<!\d)([1-9]\d{5})(?!\d)")
_EARTH_RADIUS_KM = 6371.0

_STATE_CODE_PATTERN = re.compile(
    r"(?<![A-Za-z&.])("
    + "|".join(re.escape(code) for code in sorted(gazetteer.STATE_CODES, key=len, reverse=True))
    + r")(?![A-Za-z&])"
)

# What may surround an ambiguous name for it to be read as a place.
_AFTER_CONTEXT = frozenset(normalise(w) for w in (
    "में", "मे", "मंडी", "मण्डी", "जिला", "जिले", "जिल्हा", "जिल्ह्यात", "मध्ये", "से", "शहर",
    "बाजार", "के", "पास", "mein", "me", "mandi", "district", "jila", "jile", "city",
    "market", "se", "ke", "town", "apmc", "yard",
))
# "cabbage price Hassan", "dhaniya ka bhav kota": a place named right after a
# price word, the usual shape of a terse query.
_BEFORE_CONTEXT = frozenset(normalise(w) for w in (
    "in", "at", "near", "from", "around", "to", "price", "prices", "rate", "rates", "bhav",
    "mandi", "market",
))
# A verb right before the name makes it a verb form: हो गया, चला गया, badh gaya.
_VERB_BEFORE = frozenset(normalise(w) for w in (
    "हो", "चला", "चल", "आ", "बढ़", "घट", "गिर", "रह", "ले", "दे", "कर", "बिक", "मिल",
    "निकल", "पहुंच", "सो", "भाग", "उतर", "चढ़", "लुढ़क", "टूट", "ho", "chala", "aa", "badh",
    "ghat", "gir", "reh", "rah", "le", "de", "kar", "bik", "mil", "nikal",
))


@dataclass(frozen=True)
class PlaceHit:
    start: int
    end: int
    refs: tuple[PlaceRef, ...]   # several when a name exists in two states
    fuzzy: bool

    @property
    def districts(self) -> tuple[PlaceRef, ...]:
        return tuple(ref for ref in self.refs if ref.district)


def _has_place_context(norm: str, match: Match, states_named: set[str]) -> bool:
    word = norm[match.start:match.end]
    citation = normalise(match.entry.surface)
    if match.entry.script != "latin" and len(word) > len(citation):
        return True  # a case ending is fused on: সাগরে, गयाला
    before = norm[:match.start].split()
    after = norm[match.end:].split()
    if before and before[-1] in _VERB_BEFORE:
        return False
    if after and after[0] in _AFTER_CONTEXT:
        return True
    if before and before[-1] in _BEFORE_CONTEXT:
        return True
    return isinstance(match.value, PlaceRef) and match.value.state in states_named


def place_hits(norm: str, raw: str | None = None) -> list[PlaceHit]:
    """Place mentions in folded text, overlaps resolved, in text order.

    ``raw`` is the text as typed, which the typo pass needs.
    """
    # A crop name may contain a place name — शिमला मिर्च is capsicum, மைசூர்
    # பருப்பு is lentil — so multi-word crop names are blanked out first.
    crop_phrases = [
        (m.start, m.end) for m in crop_matcher().find(norm, folded=True) if " " in m.entry.key
    ]
    text = mask(norm, crop_phrases)
    matches = place_matcher().find(text, folded=True, raw=raw)

    # A word that is exactly a crop's name is that crop, whatever place it
    # resembles: "kathal" is jackfruit, not Kaithal; "karela" is bitter gourd,
    # not Kerala; बासमती is not an inflected बांसी. Only a place written out
    # exactly keeps such a word.
    def _whole_word(start: int, end: int) -> bool:
        return (start == 0 or text[start - 1] == " ") and (end == len(text) or text[end] == " ")

    # Whole words only: நெல் (paddy) is also the start of நெல்லையில் ("in Nellai").
    exact_crops = [
        (m.start, m.end) for m in crop_matcher().find(text, folded=True)
        if not m.fuzzy and _whole_word(m.start, m.end)
        and text[m.start:m.end] == normalise(m.entry.surface)
    ]
    if exact_crops:
        matches = [
            m for m in matches
            if not any(m.start < end and start < m.end for start, end in exact_crops)
            or (not m.fuzzy and text[m.start:m.end] == normalise(m.entry.surface))
        ]

    # Within one inflected word, the reading that explains more of it wins:
    # भिंडीला is भिंडी (okra) + ला, not भिंड (Bhind) + िला; हरदिक is the
    # Maithili हरदि (turmeric) + क, not हरदा. A place that explains more —
    # நெல்லையில் is நெல்லை (Nellai), not நெல் (paddy) — keeps the word.
    crop_readings = [m for m in crop_matcher().find(text, folded=True) if not m.fuzzy]

    def _crop_explains_more(place) -> bool:
        return any(
            c.start == place.start and c.end == place.end
            and (c.fit(text), -len(c.entry.key)) < (place.fit(text), -len(place.entry.key))
            for c in crop_readings
        )

    matches = [m for m in matches if not _crop_explains_more(m)]

    states_named = {
        m.value.state for m in matches
        if isinstance(m.value, PlaceRef) and m.value.district is None
        and m.entry.surface not in gazetteer.AMBIGUOUS
    }
    accepted = [
        m for m in matches
        if m.entry.surface not in gazetteer.AMBIGUOUS
        or _has_place_context(text, m, states_named)
    ]

    groups: dict[tuple[int, int, bool], list[Match]] = {}
    for m in accepted:
        groups.setdefault((m.start, m.end, m.fuzzy), []).append(m)

    chosen: list[PlaceHit] = []
    for (start, end, fuzzy), members in sorted(
        groups.items(),
        key=lambda item: (item[0][2], -(item[0][1] - item[0][0]),
                          min(m.fit(text) for m in item[1]),
                          -max(len(m.entry.key) for m in item[1]), item[0][0]),
    ):
        # Within one span, keep only the readings that fit the word best.
        best_fit = min(m.fit(text) for m in members)
        members = [m for m in members if m.fit(text) == best_fit]
        if any(not (end <= c.start or start >= c.end) for c in chosen):
            continue
        refs: list[PlaceRef] = []
        for m in members:
            if m.value not in refs:
                refs.append(m.value)  # type: ignore[arg-type]
        chosen.append(PlaceHit(start, end, tuple(refs), fuzzy))
    return sorted(chosen, key=lambda hit: hit.start)


def place_spans(norm: str, raw: str | None = None) -> list[tuple[int, int]]:
    """Character spans of place mentions, for other extractors to ignore."""
    return [(hit.start, hit.end) for hit in place_hits(norm, raw)]


# Where a name belongs to districts in two states, the language of the
# question is the best tie-break left: a Marathi speaker's औरंगाबाद is
# Chhatrapati Sambhajinagar, not the Bihar district that keeps the name.
LANGUAGE_HOME_STATES: dict[str, tuple[str, ...]] = {
    "mr": ("Maharashtra", "Goa"),
    "bn": ("West Bengal", "Tripura", "Assam"),
    "ta": ("Tamil Nadu", "Puducherry"),
    "bho": ("Bihar", "Uttar Pradesh", "Jharkhand"),
    "mai": ("Bihar", "Jharkhand"),
}


def _pick_district(
    hits: list[PlaceHit], states_named: set[str], language: str | None = None,
) -> tuple[PlaceRef, bool] | None:
    candidates = [(hit, ref) for hit in hits for ref in hit.districts]
    if not candidates:
        return None
    for hit, ref in candidates:
        if ref.state in states_named:
            return ref, hit.fuzzy
    home = LANGUAGE_HOME_STATES.get(language or "", ())
    for hit, ref in candidates:
        if len(hit.districts) > 1 and ref.state in home:
            return ref, hit.fuzzy
    hit = candidates[0][0]
    preferred = gazetteer.PREFERRED_STATE.get(hit.districts[0].district or "")
    for ref in hit.districts:
        if ref.state == preferred:
            return ref, hit.fuzzy
    return hit.districts[0], hit.fuzzy


def from_text(text: str, language: str | None = None) -> LocationContext | None:
    """Extract a state and/or district named directly in the query."""
    norm = normalise(text)
    hits = place_hits(norm, raw=text)
    coded = [gazetteer.STATE_CODES[code] for code in _STATE_CODE_PATTERN.findall(text)]
    named_states = [ref.state for hit in hits for ref in hit.refs if ref.district is None]
    states_named = set(named_states) | set(coded)

    # Districts before states: a district pins the location more tightly.
    picked = _pick_district(hits, states_named, language)
    if picked is not None:
        ref, fuzzy = picked
        return LocationContext(
            state=ref.state, district=ref.district, resolved_by="text",
            confidence=0.8 if fuzzy else 0.95,
        )

    for state in [*named_states, *coded]:
        return LocationContext(state=state, resolved_by="text", confidence=0.85)
    return None


def from_pincode(pincode: str | None) -> LocationContext | None:
    """Map a six-digit pincode onto its postal region."""
    if not pincode:
        return None
    match = _PINCODE_PATTERN.search(normalise(str(pincode)))
    if not match:
        return None
    code = match.group(1)
    # The exact code first: a few sit in a region shared by two districts.
    region = PINCODE_EXACT.get(code) or PINCODE_PREFIXES.get(code[:3])
    if region is not None:
        state, district = region
        return LocationContext(
            state=state, district=district, pincode=code, resolved_by="pincode", confidence=0.9
        )
    state = pincode_state(code)
    if state is not None:
        return LocationContext(state=state, pincode=code, resolved_by="pincode", confidence=0.6)
    return LocationContext(pincode=code, resolved_by="pincode", confidence=0.3)


def pincode_in_text(text: str) -> str | None:
    match = _PINCODE_PATTERN.search(normalise(text))
    return match.group(1) if match else None


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Great-circle distance in kilometres between two lat/lon pairs."""
    lat1, lon1 = math.radians(a[0]), math.radians(a[1])
    lat2, lon2 = math.radians(b[0]), math.radians(b[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * _EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def from_coordinates(point: GeoPoint | None, max_km: float = 250.0) -> LocationContext | None:
    """Snap GPS coordinates to the nearest known district centroid."""
    if point is None:
        return None

    origin = (point.latitude, point.longitude)
    nearest: tuple[float, tuple[str, str]] | None = None
    for key, centroid in DISTRICT_CENTROIDS.items():
        distance = haversine_km(origin, centroid)
        if nearest is None or distance < nearest[0]:
            nearest = (distance, key)

    if nearest is None or nearest[0] > max_km:
        return None

    distance, (state, district) = nearest
    # Confidence decays linearly with distance from the centroid.
    confidence = round(max(0.4, 1.0 - distance / max_km), 3)
    return LocationContext(
        state=state, district=district, resolved_by="gps", confidence=confidence
    )


def from_ip(ip_address: str | None) -> LocationContext | None:
    """Coarse IP-based geolocation, only where the deployment opts in.

    A lookup sends the farmer's IP address to a third-party service, and the
    free one rate-limits (HTTP 429), so it is off unless ``IP_GEOLOCATION=1``,
    never tried offline, and never tried for an address no service can place:
    loopback (including IPv6 ``::1``), private, link-local and carrier-grade
    NAT ranges. Reporting a low confidence is more useful than a slow guess.
    """
    if not ip_address:
        return None
    settings = get_settings()
    if settings.offline_mode or not settings.ip_geolocation:
        return None
    try:
        address = ipaddress.ip_address(ip_address.split("%", 1)[0])
    except ValueError:
        return None
    mapped = getattr(address, "ipv4_mapped", None)  # "::ffff:203.0.113.9"
    if mapped is not None:
        address = mapped
    if not address.is_global:
        return None
    found = _lookup_ip(str(address))
    return found.model_copy() if found is not None else None


@lru_cache(maxsize=512)
def _lookup_ip(ip_address: str) -> LocationContext | None:
    """One lookup per address per process: a question is resolved twice."""
    try:  # pragma: no cover - optional network dependency
        import httpx

        response = httpx.get(f"https://ipapi.co/{ip_address}/json/", timeout=3.0)
        payload = response.json()
        state = payload.get("region")
        district = payload.get("city")
        if state in STATE_DISTRICTS:
            valid = district if district in STATE_DISTRICTS[state] else None
            return LocationContext(
                state=state, district=valid, resolved_by="ip", confidence=0.6
            )
    except Exception:
        return None
    return None


def from_home(state: str | None, district: str | None) -> LocationContext | None:
    """The farmer's home place as the client sent it, checked against the lexicon.

    A state we do not know is ignored, and so is a district outside its state.
    """
    if state not in STATE_DISTRICTS:
        return None
    if district not in STATE_DISTRICTS[state]:
        district = None
    return LocationContext(state=state, district=district, resolved_by="home", confidence=0.5)


def resolve(
    text: str,
    pincode: str | None = None,
    ip_address: str | None = None,
    coordinates: GeoPoint | None = None,
    language: str | None = None,
    home: tuple[str | None, str | None] | None = None,
) -> LocationContext:
    """Apply the full resolution hierarchy and return the best context found.

    The farmer's home place (`home`, a state and district) comes last: it
    answers "tomato price?" with their own district, never overrides a place
    the question, a pincode, GPS or the IP address gave.
    """
    explicit = from_text(text, language)
    if explicit is not None and explicit.district:
        return explicit

    by_pincode = from_pincode(pincode or pincode_in_text(text))
    if by_pincode is not None and by_pincode.district:
        return by_pincode

    by_gps = from_coordinates(coordinates)
    if by_gps is not None:
        return by_gps

    by_ip = from_ip(ip_address)
    if by_ip is not None:
        return by_ip

    # A state without a district still narrows the mandi search usefully.
    for candidate in (explicit, by_pincode):
        if candidate is not None:
            return candidate

    by_home = from_home(*home) if home else None
    if by_home is not None:
        return by_home

    return LocationContext(resolved_by="unresolved", confidence=0.0)


def nearest_districts(state: str, district: str, limit: int = 4) -> list[tuple[str, str]]:
    """Districts closest to the given one, for cross-mandi price comparison.

    Returns ``(state, district)`` pairs rather than bare names: the nearest
    district to Indore may well sit in another state, and a caller that kept
    only the name would go on to query it under the original state.
    """
    origin = DISTRICT_CENTROIDS.get((state, district))
    if origin is None:
        return [(state, d) for d in STATE_DISTRICTS.get(state, []) if d != district][:limit]

    ranked = sorted(
        (
            (haversine_km(origin, centroid), key)
            for key, centroid in DISTRICT_CENTROIDS.items()
            if key != (state, district)
        ),
        key=lambda pair: pair[0],
    )
    return [key for _, key in ranked[:limit]]


__all__ = [
    "from_text", "from_pincode", "from_coordinates", "from_ip", "from_home", "resolve",
    "pincode_in_text",
    "haversine_km", "nearest_districts", "place_hits", "place_spans", "PlaceHit",
]

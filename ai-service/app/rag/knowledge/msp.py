"""Minimum Support Prices, as announced by the Government of India.

Every figure here was checked against the Cabinet (CCEA) announcement for its
season — the decision date is recorded beside it — and each row names the
marketing season it belongs to. An answer therefore never says "the MSP of
wheat is X": it says "for the 2026-27 rabi marketing season it is X", which
stays true after the next revision.

Updating is one row per crop per year, when the Cabinet announces:

* kharif crops — around June, for the season that starts on 1 October;
* rabi crops   — around October, for the season that starts on 1 April;
* raw jute     — around February;  copra — around December;
* sugarcane FRP — around May, for the sugar season that starts on 1 October.

When the newest row's season has ended and nothing newer was added, answers
say the figure may be out of date rather than present it as current.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class SupportPrice:
    season: str                 # "2026-27", as the announcement names it
    value: float                # rupees per quintal
    starts: date                # first and last day of that marketing season
    ends: date
    grade_value: float | None = None   # the second grade, where one is announced


@dataclass(frozen=True)
class Msp:
    commodity: str
    kind: str                   # "kharif" | "rabi" | "season" | "frp"
    prices: tuple[SupportPrice, ...]   # oldest first
    source: str
    grade: str | None = None    # `phrases.GRADES` code of the second grade

    def current(self, today: date) -> SupportPrice:
        """The price in force today, else the nearest one announced."""
        for price in self.prices:
            if price.starts <= today <= price.ends:
                return price
        upcoming = [p for p in self.prices if p.starts > today]
        return upcoming[0] if upcoming else self.prices[-1]

    def upcoming(self, today: date) -> SupportPrice | None:
        """A price already announced for the season after the current one."""
        current = self.current(today)
        later = [p for p in self.prices if p.starts > current.starts]
        return later[0] if later else None

    def stale(self, today: date) -> bool:
        return today > self.prices[-1].ends


def _kharif(value: float, grade_value: float | None = None) -> tuple[SupportPrice, ...]:
    return (SupportPrice("2026-27", value, date(2026, 10, 1), date(2027, 9, 30), grade_value),)


def _rabi(value_2026: float, value_2027: float) -> tuple[SupportPrice, ...]:
    return (
        SupportPrice("2026-27", value_2026, date(2026, 4, 1), date(2027, 3, 31)),
        SupportPrice("2027-28", value_2027, date(2027, 4, 1), date(2028, 3, 31)),
    )


KHARIF_SOURCE = "Government of India, Cabinet (CCEA) decision of 13 May 2026"
RABI_SOURCE = (
    "Government of India, Cabinet (CCEA) decisions of 1 October 2025 and 30 September 2026"
)

MSP_TABLE: tuple[Msp, ...] = (
    # --- kharif marketing season 2026-27 (1 October 2026 to 30 September 2027)
    Msp("Paddy(Dhan)(Common)", "kharif", _kharif(2441, 2461), KHARIF_SOURCE, grade="grade_a"),
    Msp("Jowar(Sorghum)", "kharif", _kharif(4023, 4073), KHARIF_SOURCE, grade="maldandi"),
    Msp("Bajra(Pearl Millet/Cumbu)", "kharif", _kharif(2900), KHARIF_SOURCE),
    Msp("Ragi (Finger Millet)", "kharif", _kharif(5205), KHARIF_SOURCE),
    Msp("Maize", "kharif", _kharif(2410), KHARIF_SOURCE),
    Msp("Arhar (Tur/Red Gram)(Whole)", "kharif", _kharif(8450), KHARIF_SOURCE),
    Msp("Green Gram (Moong)(Whole)", "kharif", _kharif(8780), KHARIF_SOURCE),
    Msp("Black Gram (Urd Beans)(Whole)", "kharif", _kharif(8200), KHARIF_SOURCE),
    Msp("Groundnut", "kharif", _kharif(7517), KHARIF_SOURCE),
    Msp("Sunflower", "kharif", _kharif(8343), KHARIF_SOURCE),
    Msp("Soyabean", "kharif", _kharif(5708), KHARIF_SOURCE),
    Msp("Sesamum(Sesame,Gingelly,Til)", "kharif", _kharif(10346), KHARIF_SOURCE),
    Msp("Cotton", "kharif", _kharif(8267, 8667), KHARIF_SOURCE, grade="long_staple"),
    # --- rabi marketing seasons 2026-27 and 2027-28 (each from 1 April)
    Msp("Wheat", "rabi", _rabi(2585, 2610), RABI_SOURCE),
    Msp("Barley (Jau)", "rabi", _rabi(2150, 2286), RABI_SOURCE),
    Msp("Bengal Gram (Gram)(Whole)", "rabi", _rabi(5875, 5958), RABI_SOURCE),
    Msp("Lentil (Masur)(Whole)", "rabi", _rabi(7000, 7390), RABI_SOURCE),
    Msp("Mustard", "rabi", _rabi(6200, 6613), RABI_SOURCE),
    # --- commercial crops
    Msp(
        "Jute", "season",
        (SupportPrice("2026-27", 5925, date(2026, 7, 1), date(2027, 6, 30)),),
        "Government of India, Cabinet (CCEA) decision of 24 February 2026",
    ),
    Msp(
        "Copra", "season",
        (SupportPrice("2026", 12027, date(2026, 1, 1), date(2026, 12, 31), 12500),),
        "Government of India, Cabinet (CCEA) decision of 12 December 2025",
        grade="ball_copra",
    ),
    # Sugarcane has a Fair and Remunerative Price, not an MSP.
    Msp(
        "Sugarcane", "frp",
        (SupportPrice("2026-27", 365, date(2026, 10, 1), date(2027, 9, 30)),),
        "Government of India, Cabinet (CCEA) decision on the 2026-27 sugarcane FRP",
    ),
)

MSP_BY_COMMODITY: dict[str, Msp] = {row.commodity: row for row in MSP_TABLE}

# Asked about one commodity, answered with another's support price: MSP is
# fixed for paddy, and a farmer asking about rice means the same crop.
BASED_ON: dict[str, str] = {"Rice": "Paddy(Dhan)(Common)"}

# Commodities for which this table neither states a figure nor says there is
# none: basmati and kabuli chana are not bought under MSP operations though
# paddy and gram are, and de-husked coconut's support price is derived from
# copra's each year. They get the general explanation of MSP instead.
UNSTATED: frozenset[str] = frozenset({
    "Paddy(Dhan)(Basmati)", "Kabuli Chana(Chickpeas-White)", "Coconut",
    # Two of the 22 MSP crops whose figure this table does not carry yet: they
    # must never be told "there is no MSP".
    "Niger Seed (Ramtil)", "Safflower",
})


def lookup(commodity: str | None) -> Msp | None:
    if not commodity:
        return None
    return MSP_BY_COMMODITY.get(BASED_ON.get(commodity, commodity))


def has_no_msp(commodity: str | None) -> bool:
    """True when it is safe to tell a farmer this crop has no support price."""
    return bool(commodity) and lookup(commodity) is None and commodity not in UNSTATED

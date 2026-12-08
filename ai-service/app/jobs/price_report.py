"""Answer three market questions straight from the price store, in SQL.

    python -m app.jobs.price_report --crop Wheat --state Bihar --district Patna

1. Which mandis in the state paid the most on the latest day?
2. How did the district's price move against its 7, 14 and 30-day averages?
3. How far apart were the state's mandis each day (what choosing well was worth)?
"""

from __future__ import annotations

import argparse
import sys
from datetime import date

from sqlalchemy import text

from ..store import get_engine, prices


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--crop", required=True, help="Agmarknet commodity name, e.g. Wheat")
    parser.add_argument("--state", required=True)
    parser.add_argument("--district", required=True)
    parser.add_argument("--days", type=int, default=30)
    args = parser.parse_args(argv)

    engine = get_engine()
    if engine is None:
        print("DATABASE_URL is not set.", file=sys.stderr)
        return 2
    with engine.connect() as conn:
        latest = conn.execute(
            text("SELECT MAX(arrival_date) FROM mandi_prices "
                 "WHERE commodity = :crop AND state = :state AND quality = 'ok'"),
            {"crop": args.crop, "state": args.state},
        ).scalar()
        if latest is None:
            print(f"No stored prices for {args.crop} in {args.state} yet.")
            return 0
        latest = prices.to_date(latest)

        print(f"Best mandis for {args.crop} in {args.state} on {latest}:")
        for row in prices.best_mandis(conn, args.crop, args.state, latest):
            print(f"  {row['market']:<28} {row['district']:<18} Rs {row['modal_price']:>8.0f}")

        print(f"\n{args.crop} in {args.district}: modal price and moving averages")
        for row in prices.moving_averages(conn, args.crop, args.state, args.district, latest,
                                          days=args.days)[-10:]:
            print(f"  {row['arrival_date']}  Rs {row['modal']:>7.0f}  7-day {row['avg_7']:>7.0f}  "
                  f"14-day {row['avg_14']:>7.0f}  30-day {row['avg_30']:>7.0f}")

        print(f"\nSpread across {args.state}'s mandis")
        for row in prices.spread_by_day(conn, args.crop, args.state, latest, days=args.days)[-7:]:
            gap = row["high"] - row["low"]
            print(f"  {row['arrival_date']}  {row['markets']:>3} mandis  low Rs {row['low']:>7.0f}  "
                  f"high Rs {row['high']:>7.0f}  gap Rs {gap:>6.0f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

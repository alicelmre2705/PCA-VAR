#!/usr/bin/env python3
"""Generate SYNTHETIC limit-order-book and trade files so the notebook runs end to end.

The real study uses proprietary TotalEnergies (TOTF) tick data that cannot be
redistributed (see the README). This script fabricates small, schema-compatible
substitutes so that anyone can execute the whole pipeline and watch every section
work — the numbers are meaningless, only the *plumbing* is demonstrated.

It writes two gzip CSVs whose names and columns match exactly what the notebook
reads (cell "1 - Data"):

  data/TOTF_book_2014-04-13_to_2014-10-12.csv.gz
      date, time, bid_1..bid_5, ask_1..ask_5, bidQ_1..bidQ_5, askQ_1..askQ_5
  data/TOTF_trade_2014_2017.csv.gz
      date, time, trade.price, trade.volume

Design choices that keep the pipeline happy:
  * prices live on a 0.005 half-tick grid (the book function keys on TICK/2);
  * the mid follows a random walk whose two-half-tick (= one full tick) jumps
    trigger the "significant price change" events the notebook detects;
  * each book day carries far more than the 50 events the per-day stationarity
    tests require;
  * trades span a window wider than the book so the macro/VaR sections (which
    read the trade file directly) have a multi-month history to plot.

Usage:
  python scripts/make_synthetic_data.py            # full demo dataset
  python scripts/make_synthetic_data.py --quick     # tiny & fast
  python scripts/make_synthetic_data.py --book-days 40 --snaps-per-day 2500
"""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
import pandas as pd

TICK = 0.01
HALF = TICK / 2          # 0.005 — the half-tick grid the book quotes on
N_LEVELS = 5
START_PRICE = 40.0
SESSION_START = 9 * 3600          # 09:00:00 in seconds
SESSION_LEN = int(8.5 * 3600)     # 8.5h trading session


def business_days(start: str, n: int) -> pd.DatetimeIndex:
    return pd.bdate_range(start=start, periods=n)


def daily_base_path(rng: np.random.Generator, n_days: int) -> np.ndarray:
    """A smooth-ish daily close path with a mild downward drift (snapped to the grid)."""
    steps = rng.normal(loc=-0.002, scale=0.08, size=n_days)   # ~ -0.2% drift/day, 8% daily vol
    path = START_PRICE * np.exp(np.cumsum(steps) * 0.01)
    return np.round(path / HALF) * HALF


def make_book_day(rng, day, base_price, n_snap):
    """One trading day of 5-level book snapshots around `base_price`."""
    # mid as a random walk in half-tick units; +/-2 half-ticks (a full tick) -> an event
    steps = rng.choice([-2, -1, 0, 1, 2], size=n_snap, p=[0.15, 0.20, 0.30, 0.20, 0.15])
    mid = base_price + np.cumsum(steps) * HALF
    mid = np.round(mid / HALF) * HALF
    mid = np.clip(mid, 5.0, None)               # never go silly-low

    secs = np.sort(rng.uniform(0, SESSION_LEN, size=n_snap)) + SESSION_START
    ts = pd.to_datetime(day) + pd.to_timedelta(secs, unit="s")

    out = {"date": ts.strftime("%Y-%m-%d"), "time": ts.strftime("%H:%M:%S.%f")}
    for lvl in range(1, N_LEVELS + 1):
        out[f"bid_{lvl}"] = np.round(mid - lvl * HALF, 3)
        out[f"ask_{lvl}"] = np.round(mid + lvl * HALF, 3)
        out[f"bidQ_{lvl}"] = rng.integers(1, 600, size=n_snap)
        out[f"askQ_{lvl}"] = rng.integers(1, 600, size=n_snap)
    df = pd.DataFrame(out)
    # touch prices, returned so trades can be placed exactly at bid_1/ask_1
    return df, secs, mid


def make_trades_for_day(rng, day, secs_ref, mid_ref, base_price, n_trades, has_book):
    """Trades for a day. If the day has a book, place them at the prevailing touch;
    otherwise scatter them around the daily base price (history-only days)."""
    if n_trades <= 0:
        return pd.DataFrame(columns=["date", "time", "trade.price", "trade.volume"])
    tsecs = np.sort(rng.uniform(0, SESSION_LEN, size=n_trades)) + SESSION_START
    if has_book and len(secs_ref):
        idx = np.searchsorted(secs_ref, tsecs, side="right") - 1
        idx = np.clip(idx, 0, len(mid_ref) - 1)
        side = rng.random(n_trades) < 0.5                       # ~half buys, half sells
        price = np.where(side, mid_ref[idx] + HALF, mid_ref[idx] - HALF)  # lift ask / hit bid
    else:
        wobble = np.cumsum(rng.choice([-1, 0, 1], size=n_trades)) * HALF
        price = np.round((base_price + wobble) / HALF) * HALF
    ts = pd.to_datetime(day) + pd.to_timedelta(tsecs, unit="s")
    return pd.DataFrame({
        "date": ts.strftime("%Y-%m-%d"),
        "time": ts.strftime("%H:%M:%S.%f"),
        "trade.price": np.round(price, 3),
        "trade.volume": rng.integers(1, 250, size=n_trades),
    })


def main():
    ap = argparse.ArgumentParser(description="Generate synthetic TOTF book & trade files.")
    ap.add_argument("--out-dir", default=None, help="output dir (default: <repo>/data)")
    ap.add_argument("--book-days", type=int, default=30, help="trading days WITH a book")
    ap.add_argument("--snaps-per-day", type=int, default=1500, help="book snapshots per day")
    ap.add_argument("--history-days", type=int, default=90, help="total days in the trade file")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--quick", action="store_true", help="tiny dataset for a fast smoke test")
    args = ap.parse_args()

    if args.quick:
        args.book_days, args.snaps_per_day, args.history_days = 12, 700, 40

    repo_root = Path(__file__).resolve().parent.parent
    out_dir = Path(args.out_dir) if args.out_dir else repo_root / "data"
    out_dir.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(args.seed)
    days = business_days("2014-03-03", args.history_days)
    base = daily_base_path(rng, args.history_days)

    # book covers a contiguous window in the middle -> history before AND after
    b0 = max(0, (args.history_days - args.book_days) // 2)
    book_window = set(range(b0, b0 + args.book_days))

    book_parts, trade_parts = [], []
    for i, day in enumerate(days):
        has_book = i in book_window
        secs_ref = mid_ref = np.array([])
        if has_book:
            bdf, secs_ref, mid_ref = make_book_day(rng, day, base[i], args.snaps_per_day)
            book_parts.append(bdf)
            n_tr = max(50, args.snaps_per_day // 12)
        else:
            n_tr = rng.integers(20, 60)
        trade_parts.append(
            make_trades_for_day(rng, day, secs_ref, mid_ref, base[i], n_tr, has_book)
        )

    book = pd.concat(book_parts, ignore_index=True)
    trades = pd.concat(trade_parts, ignore_index=True)

    book_path = out_dir / "TOTF_book_2014-04-13_to_2014-10-12.csv.gz"
    trade_path = out_dir / "TOTF_trade_2014_2017.csv.gz"
    book.to_csv(book_path, index=False, compression="gzip")
    trades.to_csv(trade_path, index=False, compression="gzip")

    def _disp(p):  # show a repo-relative path when possible, else the absolute path
        try:
            return p.relative_to(repo_root)
        except ValueError:
            return p

    print(f"[synthetic] book   : {len(book):>8,} snapshots over {args.book_days} days "
          f"-> {_disp(book_path)}")
    print(f"[synthetic] trades : {len(trades):>8,} trades over {args.history_days} days "
          f"-> {_disp(trade_path)}")
    print("[synthetic] done. Open the notebook and run all cells "
          "(set BOOK_NROWS to a small number for an even faster run).")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Self-contained offline tour of the committed Bitcoin market and node dataset.

Reads the two versioned files published by the scheduled GitHub Actions pipeline:
  - data/btc_market_daily.csv   (closed daily BTC-USD OHLCV candles)
  - data/btc_node_metrics.json  (Bitcoin mempool, fee, and reachable-node snapshots)

No network calls are made and no files are modified.

Usage:
    python examples/dataset_tour.py [--root PATH]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

import pandas as pd

DEFAULT_ROOT = Path(__file__).resolve().parents[1]
REQUIRED_CANDLE_COLUMNS = ("date", "open", "high", "low", "close", "volume", "source")


def load_market_candles(csv_path: Path) -> pd.DataFrame:
    """Load and sort the committed daily BTC-USD OHLCV dataset."""
    df = pd.read_csv(csv_path)
    missing = [col for col in REQUIRED_CANDLE_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"{csv_path}: missing required columns {missing}")
    if df.empty:
        raise ValueError(f"{csv_path}: dataset contains no candle rows")
    return df.sort_values("date").reset_index(drop=True)


def load_node_metrics(json_path: Path) -> tuple[int | str, list[dict]]:
    """Load schema version and date-sorted telemetry snapshots from JSON."""
    doc = json.loads(json_path.read_text(encoding="utf-8"))
    schema_version = doc.get("schema_version", "unknown")
    snapshots = list(doc.get("snapshots") or [])
    if not snapshots:
        raise ValueError(f"{json_path}: 'snapshots' list is empty")
    snapshots.sort(key=lambda entry: entry["date"])
    return schema_version, snapshots


def format_market_summary(df: pd.DataFrame) -> str:
    """Render key statistics computed directly from the daily candle DataFrame."""
    count = len(df)
    first_row = df.iloc[0]
    last_row = df.iloc[-1]
    min_row = df.loc[df["close"].idxmin()]
    max_row = df.loc[df["close"].idxmax()]

    first_close = float(first_row["close"])
    latest_close = float(last_row["close"])
    pct_change = ((latest_close / first_close) - 1.0) * 100.0 if first_close else 0.0
    sources = ", ".join(sorted(df["source"].dropna().astype(str).unique()))

    lines = [
        "=== 1. Daily Market Candles (data/btc_market_daily.csv) ===",
        f"Closed candles : {count:,}",
        f"Date range     : {first_row['date']} to {last_row['date']}",
        f"Data source(s) : {sources}",
        f"Minimum close  : ${float(min_row['close']):,.2f} on {min_row['date']}",
        f"Maximum close  : ${float(max_row['close']):,.2f} on {max_row['date']}",
        (
            f"Latest close   : ${latest_close:,.2f} on {last_row['date']} "
            f"(open ${float(last_row['open']):,.2f}, high ${float(last_row['high']):,.2f}, "
            f"low ${float(last_row['low']):,.2f}, volume {float(last_row['volume']):,.2f})"
        ),
        f"Window change  : {pct_change:+.2f}% from ${first_close:,.2f} ({first_row['date']})",
    ]
    return "\n".join(lines)


def _format_node_census(node_network: dict | None) -> str:
    if not isinstance(node_network, dict) or node_network.get("reachable_nodes") is None:
        return "census unavailable (chain-only snapshot)"

    reachable = int(node_network["reachable_nodes"])
    crawled = node_network.get("total_nodes_crawled")
    pct = node_network.get("reachability_percent")
    node_height = node_network.get("node_latest_height")

    parts = [f"{reachable:,} reachable"]
    if crawled is not None:
        parts.append(f"{int(crawled):,} crawled")
    if pct is not None:
        parts.append(f"{float(pct):.2f}%")
    if node_height is not None:
        parts.append(f"node_tip={int(node_height):,}")
    return ", ".join(parts)


def format_snapshots_summary(schema_version: int | str, snapshots: list[dict]) -> str:
    """Render telemetry details for every retained snapshot in btc_node_metrics.json."""
    measured_census = sum(
        1
        for snap in snapshots
        if isinstance(snap.get("node_network"), dict)
        and snap["node_network"].get("reachable_nodes") is not None
    )
    first_tip = int(snapshots[0]["chain"]["tip_height"])
    last_tip = int(snapshots[-1]["chain"]["tip_height"])

    lines = [
        "=== 2. Bitcoin Network Telemetry (data/btc_node_metrics.json) ===",
        f"Schema version : {schema_version}",
        f"Snapshots      : {len(snapshots)} retained ({snapshots[0]['date']} to {snapshots[-1]['date']})",
        f"Chain tip span : {first_tip:,} -> {last_tip:,} (+{last_tip - first_tip:,} blocks)",
        f"Node census    : {measured_census} of {len(snapshots)} snapshot(s) include bitnodes.io census",
        "",
        "Retained snapshot breakdown:",
        (
            f"  {'Date':<10}  {'Captured (UTC)':<20}  {'Tip Height':>10}  "
            f"{'Mempool Tx':>10}  {'Mempool MB':>10}  {'Fees (fast/30m/1h/econ/min)':<27}  Node Network"
        ),
        "  " + ("-" * 124),
    ]

    for snap in snapshots:
        chain = snap.get("chain") or {}
        tip_height = int(chain["tip_height"])
        mempool_tx = int(chain["mempool_tx_count"])
        mempool_mb = (
            float(chain["mempool_size_mb"])
            if chain.get("mempool_size_mb") is not None
            else float(chain["mempool_vsize_bytes"]) / 1_000_000.0
        )
        fees = (
            f"{chain.get('fee_fastest_sat_vb', '?')}/"
            f"{chain.get('fee_half_hour_sat_vb', '?')}/"
            f"{chain.get('fee_hour_sat_vb', '?')}/"
            f"{chain.get('fee_economy_sat_vb', '?')}/"
            f"{chain.get('fee_minimum_sat_vb', '?')} sat/vB"
        )
        census = _format_node_census(snap.get("node_network"))
        captured = str(snap.get("captured_at", "n/a"))
        lines.append(
            f"  {snap['date']:<10}  {captured:<20}  {tip_height:>10,}  "
            f"{mempool_tx:>10,}  {mempool_mb:>10.3f}  {fees:<27}  {census}"
        )

    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Summarize the committed BTC-USD market candles and Bitcoin node telemetry."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="Repository root containing data/ (default: repository root).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = args.root.resolve()

    csv_path = root / "data" / "btc_market_daily.csv"
    json_path = root / "data" / "btc_node_metrics.json"

    candles = load_market_candles(csv_path)
    schema_version, snapshots = load_node_metrics(json_path)

    print(format_market_summary(candles))
    print()
    print(format_snapshots_summary(schema_version, snapshots))
    return 0


if __name__ == "__main__":
    sys.exit(main())

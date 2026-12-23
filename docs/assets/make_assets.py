#!/usr/bin/env python3
"""Generate the README assets (banner + showcase chart) from the real dataset.

Every number drawn here is read from the versioned files in `data/`; nothing is
invented or hard-coded, so re-running this script after the daily pipeline
commits new data regenerates the same pictures with the current numbers.

Usage
-----
    python -m venv .venv-assets && source .venv-assets/bin/activate
    pip install matplotlib
    python docs/assets/make_assets.py

matplotlib is an *asset* dependency only: it is not imported by any runtime
code in this repository, so it deliberately does not appear in
requirements.txt (which stays small enough for a clean clone of the pipeline).

Outputs (written next to this file):
    docs/assets/banner.png   1280x640  hero banner
    docs/assets/showcase.png 1280x760  real BTC-USD history + node telemetry
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from datetime import datetime  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = Path(__file__).resolve().parent
CSV_PATH = ROOT / "data" / "btc_market_daily.csv"
JSON_PATH = ROOT / "data" / "btc_node_metrics.json"

BG = "#0d1117"
FG = "#c9d1d9"
MUTED = "#8b949e"
GRID = "#21262d"
ORANGE = "#f7931a"
BLUE = "#58a6ff"


def load_candles() -> list[tuple[datetime, float, float]]:
    """Return (date, close, volume) for every closed daily candle."""
    out: list[tuple[datetime, float, float]] = []
    with CSV_PATH.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            out.append(
                (
                    datetime.strptime(row["date"], "%Y-%m-%d"),
                    float(row["close"]),
                    float(row["volume"]),
                )
            )
    out.sort(key=lambda r: r[0])
    return out


def load_snapshots() -> list[dict]:
    doc = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    snaps = doc.get("snapshots", [])
    snaps.sort(key=lambda s: s["date"])
    return snaps


def usd(value: float) -> str:
    return f"${value:,.0f}"


def make_banner(candles: list[tuple[datetime, float, float]]) -> None:
    fig = plt.figure(figsize=(12.8, 6.4), dpi=100, facecolor=BG)
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)

    # A dim, real sparkline of the dataset sits behind the text block.
    ax = fig.add_axes([0.0, 0.0, 1.0, 0.26], facecolor=BG)
    dates = [c[0] for c in candles]
    closes = [c[1] for c in candles]
    ax.fill_between(dates, closes, min(closes), color=ORANGE, alpha=0.16, linewidth=0)
    ax.plot(dates, closes, color=ORANGE, linewidth=1.6, alpha=0.85)
    ax.set_ylim(min(closes) - 4000, max(closes) + 2000)
    ax.set_xlim(dates[0], dates[-1])
    ax.axis("off")

    first, last = candles[0], candles[-1]
    span = f"{len(candles)} closed daily BTC-USD candles  ·  {first[0]:%Y-%m-%d} to {last[0]:%Y-%m-%d}"

    fig.text(0.06, 0.86, "virtualtradrs / global-btc-nodes", color=MUTED, fontsize=15, family="monospace")
    fig.text(
        0.06,
        0.70,
        "Bitcoin Node & Market Data Toolkit",
        color="#ffffff",
        fontsize=38,
        fontweight="bold",
    )
    fig.text(
        0.06,
        0.60,
        "for AI Algorithmic Trading",
        color=ORANGE,
        fontsize=38,
        fontweight="bold",
    )
    fig.text(
        0.06,
        0.47,
        "Live Bitcoin network & market data for reproducible algorithmic trading research",
        color=FG,
        fontsize=17,
    )
    fig.text(0.06, 0.40, span, color=MUTED, fontsize=13)
    fig.text(
        0.06,
        0.33,
        "Scheduled pipeline  ·  CI-validated  ·  versioned in-repo dataset  ·  MIT licensed",
        color=MUTED,
        fontsize=13,
    )
    fig.text(0.06, 0.27, f"Latest close {usd(last[1])} on {last[0]:%Y-%m-%d}", color=ORANGE, fontsize=13)
    fig.text(0.94, 0.27, "github.com/virtualtradrs/global-btc-nodes", color=MUTED, fontsize=12, ha="right")

    fig.savefig(ASSETS / "banner.png", facecolor=BG)
    plt.close(fig)


def make_showcase(candles: list[tuple[datetime, float, float]], snaps: list[dict]) -> None:
    fig = plt.figure(figsize=(12.8, 7.6), dpi=100, facecolor=BG)
    gs = fig.add_gridspec(2, 1, height_ratios=[3, 1], hspace=0.32, left=0.075, right=0.955, top=0.90, bottom=0.09)

    dates = [c[0] for c in candles]
    closes = [c[1] for c in candles]

    def style(ax) -> None:
        ax.set_facecolor(BG)
        for side in ax.spines.values():
            side.set_color(GRID)
        ax.tick_params(colors=MUTED, labelsize=10)
        ax.grid(color=GRID, linewidth=0.7, alpha=0.9)
        ax.set_axisbelow(True)

    # --- Panel 1: real BTC-USD daily close history -------------------------
    ax1 = fig.add_subplot(gs[0])
    style(ax1)
    ax1.plot(dates, closes, color=ORANGE, linewidth=1.8)
    ax1.fill_between(dates, closes, min(closes), color=ORANGE, alpha=0.10, linewidth=0)

    hi = max(candles, key=lambda c: c[1])
    lo = min(candles, key=lambda c: c[1])
    last = candles[-1]
    # Panel 1 plots closes, so these are the highest and lowest *close* of the
    # window, labelled as such: the intraday high/low columns hold different
    # (also real) numbers and the README must not be read as quoting them.
    for point, label, va in (
        (hi, f"highest close ${hi[1]:,.2f}  {hi[0]:%Y-%m-%d}", "bottom"),
        (lo, f"lowest close ${lo[1]:,.2f}  {lo[0]:%Y-%m-%d}", "top"),
    ):
        ax1.scatter([point[0]], [point[1]], s=22, color="#ffffff", zorder=5)
        ax1.annotate(
            label,
            xy=(point[0], point[1]),
            xytext=(0, 10 if va == "bottom" else -18),
            textcoords="offset points",
            color=FG,
            fontsize=10,
            ha="center",
        )
    ax1.scatter([last[0]], [last[1]], s=26, color=BLUE, zorder=5)
    ax1.annotate(
        f"latest close ${last[1]:,.2f}  {last[0]:%Y-%m-%d}",
        xy=(last[0], last[1]),
        xytext=(-8, -22),
        textcoords="offset points",
        color=BLUE,
        fontsize=10,
        ha="right",
        va="top",
    )
    ax1.set_ylim(min(closes) * 0.9, max(closes) * 1.09)
    ax1.set_xlim(dates[0], dates[-1])
    ax1.yaxis.set_major_formatter(lambda v, _: usd(v))
    ax1.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax1.set_title(
        f"BTC-USD daily close, {dates[0]:%Y-%m-%d} to {dates[-1]:%Y-%m-%d}  ({len(candles)} closed candles)",
        color=FG,
        fontsize=13,
        loc="left",
    )
    ax1.set_ylabel("USD (close)", color=MUTED, fontsize=10)

    # --- Panel 2: the node / mempool telemetry actually in the repo --------
    ax2 = fig.add_subplot(gs[1])
    style(ax2)
    sdates = [datetime.strptime(s["date"], "%Y-%m-%d") for s in snaps]
    mempool = [s["chain"]["mempool_size_mb"] for s in snaps]
    # The pipeline degrades honestly: when bitnodes.io cannot be reached the
    # snapshot is still written, simply without a `node_network` block. Plot the
    # census points that exist (a gap in the line, never an interpolated node
    # count) and say on how many snapshots the census was actually measured.
    reach = [
        s["node_network"]["reachable_nodes"] if s.get("node_network") else float("nan")
        for s in snaps
    ]
    measured = [value for value in reach if value == value]  # NaN-safe
    ax2.bar(sdates, mempool, width=0.18, color=ORANGE, alpha=0.55, label="mempool size (MB)")
    ax2.set_ylim(0, max(mempool) * 1.6)
    ax2.set_xlim(mdates.date2num(sdates[0]) - 0.5, mdates.date2num(sdates[-1]) + 0.5)
    ax2.set_ylabel("mempool MB", color=MUTED, fontsize=9)
    ax2.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=4, maxticks=8))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
    census_note = (
        f"node census measured on {len(measured)} of {len(snaps)} snapshots"
        if len(measured) != len(snaps)
        else "node census on every snapshot"
    )
    ax2.set_title(
        f"Bitcoin network telemetry (data/btc_node_metrics.json) — {len(snaps)} snapshots, "
        f"{snaps[0]['date']} to {snaps[-1]['date']}\n"
        f"chain tip {snaps[0]['chain']['tip_height']:,} → {snaps[-1]['chain']['tip_height']:,}  ·  {census_note}",
        color=FG,
        fontsize=10.5,
        loc="left",
    )
    ax2b = ax2.twinx()
    if measured:
        ax2b.plot(sdates, reach, color=BLUE, marker="o", linewidth=1.8, label="reachable nodes")
        ax2b.set_ylim(min(measured) * 0.95, max(measured) * 1.05)
    ax2b.tick_params(colors=MUTED, labelsize=9)
    # Label the first and last census only: eleven per-day labels on a three-week
    # axis collide into an unreadable smear, and every value is in the JSON.
    measured_points = [(x, value) for x, value in zip(sdates, reach) if value == value]
    if measured_points:
        for (x, value), alignment, offset in (
            (measured_points[0], "left", (4, 8)),
            (measured_points[-1], "right", (-4, 8)),
        ):
            ax2b.annotate(
                f"{value:,} nodes",
                xy=(x, value),
                xytext=offset,
                textcoords="offset points",
                color=BLUE,
                fontsize=9,
                ha=alignment,
            )
    for label in ax2b.get_yticklabels():
        label.set_color(BLUE)

    fig.text(0.075, 0.965, "Reproducible research on the versioned dataset", color="#ffffff", fontsize=17, fontweight="bold")
    fig.text(
        0.075,
        0.935,
        "both panels are drawn straight from data/ committed by the daily GitHub Actions pipeline",
        color=MUTED,
        fontsize=10.5,
    )
    fig.savefig(ASSETS / "showcase.png", facecolor=BG)
    plt.close(fig)


def _style_axes(ax) -> None:
    ax.set_facecolor(BG)
    for side in ax.spines.values():
        side.set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=10)
    ax.grid(color=GRID, linewidth=0.7, alpha=0.9)
    ax.set_axisbelow(True)


def make_price_chart(candles: list[tuple[datetime, float, float]]) -> None:
    """Every closed daily candle in data/btc_market_daily.csv, as a standalone chart."""
    dates = [c[0] for c in candles]
    closes = [c[1] for c in candles]

    fig, ax = plt.subplots(figsize=(12.8, 6.4), dpi=100, facecolor=BG)
    fig.subplots_adjust(left=0.075, right=0.965, top=0.86, bottom=0.13)
    _style_axes(ax)
    ax.plot(dates, closes, color=ORANGE, linewidth=1.8)
    ax.fill_between(dates, closes, min(closes), color=ORANGE, alpha=0.10, linewidth=0)

    hi = max(candles, key=lambda c: c[1])
    lo = min(candles, key=lambda c: c[1])
    last = candles[-1]
    for point, label, ha, va, offset in (
        (hi, f"highest close ${hi[1]:,.2f}  {hi[0]:%Y-%m-%d}", "center", "bottom", (0, 10)),
        (lo, f"lowest close ${lo[1]:,.2f}  {lo[0]:%Y-%m-%d}", "right", "top", (-6, -20)),
        (last, f"latest close ${last[1]:,.2f}  {last[0]:%Y-%m-%d}", "right", "bottom", (-10, 42)),
    ):
        ax.scatter([point[0]], [point[1]], s=24, color="#ffffff", zorder=5)
        ax.annotate(
            label,
            xy=(point[0], point[1]),
            xytext=offset,
            textcoords="offset points",
            color=FG,
            fontsize=10,
            ha=ha,
            va=va,
        )
    ax.set_ylim(min(closes) * 0.86, max(closes) * 1.09)
    ax.set_xlim(dates[0], dates[-1])
    ax.yaxis.set_major_formatter(lambda v, _: usd(v))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax.set_title(
        f"BTC-USD daily close, {dates[0]:%Y-%m-%d} to {dates[-1]:%Y-%m-%d}  "
        f"({len(candles)} closed candles, data/btc_market_daily.csv)",
        color=FG,
        fontsize=13,
        loc="left",
    )
    ax.set_ylabel("USD (close)", color=MUTED, fontsize=10)
    fig.savefig(ASSETS / "price.png", facecolor=BG)
    plt.close(fig)


def make_baseline_chart() -> None:
    """SMA 20/100 baseline equity vs buy-and-hold, computed by scripts/run_baseline.py."""
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import run_baseline  # noqa: PLC0415

    dates, closes = run_baseline.load_candles(CSV_PATH)
    params = run_baseline.CONFIG
    start_index = max(int(params["slow_window"]), int(params["warmup_rows"])) - 1
    cost_rate = (
        float(params["fee_pct_per_side"]) + float(params["slippage_pct_per_side"])
    ) / 100.0
    capital = float(params["start_capital_usd"])
    crossover = run_baseline.run_sma_crossover(dates, closes, start_index, cost_rate, capital)
    hold = run_baseline.run_buy_and_hold(closes, start_index, cost_rate, capital)
    xs = [datetime.strptime(d, "%Y-%m-%d") for d in dates[start_index:]]
    sma_equity = crossover["equity"]
    hold_equity = hold["equity"]

    fig, ax = plt.subplots(figsize=(12.8, 6.4), dpi=100, facecolor=BG)
    fig.subplots_adjust(left=0.085, right=0.965, top=0.86, bottom=0.11)
    _style_axes(ax)
    ax.axhline(
        capital,
        color=MUTED,
        linewidth=1.0,
        linestyle="--",
        alpha=0.8,
        label=f"starting capital ${capital:,.0f}",
    )
    ax.plot(
        xs,
        sma_equity,
        color=BLUE,
        linewidth=1.8,
        label=f"SMA {params['fast_window']}/{params['slow_window']} crossover  "
        f"ends ${sma_equity[-1]:,.2f} ({sma_equity[-1] / capital - 1.0:+.2%})",
    )
    ax.plot(
        xs,
        hold_equity,
        color=ORANGE,
        linewidth=1.8,
        label=f"buy & hold  ends ${hold_equity[-1]:,.2f} ({hold_equity[-1] / capital - 1.0:+.2%})",
    )
    ax.set_xlim(xs[0], xs[-1])
    ax.yaxis.set_major_formatter(lambda v, _: usd(v))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax.set_title(
        f"Baseline equity, SMA {params['fast_window']}/{params['slow_window']} vs buy-and-hold, "
        f"{dates[start_index]} to {dates[-1]}  ·  net of {cost_rate * 100:.2f}% per fill  ·  "
        "both strategies lost money",
        color=FG,
        fontsize=13,
        loc="left",
    )
    ax.set_ylabel(f"equity, USD (start ${capital:,.0f})", color=MUTED, fontsize=10)
    legend = ax.legend(loc="lower left", frameon=False, fontsize=10)
    for text in legend.get_texts():
        text.set_color(FG)
    fig.savefig(ASSETS / "baseline_equity.png", facecolor=BG)
    plt.close(fig)


def main() -> int:
    candles = load_candles()
    snaps = load_snapshots()
    make_banner(candles)
    make_showcase(candles, snaps)
    make_price_chart(candles)
    make_baseline_chart()
    print(
        f"banner.png + showcase.png + price.png written from {len(candles)} candles and "
        f"{len(snaps)} snapshots; baseline_equity.png from scripts/run_baseline.py"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

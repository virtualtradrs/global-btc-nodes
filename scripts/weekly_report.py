#!/usr/bin/env python3
"""Generate docs/weekly-report.md from the committed BTC dataset and baseline results.

Pure standard library — runs offline from a clean clone or inside GitHub Actions.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path


def build_report(root: Path) -> str:
    csv_path = root / "data/btc_market_daily.csv"
    node_path = root / "data/btc_node_metrics.json"
    base_path = root / "results/baseline_results.json"

    with csv_path.open(encoding="utf-8", newline="") as f:
        candles = list(csv.DictReader(f))
    if len(candles) < 8:
        raise ValueError("Need at least 8 daily candles to build a 7-day report")

    last_c = candles[-1]
    prev_7 = candles[-8]
    last_close = float(last_c["close"])
    prev_close = float(prev_7["close"])
    chg_7d = (last_close / prev_close - 1.0) * 100.0
    week_slice = candles[-7:]
    hi_7d = max(float(r["high"]) for r in week_slice)
    lo_7d = min(float(r["low"]) for r in week_slice)

    nodes_doc = json.loads(node_path.read_text(encoding="utf-8"))
    snaps = nodes_doc["snapshots"]
    last_s = snaps[-1]
    chain = last_s["chain"]
    net = last_s.get("node_network") or {}

    base = json.loads(base_path.read_text(encoding="utf-8"))
    sm = base["metrics"]["sma_crossover_20_100"]
    bh = base["metrics"]["buy_and_hold"]

    lines = [
        f"# Weekly BTC Reality Report — {last_c['date']}",
        "",
        "> Automatically generated from committed repository data by `scripts/weekly_report.py`. Zero API keys, zero hand-edited figures.",
        "",
        "## 7-Day Market Snapshot (BTC-USD)",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| **Latest Close ({last_c['date']})** | `${last_close:,.2f}` |",
        f"| **7-Day Change (since {prev_7['date']})** | `{chg_7d:+.2f}%` |",
        f"| **7-Day Range (Low → High)** | `${lo_7d:,.2f}` → `${hi_7d:,.2f}` |",
        f"| **Committed Dataset Window** | `{candles[0]['date']}` → `{last_c['date']}` (`{len(candles)}` candles) |",
        "",
        "## Latest Bitcoin Network Telemetry",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| **Snapshot Date** | `{last_s['date']}` (`{len(snaps)}` total snapshots) |",
        f"| **Chain Tip Height** | `{chain['tip_height']:,}` |",
        f"| **Mempool Transactions** | `{chain['mempool_tx_count']:,}` (`{chain['mempool_size_mb']:.1f}` MB) |",
        f"| **Fastest Recommended Fee** | `{chain['fee_fastest_sat_vb']}` sat/vB |",
    ]
    if net.get("reachable_nodes") is not None:
        lines.append(f"| **Reachable BTC Nodes (`bitnodes.io`)** | `{net['reachable_nodes']:,}` ({net.get('reachability_percent', 'n/a')}% reachable) |")

    lines += [
        "",
        f"## Honest Baseline Scoreboard (`{base['period']['start_date']}` → `{base['period']['end_date']}`, net of `0.15%`/fill)",
        "",
        "| Strategy | Total Return | Max Drawdown | Time in Market | Final Equity (`$10k`) |",
        "| --- | ---: | ---: | ---: | ---: |",
        f"| **SMA 20/100 Crossover** | `{sm['total_return_pct']:+.2f}%` | `{sm['max_drawdown_pct']:.2f}%` | `{sm['pct_time_in_market']:.2f}%` | `${sm['final_equity']:,.2f}` |",
        f"| **Buy & Hold BTC-USD** | `{bh['total_return_pct']:+.2f}%` | `{bh['max_drawdown_pct']:.2f}%` | `{bh['pct_time_in_market']:.2f}%` | `${bh['final_equity']:,.2f}` |",
        "",
        f"*Delta vs Buy & Hold: **`{base['outperformance_vs_buy_and_hold_pct']:+.2f}` percentage points**.*",
        "",
        "---",
        "",
        "📊 **[Live Interactive Dashboard](https://virtualtradrs.github.io/global-btc-nodes/)** &nbsp;·&nbsp; 🚨 **[Audit Your Own Strategy with `backtest-audit`](https://virtualtradrs.github.io/backtest-audit/)**",
        "",
        "_Research & educational data only — not financial advice._",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    out = root / "docs/weekly-report.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_report(root), encoding="utf-8")
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

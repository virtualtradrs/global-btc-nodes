"""Offline tests for examples/dataset_tour.py (compatible with both unittest and pytest)."""

from __future__ import annotations

import contextlib
import csv
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "examples" / "dataset_tour.py"


def _load_tour_module():
    spec = importlib.util.spec_from_file_location("dataset_tour", SCRIPT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module spec from {SCRIPT_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DatasetTourTests(unittest.TestCase):
    def test_dataset_tour_cli_summarises_committed_dataset(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT_PATH)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

        with (ROOT / "data" / "btc_market_daily.csv").open("r", encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        doc = json.loads((ROOT / "data" / "btc_node_metrics.json").read_text(encoding="utf-8"))
        snapshots = sorted(doc["snapshots"], key=lambda entry: entry["date"])

        closes = [float(r["close"]) for r in rows]
        self.assertIn(f"Closed candles : {len(rows):,}", proc.stdout)
        self.assertIn(f"Date range     : {rows[0]['date']} to {rows[-1]['date']}", proc.stdout)
        self.assertIn(f"${min(closes):,.2f}", proc.stdout)
        self.assertIn(f"${max(closes):,.2f}", proc.stdout)
        self.assertIn(f"${closes[-1]:,.2f} on {rows[-1]['date']}", proc.stdout)

        for snap in snapshots:
            self.assertIn(snap["date"], proc.stdout)
            self.assertIn(f"{int(snap['chain']['tip_height']):,}", proc.stdout)

    def test_dataset_tour_handles_snapshot_without_node_network(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data_dir = tmp_path / "data"
            data_dir.mkdir()

            (data_dir / "btc_market_daily.csv").write_text(
                "date,open,high,low,close,volume,source\n"
                "2026-12-01,95000.0,96500.0,94200.0,96000.5,1234.56,test-feed\n"
                "2026-12-02,96000.5,98100.0,95800.0,97550.25,1500.00,test-feed\n",
                encoding="utf-8",
            )

            (data_dir / "btc_node_metrics.json").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "snapshots": [
                            {
                                "date": "2026-12-01",
                                "captured_at": "2026-12-01T10:00:00Z",
                                "chain": {
                                    "tip_height": 975000,
                                    "mempool_tx_count": 42000,
                                    "mempool_vsize_bytes": 21000000,
                                    "mempool_size_mb": 21.0,
                                    "fee_fastest_sat_vb": 4,
                                    "fee_half_hour_sat_vb": 3,
                                    "fee_hour_sat_vb": 2,
                                    "fee_economy_sat_vb": 1,
                                    "fee_minimum_sat_vb": 1,
                                },
                                "node_network": {
                                    "reachable_nodes": 25100,
                                    "total_nodes_crawled": 24600,
                                    "reachability_percent": 98.01,
                                    "node_latest_height": 974999,
                                },
                            },
                            {
                                "date": "2026-12-02",
                                "captured_at": "2026-12-02T10:00:00Z",
                                "chain": {
                                    "tip_height": 975144,
                                    "mempool_tx_count": 38000,
                                    "mempool_vsize_bytes": 19500000,
                                    "mempool_size_mb": 19.5,
                                    "fee_fastest_sat_vb": 3,
                                    "fee_half_hour_sat_vb": 2,
                                    "fee_hour_sat_vb": 2,
                                    "fee_economy_sat_vb": 1,
                                    "fee_minimum_sat_vb": 1,
                                },
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )

            tour = _load_tour_module()
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                exit_code = tour.main(["--root", str(tmp_path)])
            out = buf.getvalue()

        self.assertEqual(exit_code, 0)
        self.assertIn("Closed candles : 2", out)
        self.assertIn("$96,000.50 on 2026-12-01", out)
        self.assertIn("$97,550.25 on 2026-12-02", out)
        self.assertIn("1 of 2 snapshot(s) include bitnodes.io census", out)
        self.assertIn("25,100 reachable", out)
        self.assertIn("census unavailable (chain-only snapshot)", out)


if __name__ == "__main__":
    unittest.main()

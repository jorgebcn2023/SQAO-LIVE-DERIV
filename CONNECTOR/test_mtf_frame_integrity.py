"""Six-timeframe local OHLC integrity regression tests."""
from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from CONNECTOR.deriv_live import load_engine_frames


class SixTimeframeFrameIntegrityTests(unittest.TestCase):
    def write_rows(self, root: Path, timeframe: str, rows):
        path = root / f"ohlc_{timeframe}.csv"
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["timestamp", "open", "high", "low", "close", "timeframe"])
            for row in rows:
                writer.writerow(row)

    def test_loader_returns_all_six_required_timeframes_including_d1(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            now = 2_000_000_000
            for tf, seconds in {
                "D1": 86400, "H4": 14400, "H1": 3600,
                "M15": 900, "M5": 300, "M1": 60,
            }.items():
                epoch = now - seconds * 3
                self.write_rows(root, tf, [[epoch, 100, 102, 99, 101, tf]])
            frames = load_engine_frames(root, now_epoch=now)
            self.assertEqual(set(frames), {"D1", "H4", "H1", "M15", "M5", "M1"})
            self.assertEqual(len(frames["D1"]), 1)
            self.assertEqual(frames["D1"][0]["close"], 101.0)

    def test_loader_rejects_forming_future_malformed_and_nonfinite_candles(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            now = 2_000_000_000
            seconds = 60
            self.write_rows(root, "M1", [
                [now - 120, 100, 102, 99, 101, "M1"],   # completed and valid
                [now - 30, 100, 102, 99, 101, "M1"],    # forming
                [now + 60, 100, 102, 99, 101, "M1"],    # future
                [now - 240, 100, 98, 99, 101, "M1"],    # invalid high/low geometry
                [now - 300, "nan", 102, 99, 101, "M1"], # non-finite
            ])
            frames = load_engine_frames(root, now_epoch=now)
            self.assertEqual(len(frames["M1"]), 1)
            self.assertEqual(frames["M1"][0]["epoch"], now - 120)

    def test_duplicate_epochs_do_not_overwrite_first_valid_candle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            now = 2_000_000_000
            epoch = now - 2 * 86400
            self.write_rows(root, "D1", [
                [epoch, 100, 102, 99, 101, "D1"],
                [epoch, 100, 110, 98, 109, "D1"],
            ])
            frames = load_engine_frames(root, now_epoch=now)
            self.assertEqual(len(frames["D1"]), 1)
            self.assertEqual(frames["D1"][0]["close"], 101.0)


if __name__ == "__main__":
    unittest.main()

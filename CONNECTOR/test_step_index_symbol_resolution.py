"""Regression tests for fail-closed Step Index symbol resolution."""
from __future__ import annotations

import asyncio
import json
import os
import unittest
from unittest.mock import patch

from CONNECTOR.deriv_live import autodetect_symbol


class FakeWebSocket:
    def __init__(self, active_symbols):
        self.active_symbols = active_symbols
        self.sent = []

    async def send(self, payload):
        self.sent.append(json.loads(payload))

    async def recv(self):
        return json.dumps({
            "msg_type": "active_symbols",
            "req_id": 1001,
            "active_symbols": self.active_symbols,
        })


class StepIndexSymbolResolutionTests(unittest.TestCase):
    def run_resolver(self, symbols, preferred=""):
        ws = FakeWebSocket(symbols)
        with patch.dict(os.environ, {"DERIV_STEP_NAME": preferred}):
            return asyncio.run(autodetect_symbol(ws))

    def test_resolves_single_active_step_symbol(self):
        result = self.run_resolver([
            {"display_name": "Step Index", "symbol": "stp1"}
        ])
        self.assertEqual(result, "stp1")

    def test_deduplicates_same_symbol(self):
        result = self.run_resolver([
            {"display_name": "Step Index", "symbol": "stp1"},
            {"underlying_symbol_name": "Step Index", "underlying_symbol": "stp1"},
        ])
        self.assertEqual(result, "stp1")

    def test_fails_closed_when_multiple_symbols_are_active(self):
        with self.assertRaisesRegex(RuntimeError, "AMBIGUOUS_STEP_INDEX_SYMBOL"):
            self.run_resolver([
                {"display_name": "Step Index", "symbol": "stp1"},
                {"display_name": "Step Index 2", "symbol": "stp2"},
            ])

    def test_unique_preference_resolves_multiple_candidates(self):
        result = self.run_resolver([
            {"display_name": "Step Index", "symbol": "stp1"},
            {"display_name": "Step Index 2", "symbol": "stp2"},
        ], preferred="stp2")
        self.assertEqual(result, "stp2")

    def test_ambiguous_preference_fails_closed(self):
        with self.assertRaisesRegex(RuntimeError, "AMBIGUOUS_STEP_INDEX_PREFERENCE"):
            self.run_resolver([
                {"display_name": "Step Index", "symbol": "stp1"},
                {"display_name": "Step Index Pro", "symbol": "stp2"},
            ], preferred="step index")

    def test_no_active_step_symbol_fails_closed(self):
        with self.assertRaisesRegex(RuntimeError, "No active Step Index"):
            self.run_resolver([
                {"display_name": "Volatility 75 Index", "symbol": "R_75"}
            ])


if __name__ == "__main__":
    unittest.main()

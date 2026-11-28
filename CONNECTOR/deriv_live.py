"""READ-ONLY Deriv market-data connector for SQAO.

Autodetects a Step Index, seeds completed M1/M5/M15/H1/D1 candles,
streams ticks, maintains all five live timeframes, and writes a fresh
analysis snapshot after each completed M1 candle.

No trading/account calls are present.
"""
from __future__ import annotations

import asyncio
import json
import math
import os
import random
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path

import websockets

PUBLIC_WS = "wss://api.derivws.com/trading/v1/options/ws/public"
TIMEFRAME_LABELS = {1: "M1", 5: "M5", 15: "M15", 60: "H1", 240: "H4", 1440: "D1"}


@dataclass
class Candle:
    timestamp: int
    open: float
    high: float
    low: float
    close: float
    timeframe: str

    def to_dict(self):
        return asdict(self)


class CandleAggregator:
    """Build completed OHLC candles for every timeframe consumed by SQAO."""

    def __init__(self, timeframes=(1, 5, 15, 60, 240, 1440)):
        unknown = set(timeframes) - set(TIMEFRAME_LABELS)
        if unknown:
            raise ValueError(f"Unsupported candle timeframes: {sorted(unknown)}")
        self.timeframes = tuple(timeframes)
        self.current: dict[int, Candle] = {}

    @staticmethod
    def bucket(epoch: int, minutes: int) -> int:
        size = minutes * 60
        return epoch - (epoch % size)

    def update(self, epoch: int, price: float):
        emitted = []
        for tf in self.timeframes:
            start = self.bucket(epoch, tf)
            candle = self.current.get(tf)
            if candle is None or candle.timestamp != start:
                if candle is not None:
                    emitted.append(candle)
                candle = Candle(start, price, price, price, price, TIMEFRAME_LABELS[tf])
                self.current[tf] = candle
            else:
                candle.high = max(candle.high, price)
                candle.low = min(candle.low, price)
                candle.close = price
        return emitted


async def receive_matching(ws, req_id: int):
    """Return only the response belonging to this request.

    Tick/subscription messages and responses for other outstanding history
    requests must never be mistaken for this request's result.
    """
    while True:
        msg = json.loads(await ws.recv())
        if msg.get("req_id") != req_id:
            continue
        if msg.get("error"):
            error = msg["error"]
            raise RuntimeError(error.get("message", str(error)))
        return msg


async def autodetect_symbol(ws):
    req_id = 1001
    await ws.send(json.dumps({"active_symbols": "brief", "req_id": req_id}))
    msg = await receive_matching(ws, req_id)
    candidates = []
    for item in msg.get("active_symbols", []):
        name = str(item.get("underlying_symbol_name", item.get("display_name", "")))
        symbol = str(item.get("underlying_symbol", item.get("symbol", "")))
        text = f"{name} {symbol}".lower()
        if "step index" in text:
            candidates.append((name, symbol))
    # Deduplicate provider rows by exact symbol identifier before resolving.
    unique = {}
    for name, symbol in candidates:
        symbol = str(symbol).strip()
        if symbol:
            unique.setdefault(symbol.casefold(), (str(name), symbol))
    candidates = list(unique.values())
    if not candidates:
        raise RuntimeError("No active Step Index symbol found")

    preferred = os.getenv("DERIV_STEP_NAME", "").strip().casefold()
    if preferred:
        preferred_matches = [
            (name, symbol) for name, symbol in candidates
            if preferred == symbol.casefold() or preferred in name.casefold()
        ]
        if len(preferred_matches) == 1:
            return preferred_matches[0][1]
        if len(preferred_matches) > 1:
            raise RuntimeError(
                "AMBIGUOUS_STEP_INDEX_PREFERENCE: DERIV_STEP_NAME matches "
                f"multiple active symbols: {[symbol for _, symbol in preferred_matches]}"
            )

    if len(candidates) != 1:
        raise RuntimeError(
            "AMBIGUOUS_STEP_INDEX_SYMBOL: AUTO requires exactly one active "
            f"Step Index candidate or one unique DERIV_STEP_NAME preference; "
            f"matches={[symbol for _, symbol in candidates]}"
        )
    return candidates[0][1]


async def seed_history(ws, symbol: str, output: Path, count: int = 500):
    """Persist closed history and return each timeframe's forming candle.

    Seeding the in-progress candle into the aggregator is essential: otherwise
    a restart drops that candle and the next completed H1/H4/D1 bar is not
    persisted until a later bucket transition.
    """
    now = int(datetime.now(timezone.utc).timestamp())
    forming: dict[int, Candle] = {}
    received_counts: dict[str, int] = {}
    written_counts: dict[str, int] = {}
    for tf, granularity, label in (
        (1, 60, "M1"),
        (5, 300, "M5"),
        (15, 900, "M15"),
        (60, 3600, "H1"),
        (240, 14400, "H4"),
        (1440, 86400, "D1"),
    ):
        req_id = 1100 + tf
        payload = {
            "ticks_history": symbol,
            "end": "latest",
            "count": count,
            "style": "candles",
            "granularity": granularity,
            "adjust_start_time": 1,
            "subscribe": 1,
            "req_id": req_id,
        }
        await ws.send(json.dumps(payload))
        msg = await receive_matching(ws, req_id)
        candles = msg.get("candles", [])
        if not candles:
            raise RuntimeError(f"No historical candles returned for {label} / {symbol}")
        received_counts[label] = len(candles)

        path = output / f"ohlc_{label}.csv"
        written = 0
        with path.open("w", encoding="utf-8") as f:
            f.write("timestamp,open,high,low,close,timeframe\n")
            for c in candles:
                epoch = int(c["epoch"])
                # Do not seed an in-progress candle and then append a duplicate
                # when the live aggregator closes that same time bucket.
                if epoch + granularity > now:
                    # Keep the current bucket in memory so live ticks continue
                    # the exact Deriv OHLC candle after a restart.
                    if epoch <= now < epoch + granularity:
                        try:
                            values = {key: float(c[key]) for key in ("open", "high", "low", "close")}
                            if all(math.isfinite(value) for value in values.values()):
                                forming[tf] = Candle(
                                    epoch, values["open"], values["high"],
                                    values["low"], values["close"], label
                                )
                        except (KeyError, TypeError, ValueError, OverflowError):
                            pass
                    continue
                f.write(
                    f"{epoch},{float(c['open'])},{float(c['high'])},"
                    f"{float(c['low'])},{float(c['close'])},{label}\n"
                )
                written += 1
        written_counts[label] = written
        if written == 0:
            raise RuntimeError(f"No completed historical candles returned for {label} / {symbol}")
    print(
        f"HISTORY_SEEDED symbol={symbol} requested={count} "
        f"received={received_counts} written_closed={written_counts} "
        f"forming_restored={sorted(TIMEFRAME_LABELS[tf] for tf in forming)}",
        flush=True,
    )
    return forming


def load_engine_frames(output: Path, now_epoch: int | None = None):
    """Load validated completed candles for six-TF context and the v23 detector."""
    import csv

    now = int(now_epoch if now_epoch is not None else datetime.now(timezone.utc).timestamp())
    granularity = {"M1": 60, "M5": 300, "M15": 900, "H1": 3600, "H4": 14400, "D1": 86400}
    frames = {}
    for tf, seconds in granularity.items():
        path = output / f"ohlc_{tf}.csv"
        rows = {}
        if path.exists():
            with path.open(newline="", encoding="utf-8") as stream:
                for row in csv.DictReader(stream):
                    try:
                        epoch = int(row["timestamp"])
                        values = {k: float(row[k]) for k in ("open", "high", "low", "close")}
                        if epoch < 0 or epoch + seconds > now:
                            continue
                        if not all(math.isfinite(v) and v > 0 for v in values.values()):
                            continue
                        if values["high"] < max(values["open"], values["close"], values["low"]):
                            continue
                        if values["low"] > min(values["open"], values["close"], values["high"]):
                            continue
                        # A duplicate epoch is not allowed to overwrite a previously
                        # accepted candle silently; retain the first valid record.
                        rows.setdefault(epoch, {"epoch": epoch, **values})
                    except (KeyError, TypeError, ValueError, OverflowError):
                        continue
        frames[tf] = [rows[k] for k in sorted(rows)]
    return frames


def run_analysis(output: Path, next_open=None):
    """Use v23 on its five supported frames; retain D1 as validated context."""
    try:
        from ENGINE.step_index_scalping_v23 import TF, detect, synchronize_frames

        frames = load_engine_frames(output)
        detector_frames = {tf: frames[tf] for tf in TF}
        required_context = int(os.getenv("SQAO_HISTORY_CANDLES", "500"))
        context_data_counts = {tf: len(rows) for tf, rows in frames.items()}
        context_complete = all(count >= required_context for count in context_data_counts.values())
        if not detector_frames["M1"]:
            result = {"decision": "NO_TRADE", "state": "INSUFFICIENT_DATA"}
            aligned = {tf: [] for tf in TF}
            decision_epoch = None
        else:
            decision_epoch = int(detector_frames["M1"][-1]["epoch"]) + TF["M1"]
            aligned = synchronize_frames(detector_frames, decision_epoch)
            setup = detect(aligned, next_open=next_open)
            result = {
                "decision": "NO_TRADE",
                "strategy": "SQAO_STEP_INDEX_V23_CANONICAL",
                "state": setup.get("state", "NO_TRADE"),
                "setup": setup,
                "cost_gate": "BLOCKED_MISSING_VERIFIABLE_ALL_IN_COST",
                "read_only": True,
                "decision_epoch": decision_epoch,
            }
        result.update({
            "read_only": True,
            "research_only": True,
            "paper_only": True,
            "execution_eligible": False,
            "decision": "NO_TRADE",
            "context_timeframes": list(granularity for granularity in ("D1", "H4", "H1", "M15", "M5", "M1")),
            "context_data_counts": context_data_counts,
            "context_required_count": required_context,
            "context_complete": context_complete,
            "data_counts": {tf: len(rows) for tf, rows in aligned.items()},
            "latest_closed": {tf: rows[-1] if rows else None for tf, rows in frames.items()},
        })
        if not context_complete:
            result["context_gate"] = "BLOCKED_INCOMPLETE_SIX_TIMEFRAME_HISTORY"
        else:
            result["context_gate"] = "PASS"
        result["generated_at_utc"] = datetime.now(timezone.utc).isoformat()
        tmp = output / "live_analysis.json.tmp"
        target = output / "live_analysis.json"
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
        tmp.replace(target)
        print(
            f"ANALYSIS_UPDATED decision=NO_TRADE state={result.get('state')} "
            f"context_complete={context_complete} counts={context_data_counts}",
            flush=True,
        )
    except Exception as exc:
        print(f"ANALYSIS_ERROR: {exc}", flush=True)


async def deriv_application_keepalive(ws, interval: int = 30):
    """Send Deriv's application-level ping to prevent idle session closure."""
    while True:
        await asyncio.sleep(interval)
        try:
            await ws.send(json.dumps({"ping": 1}))
            print("DERIV_KEEPALIVE_SENT interval_seconds=30", flush=True)
        except Exception as exc:
            print(f"DERIV_KEEPALIVE_ERROR: {exc}", flush=True)
            return


async def run():
    symbol = os.getenv("DERIV_SYMBOL", "AUTO")
    output = Path(os.getenv("SQAO_DATA_DIR", "DATA"))
    output.mkdir(parents=True, exist_ok=True)
    history_count = int(os.getenv("SQAO_HISTORY_CANDLES", "500"))
    reconnect_delay = 1

    while True:
        try:
            # Reset the aggregator after reconnect so candles from a previous
            # socket session cannot be emitted into the new session.
            aggregator = CandleAggregator()
            async with websockets.connect(
                PUBLIC_WS, ping_interval=20, ping_timeout=20, close_timeout=10
            ) as ws:
                if symbol.upper() == "AUTO":
                    symbol = await autodetect_symbol(ws)
                    print(f"AUTO_SYMBOL={symbol}", flush=True)

                forming_candles = await seed_history(ws, symbol, output, history_count)
                aggregator.current.update(forming_candles)
                run_analysis(output)

                await ws.send(json.dumps({"ticks": symbol, "subscribe": 1, "req_id": 1}))
                print(f"CONNECTED symbol={symbol}", flush=True)
                session_started = asyncio.get_running_loop().time()
                keepalive_task = asyncio.create_task(deriv_application_keepalive(ws, interval=30))
                try:
                    async for raw in ws:
                        msg = json.loads(raw)
                        if msg.get("error"):
                            error = msg["error"]
                            raise RuntimeError(error.get("message", str(error)))
                        if msg.get("msg_type") != "tick":
                            continue

                        tick = msg["tick"]
                        epoch = int(tick["epoch"])
                        price = float(tick["quote"])

                        with (output / "ticks.ndjson").open("a", encoding="utf-8") as f:
                            f.write(json.dumps({
                                "timestamp": epoch,
                                "price": price,
                                "symbol": symbol,
                            }) + "\n")

                        emitted = aggregator.update(epoch, price)
                        for candle in emitted:
                            path = output / f"ohlc_{candle.timeframe}.csv"
                            with path.open("a", encoding="utf-8") as f:
                                f.write(
                                    f"{candle.timestamp},{candle.open},{candle.high},"
                                    f"{candle.low},{candle.close},{candle.timeframe}\n"
                                )

                        # Persist all timeframe closes before running analysis.
                        if any(candle.timeframe == "M1" for candle in emitted):
                            current_m1 = aggregator.current.get(1)
                            next_open = None
                            if current_m1 is not None:
                                next_open = {
                                    "epoch": current_m1.timestamp,
                                    "open": current_m1.open,
                                }
                            run_analysis(output, next_open=next_open)

                        print(
                            datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat(),
                            price,
                            flush=True,
                        )
                finally:
                    keepalive_task.cancel()
                    await asyncio.gather(keepalive_task, return_exceptions=True)
                    session_seconds = asyncio.get_running_loop().time() - session_started
                    print(
                        f"DERIV_SESSION_CLOSED duration_seconds={session_seconds:.1f}",
                        flush=True,
                    )
                    # Reset backoff only after a genuinely stable session.
                    if session_seconds >= 300:
                        reconnect_delay = 1

                raise ConnectionError("Deriv WebSocket stream ended")
        except KeyboardInterrupt:
            return
        except Exception as exc:
            jitter = random.uniform(0, min(1.0, reconnect_delay * 0.2))
            wait_seconds = reconnect_delay + jitter
            print(
                f"CONNECTOR_ERROR: {exc}; reconnecting_in={wait_seconds:.1f}s",
                flush=True,
            )
            await asyncio.sleep(wait_seconds)
            reconnect_delay = min(reconnect_delay * 2, 60)


if __name__ == "__main__":
    asyncio.run(run())

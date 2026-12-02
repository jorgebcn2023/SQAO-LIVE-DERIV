#!/usr/bin/env python3
"""Export 500 completed Deriv OHLC candles per timeframe using public API.

READ ONLY: active_symbols and ticks_history(style=candles) only.
No authentication, account, proposal, buy, sell, or wallet requests.
"""
from __future__ import annotations

import csv
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import websocket

WS_URL = os.getenv("DERIV_PUBLIC_WS", "wss://api.derivws.com/trading/v1/options/ws/public")
SYMBOL = os.getenv("DERIV_SYMBOL", "stpRNG").strip()
COUNT = int(os.getenv("SQAO_HISTORY_COUNT", "500"))
FRAMES = {
    "D1": 86400,
    "H4": 14400,
    "H1": 3600,
    "M15": 900,
    "M5": 300,
    "M1": 60,
}
OUT = Path("DATA/deriv_history")


def recv_req(ws, req_id: int, timeout: int = 25) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        msg = json.loads(ws.recv())
        if msg.get("req_id") != req_id and msg.get("echo_req", {}).get("req_id") != req_id:
            continue
        if msg.get("error"):
            raise RuntimeError(f"Deriv API error: {msg['error']}")
        return msg
    raise TimeoutError(f"Timeout esperando req_id={req_id}")


def main() -> int:
    if not 20 <= COUNT <= 500:
        raise ValueError("SQAO_HISTORY_COUNT debe estar entre 20 y 500")
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {
        "source": "Deriv public market data",
        "websocket": WS_URL,
        "requested_symbol": SYMBOL,
        "requested_count": COUNT,
        "timeframes": {},
        "mode": "READ_ONLY / RESEARCH_ONLY",
        "account_access": False,
        "trade_execution": False,
        "started_utc": datetime.now(timezone.utc).isoformat(),
    }
    ws = None
    try:
        ws = websocket.create_connection(WS_URL, timeout=25, enable_multithread=False)
        ws.send(json.dumps({"active_symbols": "full", "req_id": 1001}))
        symbols_msg = recv_req(ws, 1001)
        rows = symbols_msg.get("active_symbols", [])
        candidates = [x for x in rows if x.get("underlying_symbol") == SYMBOL]
        manifest["symbol_candidates"] = candidates
        if len(candidates) != 1:
            raise RuntimeError(
                f"El símbolo exacto {SYMBOL!r} no se ha resuelto de forma única "
                f"(candidatos={len(candidates)}). No se sustituye por otro símbolo."
            )
        symbol = candidates[0]["underlying_symbol"]
        manifest["resolved_symbol"] = symbol
        manifest["symbol_metadata"] = candidates[0]

        now = int(datetime.now(timezone.utc).timestamp())
        overall_ok = True
        for index, (tf, granularity) in enumerate(FRAMES.items(), start=2001):
            request = {
                "ticks_history": symbol,
                "count": COUNT,
                "end": "latest",
                "style": "candles",
                "granularity": granularity,
                "adjust_start_time": 1,
                "req_id": index,
            }
            ws.send(json.dumps(request))
            response = recv_req(ws, index)
            candles = response.get("candles", [])
            seen = set()
            valid = []
            duplicates = 0
            invalid = 0
            incomplete = 0
            for item in candles:
                try:
                    epoch = int(item["epoch"])
                    o, h, l, c = (float(item[k]) for k in ("open", "high", "low", "close"))
                    if epoch in seen:
                        duplicates += 1
                        continue
                    seen.add(epoch)
                    if epoch + granularity > now:
                        incomplete += 1
                        continue
                    if not all(map(lambda v: v == v and abs(v) != float("inf"), (o, h, l, c))):
                        invalid += 1
                        continue
                    if h < max(o, c, l) or l > min(o, c, h):
                        invalid += 1
                        continue
                    valid.append({
                        "timestamp_utc": datetime.fromtimestamp(epoch, timezone.utc).isoformat(),
                        "epoch": epoch,
                        "timeframe": tf,
                        "open": o,
                        "high": h,
                        "low": l,
                        "close": c,
                        "is_closed": True,
                    })
                except (KeyError, ValueError, TypeError, OverflowError):
                    invalid += 1
            valid.sort(key=lambda x: x["epoch"])
            gaps = []
            for prev, cur in zip(valid, valid[1:]):
                if cur["epoch"] - prev["epoch"] != granularity:
                    gaps.append({
                        "from_epoch": prev["epoch"],
                        "to_epoch": cur["epoch"],
                        "delta_seconds": cur["epoch"] - prev["epoch"],
                    })
            file_path = OUT / f"stpRNG_{tf}.csv"
            with file_path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(
                    f,
                    fieldnames=["timestamp_utc", "epoch", "timeframe", "open", "high", "low", "close", "is_closed"],
                )
                writer.writeheader()
                writer.writerows(valid)
            status = (
                "PASS" if len(valid) >= COUNT and invalid == 0 and duplicates == 0
                else "INCOMPLETE_OR_REVIEW"
            )
            overall_ok &= status == "PASS"
            manifest["timeframes"][tf] = {
                "requested": COUNT,
                "received": len(candles),
                "valid_closed_unique": len(valid),
                "duplicates": duplicates,
                "invalid_ohlc_or_rows": invalid,
                "forming_or_unclosed": incomplete,
                "gaps_count": len(gaps),
                "gaps": gaps[:100],
                "csv_file": str(file_path),
                "status": status,
                "latest_closed_epoch": valid[-1]["epoch"] if valid else None,
                "latest_closed_utc": valid[-1]["timestamp_utc"] if valid else None,
            }
            print(
                f"{tf}: received={len(candles)} valid_closed={len(valid)} "
                f"duplicates={duplicates} invalid={invalid} gaps={len(gaps)} status={status}",
                flush=True,
            )
        manifest["overall_status"] = "PASS" if overall_ok else "INCOMPLETE_OR_REVIEW"
    except Exception as exc:
        manifest["overall_status"] = "FAILED_OR_PARTIAL"
        manifest["error"] = str(exc)
        print(f"EXTRACTION_ERROR: {exc}", file=sys.stderr)
    finally:
        if ws is not None:
            ws.close()
        manifest["finished_utc"] = datetime.now(timezone.utc).isoformat()
        (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"MANIFEST={OUT / 'manifest.json'} status={manifest['overall_status']}", flush=True)

    return 0 if manifest["overall_status"] in {"PASS", "INCOMPLETE_OR_REVIEW"} else 1


if __name__ == "__main__":
    raise SystemExit(main())

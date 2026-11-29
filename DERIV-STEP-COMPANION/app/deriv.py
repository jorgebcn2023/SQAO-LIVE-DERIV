"""Deriv New API public market data client. READ_ONLY: no auth and no trading methods."""
import asyncio
import json
import random

import websockets


PUBLIC_WS_URL = "wss://api.derivws.com/trading/v1/options/ws/public"


class DerivClient:
    def __init__(self, app_id: str | None = None):
        # New public market-data socket: no app_id query, PAT, OTP or account auth.
        self.url = PUBLIC_WS_URL
        self._ws = None
        self._lock = asyncio.Lock()
        self._request_id = 0
        self._closed = False
        self.reconnects = 0

    async def close(self):
        self._closed = True
        if self._ws:
            await self._ws.close()
            self._ws = None

    def _is_open(self):
        if not self._ws:
            return False
        closed = getattr(self._ws, "closed", None)
        if closed is not None:
            return not closed
        state = getattr(self._ws, "state", None)
        return getattr(state, "name", "") == "OPEN"

    async def _connect(self):
        if self._closed:
            raise RuntimeError("DerivClient is closed")
        if self._is_open():
            return
        delay = 0.5
        last = None
        for attempt in range(6):
            try:
                self._ws = await websockets.connect(
                    self.url,
                    ping_interval=20,
                    ping_timeout=20,
                    close_timeout=5,
                    open_timeout=12,
                    max_size=4_000_000,
                )
                if attempt:
                    self.reconnects += 1
                return
            except Exception as exc:
                last = exc
                if attempt < 5:
                    await asyncio.sleep(min(delay, 8) + random.random() * 0.2)
                    delay *= 2
        raise RuntimeError(f"No se pudo conectar a Deriv New API tras 6 intentos: {last}")

    async def _request(self, payload: dict):
        async with self._lock:
            for attempt in range(2):
                try:
                    await self._connect()
                    self._request_id += 1
                    req_id = self._request_id
                    request = dict(payload, req_id=req_id)
                    await self._ws.send(json.dumps(request))
                    while True:
                        raw = await asyncio.wait_for(self._ws.recv(), timeout=25)
                        msg = json.loads(raw)
                        if msg.get("req_id") != req_id:
                            continue
                        if msg.get("error"):
                            err = msg["error"]
                            raise RuntimeError(f"{err.get('code')}: {err.get('message')}")
                        return msg
                except Exception:
                    if self._ws:
                        try:
                            await self._ws.close()
                        except Exception:
                            pass
                    self._ws = None
                    if attempt:
                        raise
            raise RuntimeError("Deriv request failed")

    async def step_symbols(self):
        # New API removed product_type and renamed the symbol/name response fields.
        response = await self._request({"active_symbols": "brief"})
        result = []
        for item in response.get("active_symbols", []):
            name = str(item.get("underlying_symbol_name", "")).strip()
            symbol = str(item.get("underlying_symbol", "")).strip()
            market = str(item.get("market", "")).lower()
            submarket = str(item.get("submarket", "")).lower()
            if not symbol:
                continue
            if "step" in name.casefold() or "step" in submarket or "step" in symbol.casefold():
                result.append({
                    "symbol": symbol,
                    "name": name,
                    "market": market,
                    "submarket": submarket,
                    "pip_size": item.get("pip_size"),
                    "exchange_is_open": item.get("exchange_is_open"),
                    "is_trading_suspended": item.get("is_trading_suspended"),
                })
        return result

    async def candles(self, symbol: str, granularity: int, count: int, end_epoch: int):
        # ticks_history request shape is unchanged in New API; only the socket host changed.
        response = await self._request({
            "ticks_history": symbol,
            "adjust_start_time": 1,
            "count": count,
            "end": str(int(end_epoch)),
            "style": "candles",
            "granularity": granularity,
        })
        raw_candles = response.get("candles", [])
        rows = []
        for candle in raw_candles:
            required = ("epoch", "open", "high", "low", "close")
            if any(key not in candle or candle[key] is None for key in required):
                continue
            rows.append({
                "epoch": int(candle["epoch"]),
                "open": float(candle["open"]),
                "high": float(candle["high"]),
                "low": float(candle["low"]),
                "close": float(candle["close"]),
            })
        rows.sort(key=lambda row: row["epoch"])
        return rows

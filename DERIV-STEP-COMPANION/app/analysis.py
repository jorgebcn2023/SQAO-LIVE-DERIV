from __future__ import annotations

import math
from typing import Any


def _values(candles: list[dict], key: str = "close") -> list[float]:
    result = []
    for candle in candles:
        try:
            value = float(candle[key])
            if math.isfinite(value):
                result.append(value)
        except (KeyError, TypeError, ValueError):
            continue
    return result


def _ema(values: list[float], period: int) -> list[float | None]:
    if period <= 0:
        raise ValueError("period must be positive")
    out: list[float | None] = [None] * len(values)
    if len(values) < period:
        return out
    seed = sum(values[:period]) / period
    out[period - 1] = seed
    alpha = 2.0 / (period + 1)
    prev = seed
    for i in range(period, len(values)):
        prev = alpha * values[i] + (1 - alpha) * prev
        out[i] = prev
    return out


def _wilder(values: list[float], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    if period <= 0:
        raise ValueError("period must be positive")
    if len(values) < period:
        return out
    prev = sum(values[:period]) / period
    out[period - 1] = prev
    for i in range(period, len(values)):
        prev = (prev * (period - 1) + values[i]) / period
        out[i] = prev
    return out


def rsi_series(closes: list[float], period: int = 14) -> list[float | None]:
    out: list[float | None] = [None] * len(closes)
    if len(closes) <= period:
        return out
    changes = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains = [max(x, 0.0) for x in changes]
    losses = [max(-x, 0.0) for x in changes]
    avg_gains = _wilder(gains, period)
    avg_losses = _wilder(losses, period)
    for i in range(period, len(closes)):
        gain, loss = avg_gains[i - 1], avg_losses[i - 1]
        if gain is None or loss is None:
            continue
        if loss == 0:
            out[i] = 100.0 if gain > 0 else 50.0
        else:
            rs = gain / loss
            out[i] = 100.0 - (100.0 / (1.0 + rs))
    return out


def atr_series(candles: list[dict], period: int = 14) -> list[float | None]:
    out: list[float | None] = [None] * len(candles)
    if len(candles) <= period:
        return out
    tr = []
    for i, c in enumerate(candles):
        high, low = float(c["high"]), float(c["low"])
        prev_close = float(candles[i - 1]["close"]) if i else float(c["close"])
        tr.append(max(high - low, abs(high - prev_close), abs(low - prev_close)))
    smooth = _wilder(tr, period)
    return smooth


def adx_series(candles: list[dict], period: int = 14) -> list[float | None]:
    n = len(candles)
    out: list[float | None] = [None] * n
    if n < 2 * period:
        return out
    tr, plus_dm, minus_dm = [], [], []
    for i, c in enumerate(candles):
        high, low = float(c["high"]), float(c["low"])
        if i == 0:
            prev_high, prev_low, prev_close = high, low, float(c["close"])
        else:
            prev = candles[i - 1]
            prev_high, prev_low, prev_close = float(prev["high"]), float(prev["low"]), float(prev["close"])
        up, down = high - prev_high, prev_low - low
        plus_dm.append(up if up > down and up > 0 else 0.0)
        minus_dm.append(down if down > up and down > 0 else 0.0)
        tr.append(max(high - low, abs(high - prev_close), abs(low - prev_close)))
    atr = _wilder(tr, period)
    plus_sm, minus_sm = _wilder(plus_dm, period), _wilder(minus_dm, period)
    dx = [0.0] * n
    valid = [False] * n
    for i in range(period - 1, n):
        if atr[i] is None or atr[i] == 0 or plus_sm[i] is None or minus_sm[i] is None:
            continue
        plus_di = 100 * plus_sm[i] / atr[i]
        minus_di = 100 * minus_sm[i] / atr[i]
        denom = plus_di + minus_di
        dx[i] = 100 * abs(plus_di - minus_di) / denom if denom else 0.0
        valid[i] = True
    start = 2 * period - 2
    if start < n and all(valid[period - 1:start + 1]):
        first = sum(dx[period - 1:start + 1]) / period
        out[start] = first
        prev = first
        for i in range(start + 1, n):
            if not valid[i]:
                continue
            prev = (prev * (period - 1) + dx[i]) / period
            out[i] = prev
    return out


def analyze_candles(candles: list[dict]) -> dict[str, Any]:
    closes = _values(candles)
    if len(closes) < 200:
        return {"status": "INSUFFICIENT_DATA", "required": 200, "received": len(closes)}
    ema20, ema50, ema200 = _ema(closes, 20), _ema(closes, 50), _ema(closes, 200)
    rsi = rsi_series(closes, 14)
    atr = atr_series(candles, 14)
    adx = adx_series(candles, 14)
    fast, slow = _ema(closes, 12), _ema(closes, 26)
    macd_line = [None if fast[i] is None or slow[i] is None else fast[i] - slow[i] for i in range(len(closes))]
    valid_macd = [x for x in macd_line if x is not None]
    signal_compact = _ema(valid_macd, 9)
    signal = [None] * len(closes)
    offset = len(closes) - len(valid_macd)
    for i, value in enumerate(signal_compact):
        if value is not None:
            signal[offset + i] = value
    hist = [None if macd_line[i] is None or signal[i] is None else macd_line[i] - signal[i] for i in range(len(closes))]
    period = 20
    bb_mid, bb_upper, bb_lower = [None] * len(closes), [None] * len(closes), [None] * len(closes)
    for i in range(period - 1, len(closes)):
        window = closes[i - period + 1:i + 1]
        mean = sum(window) / period
        variance = sum((x - mean) ** 2 for x in window) / period
        sd = math.sqrt(variance)
        bb_mid[i], bb_upper[i], bb_lower[i] = mean, mean + 2 * sd, mean - 2 * sd
    stoch_k, stoch_d = [None] * len(closes), [None] * len(closes)
    for i in range(13, len(candles)):
        window = candles[i - 13:i + 1]
        hi = max(float(x["high"]) for x in window)
        lo = min(float(x["low"]) for x in window)
        stoch_k[i] = 50.0 if hi == lo else 100 * (float(candles[i]["close"]) - lo) / (hi - lo)
        if i >= 15:
            vals = [x for x in stoch_k[i - 2:i + 1] if x is not None]
            if len(vals) == 3:
                stoch_d[i] = sum(vals) / 3
    i = len(closes) - 1
    return {
        "status": "ok",
        "indicators": {
            "ema20": ema20[i], "ema50": ema50[i], "ema200": ema200[i],
            "rsi14_wilder": rsi[i], "macd_12_26_9": macd_line[i],
            "macd_signal": signal[i], "macd_histogram": hist[i],
            "atr14_wilder": atr[i], "adx14": adx[i],
            "bollinger20_2": {"middle": bb_mid[i], "upper": bb_upper[i], "lower": bb_lower[i]},
            "stochastic14_3": {"k": stoch_k[i], "d": stoch_d[i]},
        },
        "trend": "BULLISH" if closes[i] > ema20[i] > ema50[i] > ema200[i] else
                 "BEARISH" if closes[i] < ema20[i] < ema50[i] < ema200[i] else "MIXED",
        "decision": "NO_TRADE",
        "execution_eligible": False,
    }


def backtest_ema_cross(candles: list[dict], cost_points: float = 0.0) -> dict[str, Any]:
    closes = _values(candles)
    if len(closes) < 60:
        return {"status": "INSUFFICIENT_DATA", "required": 60, "received": len(closes)}
    fast, slow = _ema(closes, 20), _ema(closes, 50)
    position = 0
    entry = None
    trades = []
    for i in range(1, len(closes) - 1):
        prev_fast, prev_slow = fast[i - 1], slow[i - 1]
        cur_fast, cur_slow = fast[i], slow[i]
        if None in (prev_fast, prev_slow, cur_fast, cur_slow):
            continue
        cross_up = prev_fast <= prev_slow and cur_fast > cur_slow
        cross_down = prev_fast >= prev_slow and cur_fast < cur_slow
        if position == 0 and cross_up:
            position, entry = 1, float(candles[i + 1]["open"])
        elif position == 0 and cross_down:
            position, entry = -1, float(candles[i + 1]["open"])
        elif position == 1 and cross_down:
            exit_price = float(candles[i + 1]["open"])
            trades.append({"side": "BUY", "entry": entry, "exit": exit_price,
                           "gross_points": exit_price - entry, "net_points": exit_price - entry - cost_points})
            position, entry = 0, None
        elif position == -1 and cross_up:
            exit_price = float(candles[i + 1]["open"])
            trades.append({"side": "SELL", "entry": entry, "exit": exit_price,
                           "gross_points": entry - exit_price, "net_points": entry - exit_price - cost_points})
            position, entry = 0, None
    wins = sum(t["net_points"] > 0 for t in trades)
    net = sum(t["net_points"] for t in trades)
    return {"status": "ok", "strategy": "EMA20/EMA50 cross", "trades": trades,
            "closed_trades": len(trades), "wins": wins, "win_rate_pct": 100 * wins / len(trades) if trades else None,
            "net_points": net, "cost_points_per_closed_trade": cost_points,
            "limitations": ["exploratory", "no variable spread", "no commission model", "no slippage model",
                            "no walk-forward", "no out-of-sample validation"]}

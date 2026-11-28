import math
from app.analysis import analyze_candles, backtest_ema_cross, rsi_series, atr_series, adx_series


def sample(n=260):
    rows=[]
    price=100.0
    for i in range(n):
        price += math.sin(i/7)*0.3 + 0.08
        rows.append({"epoch":i*60,"open":price-0.1,"high":price+0.5,"low":price-0.5,"close":price})
    return rows


def test_analysis_returns_indicators():
    result=analyze_candles(sample())
    assert result["status"] == "ok"
    assert result["indicators"]["ema20"] is not None
    assert result["indicators"]["rsi14_wilder"] is not None
    assert result["trend"] in {"BULLISH","BEARISH","MIXED"}
    assert result["execution_eligible"] is False


def test_insufficient_data():
    assert analyze_candles(sample(100))["status"] == "INSUFFICIENT_DATA"


def test_wilder_indicators():
    rows=sample()
    assert rsi_series([x["close"] for x in rows])[-1] is not None
    assert atr_series(rows)[-1] is not None
    assert adx_series(rows)[-1] is not None


def test_backtest_is_research_only():
    result=backtest_ema_cross(sample(), cost_points=0.2)
    assert result["status"] == "ok"
    assert result["cost_points_per_closed_trade"] == 0.2

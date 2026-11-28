"""Directional BUY/SELL split audit for Step Index Strategy Lab.

Research only. It performs no account access and places no orders.
Runs fixed predeclared rules on chronological OHLC and reports LONG/SHORT
separately, including net costs only when an all-in round-trip price cost is
explicitly configured. A ranking is not a trading signal.
"""
from __future__ import annotations
import asyncio, json, math, os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .step_index_strategy_lab import evaluate_strategy
from .step_index_quant import wilson_interval, equity_stats
from .step_index_research import discover_step_index, fetch_candles, closed_candles

TF = ("M1", "M5", "M15", "H1", "H4", "D1")
COUNTS = {"M1": 20000, "M5": 20000, "M15": 7000, "H1": 2500, "H4": 1500, "D1": 1000}

def directional_metrics(trades: list[dict[str, Any]], side: str, cost_r: float | None) -> dict[str, Any]:
    selected=[t for t in trades if t.get("direction")==side]
    raw=[float(t["gross_r"]) for t in selected]
    net=[x-(float(t["cost_r"]) if cost_r is not None else 0.0) for x,t in zip(raw,selected)]
    gross_stats=equity_stats(raw)
    net_stats=equity_stats(net)
    n=len(selected)
    wins=sum(x>0 for x in net)
    lo,hi=wilson_interval(wins,n)
    net_stats["wins"]=wins
    net_stats["losses"]=sum(x<0 for x in net)
    net_stats["win_rate"]=wins/n if n else None
    net_stats["wilson_95_low"]=lo
    net_stats["wilson_95_high"]=hi
    net_stats["n"]=n
    return {
      "side":side,"n":n,
      "gross":gross_stats,
      "net":net_stats if cost_r is not None else None,
      "wilson_95_net": [lo,hi] if cost_r is not None else None,
      "performance_basis":"NET_AFTER_CONFIGURED_ALL_IN_COST" if cost_r is not None else "GROSS_COSTS_NOT_CONFIGURED",
      "cost_r_per_trade":"trade-specific cost_r in source replay" if cost_r is not None else None,
    }

def subperiod_metrics(trades: list[dict[str, Any]], side: str, cost_r: float | None, folds: int=4):
    selected=sorted((t for t in trades if t.get("direction")==side),key=lambda t:int(t["signal_epoch"]))
    if len(selected)<folds*5: return {"status":"INSUFFICIENT_SAMPLE","folds":[]}
    result=[]
    for k in range(folds):
        a=k*len(selected)//folds; b=(k+1)*len(selected)//folds
        part=selected[a:b]
        vals=[float(t["gross_r"]) - (float(t["cost_r"]) if cost_r is not None else 0.0) for t in part]
        m=equity_stats(vals)
        result.append({"fold":k+1,"n":m["n"],"win_rate":m["win_rate"],"expectancy_r":m["expectancy_r"],"profit_factor":m["profit_factor"]})
    signs=[x["expectancy_r"] for x in result if x["expectancy_r"] is not None]
    return {"status":"DESCRIPTIVE_CHRONOLOGICAL_FOLDS","folds":result,
            "positive_expectancy_folds":sum(x>0 for x in signs),"total_folds":len(signs)}

def main():
    raw=os.getenv("SQAO_DIRECTIONAL_ROUND_TRIP_COST_PRICE","").strip()
    cost=float(raw) if raw else None
    if cost is not None and (not math.isfinite(cost) or cost<0): raise SystemExit("Invalid all-in round-trip cost")
    symbol=asyncio.run(discover_step_index())
    frames={}
    now=int(datetime.now(timezone.utc).timestamp())
    for tf in TF:
        fetched=asyncio.run(fetch_candles(symbol["symbol"],tf,COUNTS[tf]))
        frames[tf]=closed_candles(fetched,tf,now)
    # Reuse the fixed, predeclared strategy definitions and exact chronologically
    # evaluated trade outcomes. No parameters are optimized on the holdout.
    m5,m15,h1=frames["M5"],frames["M15"],frames["H1"]
    candidates={}
    for name in ("rsi_reversal","breakout20_mtf","ema_pullback_mtf"):
        sides={}
        for label, side_filter in (("BUY","LONG"),("SELL","SHORT")):
            result=evaluate_strategy(name,m5,m15,h1,round_trip_cost_price=cost,side_filter=side_filter)
            oos=[t for t in result["trades"] if t.get("sample")=="out_of_sample"]
            sides[label]={
                "train_n":result["train_n"],
                "oos_n":result["oos_n"],
                "gross":result["oos_gross"],
                "net":result["oos_net"] if cost is not None else None,
                "wilson_95_net":[result["oos_net"]["wilson_95_low"],result["oos_net"]["wilson_95_high"]] if cost is not None else None,
                "performance_basis":"NET_AFTER_CONFIGURED_PRICE_COST" if cost is not None else "GROSS_COSTS_NOT_CONFIGURED",
                "stability":subperiod_metrics(oos,side_filter,cost),
                "trade_trace":oos
            }
        candidates[name]={"directions":sides,"rule_parameters":{
            "train_fraction":0.70,"horizon_m5_bars":5,"target_R":1.5,"stop_ATR_multiple":1.2,
            "round_trip_cost_price":cost}}
    # The most recent current directional state is reported separately from historical
    # side performance; no quote or live trigger is inferred from a backtest.
    report={
      "generated_at_utc":datetime.now(timezone.utc).isoformat(),
      "instrument":symbol,"source":"Deriv public timestamped OHLC, closed candles only",
      "data_counts":{k:len(v) for k,v in frames.items()},
      "data_last_closed_epoch":{k:(int(v[-1]["epoch"]) if v else None) for k,v in frames.items()},
      "strategy_results":candidates,
      "cost_configuration":{"round_trip_cost_price_units":cost,
        "commission_and_slippage_independently_verified":False,
        "net_results_allowed":False,
        "note":"Configured all-in quote-price cost is still a parameter unless broker commission/slippage evidence is separately verified."},
      "current_signal":{
        "direction":None,"decision":"NO_TRADE",
        "reason":"Directional historical splits do not create a current closed-candle trigger or executable quote. Run separate live detector and validate exact next-bar open.",
        "entry":None,"stop_loss":None,"take_profit":None
      },
      "decision":"NO_TRADE","execution_eligible":False,
      "security":{"mode":"READ_ONLY","account_access":False,"trade_execution":False,"buy_orders":False,"sell_orders":False,"withdrawals":False}
    }
    Path("DATA").mkdir(exist_ok=True)
    Path("DATA/step_index_directional_audit.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    rows=[]
    for name,obj in candidates.items():
      for side in ("BUY","SELL"):
        x=obj["directions"][side]
        st=x["net"] if x["net"] is not None else x["gross"]
        rows.append({"strategy":name,"direction":side,"n":x["oos_n"],"win_rate":st["win_rate"],
          "wilson_low":st["wilson_95_low"],"wilson_high":st["wilson_95_high"],
          "expectancy_r":st["expectancy_r"],"profit_factor":st["profit_factor"],
          "max_drawdown_r":st["max_drawdown_r"],"basis":x["performance_basis"]})
    try:
      import csv
      with open("DATA/step_index_directional_audit.csv","w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0].keys()));w.writeheader();w.writerows(rows)
    except Exception as e:
      report["csv_error"]=str(e)
    print(json.dumps({"symbol":symbol,"results":rows,"decision":"NO_TRADE","execution_eligible":False},indent=2,allow_nan=False))

if __name__=="__main__": main()

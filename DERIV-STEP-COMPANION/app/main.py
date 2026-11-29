import os
import re
import time
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .deriv import DerivClient
from .analysis import analyze_candles, backtest_ema_cross
from .config import TIMEFRAMES, MTF_ORDER, MAX_COUNT, FRESHNESS_MULTIPLIER, FRESHNESS_FLOOR_SECONDS
from .visual_ocr import extract_image_data, MAX_IMAGE_BYTES

APP_ID = os.getenv("DERIV_APP_ID", "1089")
STEP_DEFAULT_COUNTS = {"D1": 365, "H4": 500, "H1": 500, "M15": 500, "M5": 500, "M1": 500}


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.deriv = DerivClient(APP_ID)
    yield
    await app.state.deriv.close()


app = FastAPI(title="DERIV STEP COMPANION", version="0.3.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/")
async def home():
    return FileResponse("app/static/index.html")


@app.get("/api/health")
async def health():
    client = app.state.deriv
    return {
        "status": "ok",
        "mode": "READ_ONLY / RESEARCH_ONLY",
        "execution_eligible": False,
        "trade_execution": False,
        "account_access": False,
        "app": "DERIV STEP COMPANION",
        "version": "0.3.0",
        "deriv_api": "NEW_PUBLIC_MARKET_DATA",
        "websocket_endpoint": "wss://api.derivws.com/trading/v1/options/ws/public",
        "websocket_persistent": True,
        "websocket_connected": client._is_open(),
        "reconnects": client.reconnects,
        "timeframes": MTF_ORDER,
    }


def _normalise_name(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip()).casefold()


def _resolve_standard_step_symbol(symbols: list[dict]) -> dict:
    # Exact standard product only. Step Index 200/300/400/500 remain separate candidates.
    exact = [
        item for item in symbols
        if item.get("market") == "synthetic_index"
        and _normalise_name(item.get("name", "")) in {"step index", "step index 100"}
    ]
    unique = {item["symbol"]: item for item in exact if item.get("symbol")}
    if len(unique) == 1:
        selected = next(iter(unique.values()))
        return {"status": "RESOLVED", "symbol": selected["symbol"], "name": selected["name"],
                "candidate_count": 1, "candidates": list(unique.values())}
    if len(unique) > 1:
        return {"status": "AMBIGUOUS", "symbol": None, "candidate_count": len(unique),
                "candidates": list(unique.values())}
    return {"status": "NOT_FOUND", "symbol": None, "candidate_count": 0,
            "candidates": symbols}


def _candle_quality(rows: list[dict], seconds: int) -> dict:
    epochs = [int(c["epoch"]) for c in rows]
    duplicates = len(epochs) - len(set(epochs))
    misaligned = sum(1 for epoch in epochs if epoch % seconds != 0)
    invalid_ohlc = 0
    for c in rows:
        o, h, l, close = (float(c[k]) for k in ("open", "high", "low", "close"))
        if not all(map(lambda x: x == x and abs(x) != float("inf"), (o, h, l, close))):
            invalid_ohlc += 1
        elif h < max(o, close, l) or l > min(o, close, h):
            invalid_ohlc += 1
    gaps = sum(1 for a, b in zip(epochs, epochs[1:]) if b - a != seconds)
    return {
        "rows": len(rows),
        "duplicate_epochs": duplicates,
        "misaligned_epochs": misaligned,
        "invalid_ohlc": invalid_ohlc,
        "gaps": gaps,
        "strict_integrity_pass": (
            len(epochs) > 1
            and duplicates == 0
            and misaligned == 0
            and invalid_ohlc == 0
            and gaps == 0
        ),
        "integrity_reason": (
            "PASS"
            if len(epochs) > 1 and duplicates == 0 and misaligned == 0
            and invalid_ohlc == 0 and gaps == 0
            else "EMPTY_OR_SINGLE_CANDLE" if len(epochs) <= 1
            else "DUPLICATE_EPOCHS" if duplicates
            else "MISALIGNED_EPOCHS" if misaligned
            else "INVALID_OHLC" if invalid_ohlc
            else "MISSING_CANDLE_GAPS"
        ),
    }


async def fetch_closed(symbol: str, tf: str, count: int, as_of_epoch: int):
    seconds = TIMEFRAMES[tf]
    rows = await app.state.deriv.candles(symbol, seconds, count, as_of_epoch)
    closed = [c for c in rows if int(c["epoch"]) + seconds <= as_of_epoch]
    closed.sort(key=lambda c: int(c["epoch"]))
    # Remove duplicate epochs deterministically; retain the first raw row and report the duplicate count.
    quality = _candle_quality(closed, seconds)
    deduped = []
    seen = set()
    for candle in closed:
        epoch = int(candle["epoch"])
        if epoch not in seen:
            deduped.append(candle)
            seen.add(epoch)
    if not deduped:
        return [], {
            "fresh": False, "reason": "NO_CLOSED_CANDLES", "age_seconds": None,
            "as_of_epoch": as_of_epoch, "quality": quality,
        }
    latest = deduped[-1]
    latest_close_epoch = int(latest["epoch"]) + seconds
    age = max(0, as_of_epoch - latest_close_epoch)
    budget = max(FRESHNESS_FLOOR_SECONDS, int(seconds * FRESHNESS_MULTIPLIER))
    return deduped, {
        "fresh": age <= budget,
        "age_seconds": age,
        "max_age_seconds": budget,
        "latest_candle_epoch": int(latest["epoch"]),
        "latest_close_epoch": latest_close_epoch,
        "as_of_epoch": as_of_epoch,
        "closed_candle": True,
        "quality": quality,
    }


async def _build_mtf_snapshot(symbol: str, counts: dict, as_of_epoch: int):
    results = await asyncio.gather(
        *(fetch_closed(symbol, tf, counts[tf], as_of_epoch) for tf in MTF_ORDER),
        return_exceptions=True,
    )
    frames, errors = {}, []
    for tf, result in zip(MTF_ORDER, results):
        if isinstance(result, Exception):
            errors.append({"timeframe": tf, "error": str(result)})
            continue
        rows, freshness = result
        frames[tf] = {
            "count": len(rows),
            "latest": rows[-1] if rows else None,
            "candles": rows,
            "analysis": analyze_candles(rows),
            "freshness": freshness,
            "source": "DERIV_NEW_API_RAW_CLOSED",
            "timeframe_seconds": TIMEFRAMES[tf],
        }
    fresh_count = sum(1 for frame in frames.values() if frame["freshness"].get("fresh"))
    integrity_count = sum(
        1 for frame in frames.values()
        if frame["freshness"].get("quality", {}).get("strict_integrity_pass")
    )
    all_present = len(frames) == len(MTF_ORDER)
    all_fresh = fresh_count == len(MTF_ORDER)
    all_integrity = integrity_count == len(MTF_ORDER)
    return {
        "symbol": symbol,
        "as_of_epoch": as_of_epoch,
        "as_of_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(as_of_epoch)),
        "timezone_display": "Europe/Madrid",
        "timeframes": frames,
        "synchronization": {
            "required": MTF_ORDER,
            "received": list(frames),
            "all_timeframes_present": all_present,
            "all_timeframes_fresh": all_fresh,
            "all_timeframes_integrity_pass": all_integrity,
            "fresh_count": fresh_count,
            "integrity_count": integrity_count,
            "same_request_cutoff": True,
            "cutoff_epoch": as_of_epoch,
            "policy": "Las seis solicitudes usan el mismo end epoch; solo se incluyen velas cerradas con close_epoch <= cutoff. Cada TF conserva su propio último epoch de cierre.",
        },
        "errors": errors,
        "decision": "NO_TRADE",
        "execution_eligible": False,
        "mode": "READ_ONLY / RESEARCH_ONLY",
    }


@app.get("/api/symbols")
async def symbols():
    try:
        candidates = await app.state.deriv.step_symbols()
        resolution = _resolve_standard_step_symbol(candidates)
        return {
            "symbols": candidates,
            "standard_step_index": resolution,
            "source": "DERIV_NEW_API_ACTIVE_SYMBOLS",
            "mode": "READ_ONLY",
            "execution_eligible": False,
        }
    except Exception as exc:
        raise HTTPException(502, f"Deriv New API error: {exc}")


@app.get("/api/step-symbol")
async def resolve_step_symbol():
    try:
        candidates = await app.state.deriv.step_symbols()
        resolution = _resolve_standard_step_symbol(candidates)
        return {
            **resolution,
            "source": "DERIV_NEW_API_ACTIVE_SYMBOLS",
            "mode": "READ_ONLY",
            "execution_eligible": False,
        }
    except Exception as exc:
        raise HTTPException(502, f"Deriv New API error: {exc}")


@app.get("/api/candles/{symbol}/{timeframe}")
async def candles(symbol: str, timeframe: str, count: int = 500):
    if timeframe not in TIMEFRAMES:
        raise HTTPException(400, "Timeframe no soportado")
    if not 50 <= count <= MAX_COUNT:
        raise HTTPException(400, "count debe estar entre 50 y 1000")
    try:
        as_of_epoch = int(time.time())
        rows, freshness = await fetch_closed(symbol, timeframe, count, as_of_epoch)
        return {
            "symbol": symbol, "timeframe": timeframe, "count": len(rows), "candles": rows,
            "analysis": analyze_candles(rows), "freshness": freshness,
            "source": "DERIV_NEW_API_RAW_CLOSED", "mode": "READ_ONLY",
            "execution_eligible": False,
        }
    except Exception as exc:
        raise HTTPException(502, f"Deriv New API error: {exc}")


@app.get("/api/step/mtf")
async def standard_step_mtf():
    try:
        candidates = await app.state.deriv.step_symbols()
        resolution = _resolve_standard_step_symbol(candidates)
        if resolution["status"] != "RESOLVED":
            return {
                "symbol_resolution": resolution,
                "decision": "NO_TRADE",
                "execution_eligible": False,
                "mode": "READ_ONLY / RESEARCH_ONLY",
                "errors": [],
            }
        as_of_epoch = int(time.time())
        snapshot = await _build_mtf_snapshot(
            resolution["symbol"], STEP_DEFAULT_COUNTS, as_of_epoch
        )
        snapshot["symbol_resolution"] = resolution
        snapshot["decision"] = "NO_TRADE"
        snapshot["execution_eligible"] = False
        return snapshot
    except Exception as exc:
        raise HTTPException(502, f"Step Index MTF extraction failed: {exc}")


@app.get("/api/mtf/{symbol}")
async def mtf(symbol: str, count: int = 500):
    if not 200 <= count <= MAX_COUNT:
        raise HTTPException(400, "count debe estar entre 200 y 1000")
    try:
        as_of_epoch = int(time.time())
        counts = {tf: count for tf in MTF_ORDER}
        return await _build_mtf_snapshot(symbol, counts, as_of_epoch)
    except Exception as exc:
        raise HTTPException(502, f"Deriv New API error: {exc}")


@app.get("/api/backtest/{symbol}/{timeframe}")
async def backtest(symbol: str, timeframe: str, count: int = 1000, cost_points: float = 0.0):
    if timeframe not in TIMEFRAMES:
        raise HTTPException(400, "Timeframe no soportado")
    if not 100 <= count <= MAX_COUNT:
        raise HTTPException(400, "count debe estar entre 100 y 1000")
    if not 0 <= cost_points <= 10000:
        raise HTTPException(400, "cost_points fuera de rango")
    try:
        as_of_epoch = int(time.time())
        rows, freshness = await fetch_closed(symbol, timeframe, count, as_of_epoch)
        return {
            "symbol": symbol, "timeframe": timeframe, "freshness": freshness,
            "backtest": backtest_ema_cross(rows, cost_points), "decision": "NO_TRADE",
            "execution_eligible": False, "mode": "RESEARCH_ONLY",
        }
    except Exception as exc:
        raise HTTPException(502, f"Deriv New API error: {exc}")


@app.post("/api/visual/extract")
async def extract_visual(file: UploadFile = File(...)):
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(415, "Adjunta un archivo de imagen")
    raw = await file.read(MAX_IMAGE_BYTES + 1)
    try:
        return {
            "status": "ok", "mode": "READ_ONLY", "execution_eligible": False,
            **extract_image_data(raw, file.filename or "image"),
        }
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(502, f"OCR no disponible o error: {exc}")


@app.post("/api/visual/extract-batch")
async def extract_visual_batch(files: list[UploadFile] = File(...)):
    if not files:
        raise HTTPException(400, "Adjunta al menos una imagen")
    if len(files) > 12:
        raise HTTPException(413, "Máximo 12 imágenes por lote")
    results = []
    for file in files:
        if not (file.content_type or "").startswith("image/"):
            results.append({"filename": file.filename, "status": "REJECTED", "reason": "NOT_IMAGE"})
            continue
        raw = await file.read(MAX_IMAGE_BYTES + 1)
        try:
            results.append({"status": "ok", **extract_image_data(raw, file.filename or "image")})
        except Exception as exc:
            results.append({"filename": file.filename, "status": "ERROR", "reason": str(exc)})
    return {
        "status": "completed",
        "mode": "READ_ONLY",
        "results": results,
        "source_policy": "VISUAL_RAW; OCR candidates never replace API OHLC",
        "execution_eligible": False,
    }

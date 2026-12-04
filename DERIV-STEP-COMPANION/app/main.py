import os, time, asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .deriv import DerivClient
from .analysis import analyze_candles, backtest_ema_cross
from .config import TIMEFRAMES, MTF_ORDER, MAX_COUNT, FRESHNESS_MULTIPLIER, FRESHNESS_FLOOR_SECONDS
from .visual_ocr import extract_image_data, MAX_IMAGE_BYTES

APP_ID = os.getenv('DERIV_APP_ID', '1089')

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.deriv = DerivClient(APP_ID)
    yield
    await app.state.deriv.close()

app = FastAPI(title='DERIV STEP COMPANION', version='0.2.0', lifespan=lifespan)
app.mount('/static', StaticFiles(directory='app/static'), name='static')

@app.get('/')
async def home(): return FileResponse('app/static/index.html')

@app.get('/api/health')
async def health():
    client = app.state.deriv
    return {'status': 'ok', 'mode': 'READ_ONLY / RESEARCH_ONLY', 'execution_eligible': False,
            'app': 'DERIV STEP COMPANION', 'version': '0.2.0', 'websocket_persistent': True,
            'websocket_connected': client._is_open(), 'reconnects': client.reconnects,
            'timeframes': MTF_ORDER}

@app.get('/api/symbols')
async def symbols():
    try:
        items = await app.state.deriv.step_symbols()
        return {'symbols': items, 'count': len(items), 'source': 'DERIV_PUBLIC_API',
                'mode': 'READ_ONLY / RESEARCH_ONLY', 'execution_eligible': False}
    except Exception as exc:
        raise HTTPException(502, f'Deriv API error: {exc}')


@app.get('/api/step/resolve')
async def resolve_step_symbol(preferred: str | None = None):
    """Resolve one Step Index instrument; fail closed on ambiguity."""
    try:
        items = await app.state.deriv.step_symbols()
        unique = {}
        for item in items:
            symbol = str(item.get('symbol', '')).strip()
            if symbol:
                unique.setdefault(symbol.casefold(), item)
        candidates = list(unique.values())
        if preferred:
            term = preferred.strip().casefold()
            matches = [x for x in candidates
                       if term == str(x.get('symbol', '')).casefold()
                       or term in str(x.get('name', '')).casefold()]
            if len(matches) == 1:
                selected = matches[0]
            elif len(matches) > 1:
                raise HTTPException(409, {'code': 'AMBIGUOUS_STEP_INDEX_PREFERENCE',
                                          'matches': [x['symbol'] for x in matches]})
            else:
                raise HTTPException(404, {'code': 'STEP_INDEX_PREFERENCE_NOT_FOUND',
                                          'preferred': preferred})
        elif len(candidates) == 1:
            selected = candidates[0]
        elif not candidates:
            raise HTTPException(404, {'code': 'NO_ACTIVE_STEP_INDEX'})
        else:
            raise HTTPException(409, {'code': 'AMBIGUOUS_STEP_INDEX_SYMBOL',
                                      'matches': [x['symbol'] for x in candidates]})
        return {'symbol': selected['symbol'], 'name': selected.get('name'),
                'candidate_count': len(candidates), 'source': 'DERIV_PUBLIC_API',
                'mode': 'READ_ONLY / RESEARCH_ONLY', 'execution_eligible': False}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, f'Deriv API error: {exc}')


@app.get('/api/step/mtf')
async def step_mtf(preferred: str | None = None, count: int = 500):
    """MTF snapshot for a uniquely resolved Step Index symbol."""
    if not 200 <= count <= MAX_COUNT:
        raise HTTPException(400, 'count debe estar entre 200 y 1000')
    resolution = await resolve_step_symbol(preferred)
    symbol = resolution['symbol']
    return await mtf(symbol, count)

async def fetch_closed(symbol, tf, count):
    seconds = TIMEFRAMES[tf]
    rows = await app.state.deriv.candles(symbol, seconds, count)
    now = int(time.time())
    closed = [c for c in rows if c['epoch'] + seconds <= now]
    if not closed:
        return [], {'fresh': False, 'reason': 'NO_CLOSED_CANDLES', 'age_seconds': None}
    latest = closed[-1]
    age = now - (latest['epoch'] + seconds)
    budget = max(FRESHNESS_FLOOR_SECONDS, int(seconds * FRESHNESS_MULTIPLIER))
    return closed, {'fresh': age <= budget, 'age_seconds': age, 'max_age_seconds': budget,
                    'latest_candle_epoch': latest['epoch'], 'latest_close_epoch': latest['epoch'] + seconds,
                    'closed_candle': True}

@app.get('/api/candles/{symbol}/{timeframe}')
async def candles(symbol: str, timeframe: str, count: int = 500):
    if timeframe not in TIMEFRAMES: raise HTTPException(400, 'Timeframe no soportado')
    if not 50 <= count <= MAX_COUNT: raise HTTPException(400, 'count debe estar entre 50 y 1000')
    try:
        rows, freshness = await fetch_closed(symbol, timeframe, count)
        return {'symbol': symbol, 'timeframe': timeframe, 'count': len(rows), 'candles': rows,
                'analysis': analyze_candles(rows), 'freshness': freshness,
                'source': 'DERIV_API_RAW', 'mode': 'READ_ONLY', 'execution_eligible': False}
    except Exception as exc: raise HTTPException(502, f'Deriv API error: {exc}')

@app.get('/api/mtf/{symbol}')
async def mtf(symbol: str, count: int = 500):
    if not 200 <= count <= MAX_COUNT: raise HTTPException(400, 'count debe estar entre 200 y 1000')
    results = await asyncio.gather(*(fetch_closed(symbol, tf, count) for tf in MTF_ORDER), return_exceptions=True)
    frames, errors = {}, []
    for tf, result in zip(MTF_ORDER, results):
        if isinstance(result, Exception):
            errors.append({'timeframe': tf, 'error': str(result)}); continue
        rows, freshness = result
        frames[tf] = {'count': len(rows), 'latest': rows[-1] if rows else None,
                      'analysis': analyze_candles(rows), 'freshness': freshness,
                      'source': 'DERIV_API_RAW_CLOSED'}
    fresh_count = sum(1 for x in frames.values() if x['freshness'].get('fresh'))
    return {'symbol': symbol, 'as_of_epoch': int(time.time()), 'timeframes': frames,
            'synchronization': {'required': MTF_ORDER, 'received': list(frames),
                'all_timeframes_present': len(frames) == len(MTF_ORDER),
                'all_timeframes_fresh': fresh_count == len(MTF_ORDER), 'fresh_count': fresh_count,
                'policy': 'Cada timeframe usa su última vela cerrada; epochs y edad se conservan. No se mezclan velas abiertas.'},
            'errors': errors, 'decision': 'NO_TRADE', 'execution_eligible': False}

@app.get('/api/backtest/{symbol}/{timeframe}')
async def backtest(symbol: str, timeframe: str, count: int = 1000, cost_points: float = 0.0):
    if timeframe not in TIMEFRAMES: raise HTTPException(400, 'Timeframe no soportado')
    if not 100 <= count <= MAX_COUNT: raise HTTPException(400, 'count debe estar entre 100 y 1000')
    if not 0 <= cost_points <= 10000: raise HTTPException(400, 'cost_points fuera de rango')
    try:
        rows, freshness = await fetch_closed(symbol, timeframe, count)
        return {'symbol': symbol, 'timeframe': timeframe, 'freshness': freshness,
                'backtest': backtest_ema_cross(rows, cost_points), 'decision': 'NO_TRADE',
                'execution_eligible': False, 'mode': 'RESEARCH_ONLY'}
    except Exception as exc: raise HTTPException(502, f'Deriv API error: {exc}')

@app.post('/api/visual/extract')
async def extract_visual(file: UploadFile = File(...)):
    if not (file.content_type or '').startswith('image/'): raise HTTPException(415, 'Adjunta un archivo de imagen')
    raw = await file.read(MAX_IMAGE_BYTES + 1)
    try: return {'status': 'ok', 'mode': 'READ_ONLY', 'execution_eligible': False, **extract_image_data(raw, file.filename or 'image')}
    except ValueError as exc: raise HTTPException(400, str(exc))
    except Exception as exc: raise HTTPException(502, f'OCR no disponible o error: {exc}')

@app.post('/api/visual/extract-batch')
async def extract_visual_batch(files: list[UploadFile] = File(...)):
    if not files: raise HTTPException(400, 'Adjunta al menos una imagen')
    if len(files) > 12: raise HTTPException(413, 'Máximo 12 imágenes por lote')
    results = []
    for file in files:
        if not (file.content_type or '').startswith('image/'):
            results.append({'filename': file.filename, 'status': 'REJECTED', 'reason': 'NOT_IMAGE'}); continue
        raw = await file.read(MAX_IMAGE_BYTES + 1)
        try: results.append({'status': 'ok', **extract_image_data(raw, file.filename or 'image')})
        except Exception as exc: results.append({'filename': file.filename, 'status': 'ERROR', 'reason': str(exc)})
    return {'status': 'completed', 'mode': 'READ_ONLY', 'results': results,
            'source_policy': 'VISUAL_RAW; OCR candidates never replace API OHLC', 'execution_eligible': False}

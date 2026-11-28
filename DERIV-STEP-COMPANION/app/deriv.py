"""WebSocket persistente Deriv, solo consultas públicas. Sin token ni métodos de trading."""
import asyncio, json, random
import websockets

class DerivClient:
    def __init__(self, app_id: str):
        self.url = f'wss://ws.derivws.com/websockets/v3?app_id={app_id}'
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
        if not self._ws: return False
        closed = getattr(self._ws, 'closed', None)
        if closed is not None: return not closed
        state = getattr(self._ws, 'state', None)
        return getattr(state, 'name', '') == 'OPEN'

    async def _connect(self):
        if self._closed:
            raise RuntimeError('DerivClient is closed')
        if self._is_open():
            return
        delay = 0.5
        last = None
        for attempt in range(6):
            try:
                self._ws = await websockets.connect(self.url, ping_interval=20, ping_timeout=20,
                    close_timeout=5, open_timeout=12, max_size=4_000_000)
                if attempt: self.reconnects += 1
                return
            except Exception as exc:
                last = exc
                if attempt < 5:
                    await asyncio.sleep(min(delay, 8) + random.random() * 0.2)
                    delay *= 2
        raise RuntimeError(f'No se pudo conectar a Deriv tras 6 intentos: {last}')

    async def _request(self, payload: dict):
        async with self._lock:
            for attempt in range(2):
                try:
                    await self._connect()
                    self._request_id += 1
                    req_id = self._request_id
                    await self._ws.send(json.dumps(dict(payload, req_id=req_id)))
                    while True:
                        raw = await asyncio.wait_for(self._ws.recv(), timeout=25)
                        msg = json.loads(raw)
                        if msg.get('req_id') != req_id:
                            continue
                        if msg.get('error'):
                            err = msg['error']
                            raise RuntimeError(f"{err.get('code')}: {err.get('message')}")
                        return msg
                except Exception:
                    if self._ws:
                        try: await self._ws.close()
                        except Exception: pass
                    self._ws = None
                    if attempt: raise
            raise RuntimeError('Deriv request failed')

    async def step_symbols(self):
        response = await self._request({'active_symbols': 'brief', 'product_type': 'basic'})
        result = []
        for item in response.get('active_symbols', []):
            name, symbol = str(item.get('display_name', '')), str(item.get('symbol', ''))
            market, submarket = str(item.get('market', '')).lower(), str(item.get('submarket', '')).lower()
            if 'step' in name.lower() or 'step' in symbol.lower() or 'step' in submarket:
                result.append({'symbol': symbol, 'name': name, 'market': market, 'submarket': submarket})
        return result

    async def candles(self, symbol: str, granularity: int, count: int):
        response = await self._request({'ticks_history': symbol, 'adjust_start_time': 1,
            'count': count, 'end': 'latest', 'start': 1, 'style': 'candles', 'granularity': granularity})
        candles = response.get('candles', [])
        rows = [{'epoch': int(c['epoch']), 'open': float(c['open']), 'high': float(c['high']),
                 'low': float(c['low']), 'close': float(c['close'])} for c in candles]
        rows.sort(key=lambda x: x['epoch'])
        return rows

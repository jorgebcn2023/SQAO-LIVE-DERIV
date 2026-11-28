# DERIV STEP COMPANION — 0.2.0

Complemento independiente para investigación de índices Step de Deriv. **READ_ONLY / RESEARCH_ONLY**: no solicita tokens de cuenta, no incluye métodos de compra/venta y nunca autoriza ejecución (`execution_eligible=false`, `decision=NO_TRADE`).

## Cinco módulos integrados

1. **OCR MTF por lotes**: RapidOCR para hasta 12 imágenes por petición; conserva texto, confianza, cajas, candidatos numéricos, etiquetas y temporalidades detectadas. Mantiene `VISUAL_RAW` separado de datos API. No reconstruye OHLC desde píxeles.
2. **Conector Deriv persistente**: una conexión WebSocket compartida, serialización de peticiones mediante lock, `req_id`, timeout, ping/pong y reconexión con backoff. Solo consultas públicas `active_symbols` y `ticks_history`.
3. **Motor cuantitativo**: EMA 20/50/200, RSI Wilder 14, MACD 12/26/9, ATR Wilder 14, ADX 14, Bollinger 20/2 y Stochastic 14/3.
4. **Control MTF**: D1/H4/H1/M15/M5/M1, descarte de velas no cerradas, timestamps de apertura/cierre, edad y presupuesto de frescura por temporalidad. El endpoint informa ausencia, antigüedad y errores sin ocultarlos.
5. **Dashboard y backtest**: gráfico OHLC, auditoría MTF y backtest histórico descriptivo de cruce EMA20/EMA50. La simulación entra en la apertura siguiente al cruce y sale en cruce contrario; admite coste agregado por operación cerrada.

## Requisitos y ejecución local

- Python 3.11+
- Acceso saliente a `ws.derivws.com`

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
export DERIV_APP_ID=1089   # PowerShell: $env:DERIV_APP_ID="1089"
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Abrir `http://127.0.0.1:8000`.

## API

- `GET /api/health`
- `GET /api/symbols`
- `GET /api/candles/{symbol}/{timeframe}?count=500`
- `GET /api/mtf/{symbol}?count=500`
- `GET /api/backtest/{symbol}/{timeframe}?count=1000&cost_points=0`
- `POST /api/visual/extract` — multipart `file`
- `POST /api/visual/extract-batch` — multipart `files` (máximo 12)

Temporalidades: `D1`, `H4`, `H1`, `M15`, `M5`, `M1`. Conteo máximo 1.000 velas.

## Reglas de integridad

- `epoch` de Deriv se interpreta como apertura de vela; solo se devuelve como cerrada si `epoch + granularity <= hora UTC del servidor`.
- Frescura se calcula sobre el cierre de la última vela cerrada: máximo `max(180 s, 2.5 × duración TF)`. Es un presupuesto configurable, no prueba de sincronización del reloj del proveedor.
- MTF conserva la última vela cerrada disponible de cada TF y su timestamp individual. No afirma que todas las velas tengan idéntico epoch; declara explícitamente cobertura y frescura.
- Los indicadores requieren al menos 200 velas; de lo contrario devuelven `INSUFFICIENT_DATA`.
- OCR produce candidatos visuales, no valores cuantitativos verificados. No se fusionan silenciosamente con `DERIV_API_RAW`.

## Backtest: limitaciones

Estrategia fija EMA20/EMA50, sin optimización. No incluye spread variable, comisión, slippage por operación ni latencia real; `cost_points` es un coste agregado en puntos por trade cerrado. No hay todavía walk-forward, bootstrap, Monte Carlo ni validación out-of-sample. Por tanto, los resultados son exploratorios y no validan una tasa de acierto objetivo.

## Render

`render.yaml` configura el servicio web con raíz `DERIV-STEP-COMPANION` del repositorio.

## Estado

La compilación y pruebas locales no sustituyen una prueba de conectividad real contra Deriv ni un despliegue en Render. Antes de usar resultados, comprobar `/api/health`, `/api/mtf/{symbol}` y la frescura observada. El complemento permanece en NO_TRADE.

# portfolio-radar

Herramientas ligeras de datos de mercado para seguimiento de carteras.

## Uso

`MarketData` obtiene datos reales de fin de día (OHLCV) sin atarte a un solo
proveedor: los intenta en orden y, si uno no puede servir la petición (bloqueo
de red, límite de tasa, falta de clave), pasa automáticamente al siguiente.

```python
from datetime import date, timedelta
from portfolio_radar import MarketData

md = MarketData()
bars, provider = md.daily("IBM", start=date.today() - timedelta(days=30))
print(f"{len(bars)} barras vía {provider}; último cierre {bars[-1].close}")
```

Los tickers se traducen a la convención de cada proveedor automáticamente
(`IBM` → `ibm.us` en Stooq, `AAPL` en Alpha Vantage).

## CLI

```bash
python -m portfolio_radar AAPL IBM QQQ BTC/USD --days 30
python -m portfolio_radar AAPL --provider stooq --verbose
```

## Proveedores

Se intentan en este orden; el primero que pueda servir la petición gana.

| Proveedor | Clave | Cuota gratuita | Cobertura |
|---|---|---|---|
| **Stooq** | no requiere | sin límite | Amplia, pero **deniega descargas a 2026-07-29** (ver abajo). |
| **Twelve Data** | opcional | ~800/día | Acciones, ETFs, índices, divisas, cripto, internacional. |
| **Tiingo** | requerida | ~1000/día | Acciones y ETFs. Único con precios ajustados. |
| **Alpha Vantage** | opcional | ~25/día | Acciones y ETFs. |

```bash
export TWELVEDATA_API_KEY=tu_clave      # recomendado
export TIINGO_API_KEY=tu_clave
export ALPHAVANTAGE_API_KEY=tu_clave
```

Un proveedor sin clave configurada se salta solo (`ProviderUnavailable`), sin
llegar a hacer petición. Sin ninguna clave, las de tipo `demo` incorporadas
cubren unos pocos símbolos de muestra (`AAPL`, `QQQ`, `BTC/USD`, `EUR/USD` en
Twelve Data; `IBM`, `MSFT` en Alpha Vantage), suficiente para que los tests
corran sin credenciales.

### Precios ajustados

Tiingo es el único proveedor aquí que devuelve precios ajustados por splits y
dividendos, que es lo que normalmente quieres para medir rendimiento en
ventanas largas:

```python
from portfolio_radar import TiingoClient

bars = TiingoClient(adjusted=True).daily("AAPL")
```

### Stooq

Los endpoints de descarga de Stooq están detrás de un desafío anti-bot de
*proof-of-work*: la primera respuesta a una sesión nueva es una página HTML que
pide encontrar un entero `n` tal que `SHA-256(c + n)` empiece con `d` ceros, y
enviar `c` y `n` por POST a `/__verify`. `StooqClient` reproduce ese flujo en
Python puro, sin navegador headless.

El manejo del desafío funciona: `/__verify` devuelve `ok` y entrega la cookie
`auth`. **Pero Stooq responde después con `Access denied` de todas formas.**

#### Estado a 2026-07-29: Stooq no sirve descargas

Comprobado en tres escenarios independientes, todos con el mismo resultado:

| Escenario | Resultado |
|---|---|
| Red de nube, cliente Python | `Access denied` |
| Conexión residencial, cliente Python (PoW resuelto, cookie `auth`) | `Access denied` |
| Conexión residencial, **navegador real con JavaScript** | descarga `error.txt` con `Access denied` |

El tercer caso es el decisivo: si un navegador normal tampoco obtiene datos,
esto no es un defecto del cliente ni un bloqueo por rango de IP — es política
del servidor de Stooq, posiblemente por exigir cuenta registrada.

**En la práctica: `--provider stooq` va a fallar.** Usa la cadena por defecto,
que resuelve por Twelve Data:

```bash
python -m portfolio_radar AAPL MSFT --verbose
```

Stooq se mantiene primero en la cadena porque no requiere clave ni cuota, y
volverá a funcionar solo si esa política cambia. El proyecto no intenta
esquivarla: la negativa es una decisión de acceso de Stooq y se respeta.

Para volver a verificar el estado en el futuro:

```bash
python3 -c "
from portfolio_radar import StooqClient, StooqAccessDenied
try:
    bars = StooqClient().daily('aapl.us')
    print(f'Stooq volvió a funcionar: {len(bars)} barras')
except StooqAccessDenied as e:
    print('Stooq sigue denegando:', e)
"
```

## Tests

```bash
pip install -r requirements.txt

# Todo (incluye red)
python -m unittest discover -s tests -v

# Solo unitarios, sin red
python -m unittest tests.test_stooq_unit tests.test_providers_unit -v

# Integración con datos REALES, con resumen legible
python -m tests.test_real_data
```

El test de integración valida frescura, consistencia OHLC, orden y unicidad de
fechas, respeto del rango pedido y plausibilidad de los movimientos de precio.
Por defecto usa símbolos que cubre la clave `demo`; con una clave propia puedes
apuntar a otros:

```bash
RADAR_TEST_SYMBOLS=AAPL,SPY ALPHAVANTAGE_API_KEY=tu_clave python -m tests.test_real_data
```
